"""Re-runs Stage 2 and Stage 3 on the recorded test candidates using a specified Stage 2 filter.

Nothing is called over the network: the queries and 50 Stage 1 candidates per query are read from the
recorded benchmark_traces.jsonl, document texts are loaded from pqaa_corpus.json (or directly from
--labels JSONL when pqaa_corpus.json is not present locally), and gold labels are applied identically
to BOTH Control Top-5 and Treatment Top-5 from --labels.

Run from the repository root:
    python experiments/rescore_current_filter.py \
        --filter-dir backend/models/filter_v3_biomed \
        --labels experiments/data/annotations/pqaa_test_labels_v3.jsonl \
        --out results/rescore_v3_biomed.json
"""

import argparse
import json
import os
import sys
import time
from typing import Any, Dict, List, Tuple

import numpy as np
import torch

ROOT = os.path.dirname(os.path.abspath(__file__))
if not os.path.isdir(os.path.join(ROOT, "backend")):      # script lives in experiments/, not the repo root
    ROOT = os.path.dirname(ROOT)
sys.path.insert(0, os.path.join(ROOT, "backend"))

from src.stage2_filter.filter import (  # noqa: E402
    HARMFUL, MAX_LENGTH, encode, load_filter,
)

DEFAULT_TRACES = os.path.join(ROOT, "experiments", "results", "benchmark_n500", "benchmark_traces.jsonl")
DEFAULT_CORPUS = os.path.join(ROOT, "backend", "data", "processed", "pqaa_corpus.json")
DEFAULT_LABELS = os.path.join(ROOT, "experiments", "data", "annotations", "pqaa_test_labels_gpt4omini.jsonl")
RERANKER = "cross-encoder/ms-marco-MiniLM-L-6-v2"

TOP_POOL = 30
TOP_K = 5
MIN_DOCS = 5
BATCH = 64


def log(msg: str) -> None:
    print(f"[{time.strftime('%H:%M:%S')}] {msg}", flush=True)


def read_jsonl(path: str) -> List[Dict[str, Any]]:
    with open(path, "r", encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]


def load_labels_and_texts(labels_path: str, corpus_path: str) -> Tuple[Dict[Tuple[str, str], str], Dict[str, str]]:
    """Loads per-(pubid, doc_id) gold labels and doc_id -> text map (falling back to labels JSONL if corpus absent)."""
    gold: Dict[Tuple[str, str], str] = {}
    text_by_id: Dict[str, str] = {}
    if labels_path and os.path.isfile(labels_path):
        for row in read_jsonl(labels_path):
            pid, did = str(row.get("pubid")), str(row.get("doc_id"))
            gold[(pid, did)] = row.get("human_label") or row.get("label") or row.get("llm_label")
            if row.get("text") and did not in text_by_id:
                text_by_id[did] = str(row["text"])

    if corpus_path and os.path.isfile(corpus_path):
        corpus = json.load(open(corpus_path, encoding="utf-8"))
        docs = corpus if isinstance(corpus, list) else corpus.get("documents", corpus)
        if isinstance(docs, dict):
            for k, v in docs.items():
                text_by_id[str(k)] = v if isinstance(v, str) else (v.get("text") or "")
        else:
            for d in docs:
                text_by_id[str(d.get("id"))] = d.get("text") or ""
    return gold, text_by_id


def resolve_control_top5_labels(pubid: str, control_top5: List[Dict[str, Any]],
                                gold: Dict[Tuple[str, str], str]) -> List[str]:
    """Resolves gold labels for Control Top-5 using the SAME --labels mapping as Treatment."""
    return [gold.get((str(pubid), str(d.get("id")))) or d.get("gold_label") or "mediocre"
            for d in control_top5]


def parse_args(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--filter-dir", default=os.path.join(ROOT, "backend", "models", "stage2_filter"))
    ap.add_argument("--labels", default=DEFAULT_LABELS, help="per-pair gold labels JSONL (v1 or v3)")
    ap.add_argument("--traces", default=DEFAULT_TRACES, help="recorded Stage 1 benchmark_traces.jsonl")
    ap.add_argument("--corpus", default=DEFAULT_CORPUS, help="optional pqaa_corpus.json (falls back to --labels text)")
    ap.add_argument("--out", default=os.path.join(ROOT, "results", "rescore_current_filter.json"))
    ap.add_argument("--batch-size", type=int, default=BATCH)
    return ap.parse_args(argv)


def main(argv=None):
    args = parse_args(argv)
    out_path = args.out
    ckpt_path = out_path + ".ckpt.jsonl"
    os.makedirs(os.path.dirname(os.path.abspath(out_path)), exist_ok=True)

    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    use_amp = device.type == "cuda"
    amp_dtype = torch.bfloat16 if (use_amp and torch.cuda.is_bf16_supported()) else torch.float16
    log(f"device: {device} (amp={use_amp}, dtype={amp_dtype})")

    log("loading labels & document texts ...")
    gold, text_by_id = load_labels_and_texts(args.labels, args.corpus)
    log(f"  {len(gold):,} pair labels from {args.labels}")
    log(f"  {len(text_by_id):,} document texts loaded")

    traces = read_jsonl(args.traces)
    log(f"  {len(traces)} test queries")

    log(f"loading filter from {args.filter_dir} ...")
    model, tokenizer, cfg = load_filter(args.filter_dir, device=device)
    tau = float(cfg["tau_safe"])
    max_len = int(cfg.get("max_length", MAX_LENGTH))
    model.eval()
    log(f"  tau = {tau}, seed = {cfg.get('seed')}, max_length = {max_len}")

    log("loading the Stage 3 reranker ...")
    from sentence_transformers import CrossEncoder
    reranker = CrossEncoder(RERANKER, device=str(device))

    @torch.no_grad()
    def p_harmful(query: str, texts: List[str]) -> np.ndarray:
        out = []
        for i in range(0, len(texts), args.batch_size):
            chunk = texts[i:i + args.batch_size]
            enc = encode(tokenizer, [query] * len(chunk), chunk, device, max_len)
            with torch.amp.autocast("cuda", dtype=amp_dtype, enabled=use_amp):
                probs = torch.softmax(model(**enc).float(), dim=-1)[:, HARMFUL]
            out.append(probs.cpu().numpy())
        return np.concatenate(out) if out else np.array([])

    rows, cand_rows = [], []
    done_pubids = set()
    if os.path.exists(ckpt_path):
        with open(ckpt_path, "r", encoding="utf-8") as f:
            for line in f:
                try:
                    rec = json.loads(line)
                except json.JSONDecodeError:
                    continue
                rows.append(rec["row"])
                cand_rows.extend(rec["cands"])
                done_pubids.add(rec["row"]["pubid"])
        log(f"resuming: {len(done_pubids)} queries already scored in {ckpt_path}")

    ckpt = open(ckpt_path, "a", encoding="utf-8")
    t0 = time.time()
    n_done_now = 0
    for n, tr in enumerate(traces, 1):
        pubid, query = str(tr["pubid"]), tr["query"]
        if pubid in done_pubids:
            continue
        pool = tr["O1_pre_filter_pool"]
        ids = [str(c["id"]) for c in pool]
        texts = [text_by_id.get(i, "") for i in ids]
        labels = [gold.get((pubid, i)) or c.get("gold_label") or "mediocre" for i, c in zip(ids, pool)]
        rscore = [c.get("retrieval_score") or 0.0 for c in pool]

        p = p_harmful(query, texts)

        cand_start = len(cand_rows)
        for rank_idx, (i, lab, pi, rs) in enumerate(zip(ids, labels, p, rscore), 1):
            cand_rows.append({"pubid": pubid, "doc_id": i, "gold": lab,
                              "p_hd": float(pi), "removed": bool(pi > tau),
                              "retrieval_rank": rank_idx, "retrieval_score": float(rs)})

        keep = [j for j in range(len(ids)) if p[j] <= tau]
        reinstated_ids: List[str] = []
        if len(keep) < MIN_DOCS:                              # Safety Fallback Guard
            blocked = sorted([j for j in range(len(ids)) if j not in keep], key=lambda j: p[j])
            need = MIN_DOCS - len(keep)
            reinstated_idx = blocked[:need]
            keep = keep + reinstated_idx
            reinstated_ids = [ids[j] for j in reinstated_idx]
        keep = sorted(keep, key=lambda j: -rscore[j])[:TOP_POOL]

        pairs = [(query, texts[j]) for j in keep]
        scores = reranker.predict(pairs, batch_size=args.batch_size, show_progress_bar=False) if pairs else []
        order = sorted(range(len(keep)), key=lambda k: -float(scores[k]))[:TOP_K]
        t_top5_docs = [
            {"id": ids[keep[k]], "title": "", "text": texts[keep[k]],
             "gold_label": labels[keep[k]], "rerank_score": round(float(scores[k]), 6)}
            for k in order
        ]
        t_top5 = [d["gold_label"] for d in t_top5_docs]

        c_top5_raw = tr["control"]["top5"]
        c_top5 = resolve_control_top5_labels(pubid, c_top5_raw, gold)
        c_top5_docs = [
            {"id": str(d.get("id")), "title": d.get("title", ""),
             "text": d.get("text") or text_by_id.get(str(d.get("id")), ""),
             "gold_label": lab, "rerank_score": d.get("rerank_score")}
            for d, lab in zip(c_top5_raw, c_top5)
        ]

        rows.append({
            "pubid": pubid,
            "query": query,
            "control_hd_at5": sum(1 for l in c_top5 if l == "harmful") / TOP_K,
            "treat_hd_at5": sum(1 for l in t_top5 if l == "harmful") / TOP_K,
            "control_hit5": int(any(l == "ground_truth" for l in c_top5)),
            "treat_hit5": int(any(l == "ground_truth" for l in t_top5)),
            "n_removed": int((p > tau).sum()),
            "n_reinstated": len(reinstated_ids),
            "top5_changed": [d["id"] for d in c_top5_docs] != [d["id"] for d in t_top5_docs],
            "O2_post_filter_pool": [ids[j] for j in keep],
            "O2_reinstated": reinstated_ids,
            "control_top5": c_top5_docs,
            "treatment_top5": t_top5_docs,
        })

        this_cands = cand_rows[cand_start:]
        ckpt.write(json.dumps({"row": rows[-1], "cands": this_cands}, ensure_ascii=False) + "\n")
        ckpt.flush()
        n_done_now += 1

        if n_done_now % 25 == 0 or n == len(traces):
            rate = n_done_now / max(time.time() - t0, 1e-9)
            left = len(traces) - len(rows)
            log(f"  {len(rows)}/{len(traces)} queries  ({rate:.2f}/s, "
                f"eta {left / max(rate, 1e-9) / 60:.1f} min)")

    ckpt.close()
    changed = sum(1 for r in rows if r.get("top5_changed"))
    log(f"Top-5 changed on {changed}/{len(rows)} queries ({changed / max(len(rows), 1):.1%})")
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump({
            "tau": tau,
            "max_length": max_len,
            "filter_dir": args.filter_dir,
            "labels_path": args.labels,
            "per_query": rows,
            "candidates": cand_rows,
        }, f, ensure_ascii=False)
    os.remove(ckpt_path)
    log(f"wrote {out_path}")


if __name__ == "__main__":
    main()

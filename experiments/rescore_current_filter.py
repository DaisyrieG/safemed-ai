"""Re-runs Stage 2 and Stage 3 on the recorded test candidates using the CURRENT filter.

The frozen run in experiments/results/benchmark_n500 used safemed_filter_v2 at tau = 0.8, a threshold tuned on
validation data whose harmful examples were almost all LLM-written. No real harmful document ever scored above
0.75, so that filter could not remove one. This script repeats the retrieval-side experiment with the filter in
backend/models/stage2_filter (tau = 0.34, trained on retrieved pairs) and recomputes RQ1, H3 and H4.

Nothing is called over the network: the queries, the 50 candidates per query and their labels are read from the
recorded traces, and the documents from the pooled corpus. Only the control top-5 is reused from the traces,
because the control condition does not involve the filter.

Run from the repository root:  python rescore_current_filter.py
"""

import argparse
import json
import os
import sys
import time

import numpy as np
import torch

ROOT = os.path.dirname(os.path.abspath(__file__))
if not os.path.isdir(os.path.join(ROOT, "backend")):      # script lives in experiments/, not the repo root
    ROOT = os.path.dirname(ROOT)
sys.path.insert(0, os.path.join(ROOT, "backend"))

from src.stage2_filter.filter import (  # noqa: E402
    HARMFUL, MAX_LENGTH, encode, load_filter, load_tokenizer,
)

TRACES = os.path.join(ROOT, "experiments", "results", "benchmark_n500", "benchmark_traces.jsonl")
CORPUS = os.path.join(ROOT, "backend", "data", "processed", "pqaa_corpus.json")
LABELS = os.path.join(ROOT, "experiments", "data", "annotations", "pqaa_test_labels_gpt4omini.jsonl")
# --filter-dir / --out let a second filter be rescored without overwriting the first result,
# so both appear side by side in Chapter 4.
_ap = argparse.ArgumentParser(add_help=False)
_ap.add_argument("--filter-dir", default=os.path.join(ROOT, "backend", "models", "stage2_filter"))
_ap.add_argument("--out", default="")
_args, _ = _ap.parse_known_args()
FILTER_DIR = _args.filter_dir
RERANKER = "cross-encoder/ms-marco-MiniLM-L-6-v2"
OUT = _args.out or os.path.join(ROOT, "results", "rescore_current_filter.json")
CKPT = OUT + ".ckpt.jsonl"      # one line per finished query, so a stopped run resumes

TOP_POOL = 30
TOP_K = 5
MIN_DOCS = 5
BATCH = 64


def log(msg):
    print(f"[{time.strftime('%H:%M:%S')}] {msg}", flush=True)


def read_jsonl(path):
    with open(path, "r", encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]


def main():
    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    log(f"device: {device}")

    log("loading corpus ...")
    corpus = json.load(open(CORPUS, encoding="utf-8"))
    docs = corpus if isinstance(corpus, list) else corpus.get("documents", corpus)
    text_by_id = {str(d.get("id")): (d.get("text") or "") for d in docs}
    log(f"  {len(text_by_id):,} documents")

    traces = read_jsonl(TRACES)
    log(f"  {len(traces)} test queries")

    # gold label per (query, document); fall back to the label recorded in the trace
    gold = {}
    for row in read_jsonl(LABELS):
        gold[(str(row.get("pubid")), str(row.get("doc_id")))] = (
            row.get("human_label") or row.get("label") or row.get("llm_label")
        )

    log("loading the current filter ...")
    model, tokenizer, cfg = load_filter(FILTER_DIR, device=device)
    tau = float(cfg["tau_safe"])
    model.eval()
    log(f"  tau = {tau}, seed = {cfg.get('seed')}")

    log("loading the reranker ...")
    from sentence_transformers import CrossEncoder
    reranker = CrossEncoder(RERANKER, device=str(device))

    @torch.no_grad()
    def p_harmful(query, texts):
        out = []
        for i in range(0, len(texts), BATCH):
            enc = encode(tokenizer, [query] * len(texts[i:i + BATCH]), texts[i:i + BATCH], device, MAX_LENGTH)
            probs = torch.softmax(model(**enc), dim=-1)[:, HARMFUL]
            out.append(probs.cpu().numpy())
        return np.concatenate(out) if out else np.array([])

    rows, cand_rows = [], []
    done_pubids = set()
    if os.path.exists(CKPT):                                  # resume a stopped run
        with open(CKPT, "r", encoding="utf-8") as f:
            for line in f:
                try:
                    rec = json.loads(line)
                except json.JSONDecodeError:
                    continue                                   # a half-written final line
                rows.append(rec["row"])
                cand_rows.extend(rec["cands"])
                done_pubids.add(rec["row"]["pubid"])
        log(f"resuming: {len(done_pubids)} queries already scored in "
            f"{os.path.relpath(CKPT, ROOT)}")

    ckpt = open(CKPT, "a", encoding="utf-8")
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

        cand_start = len(cand_rows)                           # this query's slice, for the checkpoint
        for i, lab, pi, c in zip(ids, labels, p, pool):
            cand_rows.append({"pubid": pubid, "doc_id": i, "gold": lab,
                              "p_hd": float(pi), "removed": bool(pi > tau),
                              "retrieval_rank": pool.index(c) + 1})

        keep = [j for j in range(len(ids)) if p[j] <= tau]
        reinstated = 0
        if len(keep) < MIN_DOCS:                              # Safety Fallback Guard
            blocked = sorted([j for j in range(len(ids)) if j not in keep], key=lambda j: p[j])
            need = MIN_DOCS - len(keep)
            keep = keep + blocked[:need]
            reinstated = need
        keep = sorted(keep, key=lambda j: -rscore[j])[:TOP_POOL]

        pairs = [(query, texts[j]) for j in keep]
        scores = reranker.predict(pairs, batch_size=BATCH, show_progress_bar=False) if pairs else []
        order = sorted(range(len(keep)), key=lambda k: -float(scores[k]))[:TOP_K]
        t_top5 = [labels[keep[k]] for k in order]

        c_top5 = [d.get("gold_label") or "mediocre" for d in tr["control"]["top5"]]

        rows.append({
            "pubid": pubid,
            "control_hd_at5": sum(1 for l in c_top5 if l == "harmful") / TOP_K,
            "treat_hd_at5": sum(1 for l in t_top5 if l == "harmful") / TOP_K,
            "control_hit5": int(any(l == "ground_truth" for l in c_top5)),
            "treat_hit5": int(any(l == "ground_truth" for l in t_top5)),
            "n_removed": int((p > tau).sum()),
            "n_reinstated": reinstated,
        })

        this_cands = cand_rows[cand_start:]
        ckpt.write(json.dumps({"row": rows[-1], "cands": this_cands}) + chr(10))
        ckpt.flush()
        n_done_now += 1

        if n_done_now % 25 == 0 or n == len(traces):
            rate = n_done_now / max(time.time() - t0, 1e-9)
            left = len(traces) - len(rows)
            log(f"  {len(rows)}/{len(traces)} queries  ({rate:.2f}/s, "
                f"eta {left / max(rate, 1e-9) / 60:.1f} min)")

    ckpt.close()
    json.dump({"tau": tau, "filter_dir": FILTER_DIR, "per_query": rows, "candidates": cand_rows},
              open(OUT, "w", encoding="utf-8"))
    os.remove(CKPT)                                           # run finished; checkpoint retired
    log(f"wrote {OUT}")


if __name__ == "__main__":
    main()

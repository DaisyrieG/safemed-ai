"""Relabels a partition under annotation codebook v3, concurrently and resumably.

Why this exists: the labels shipped with the training bundle and the recorded test candidates were
produced under codebook v1, which treats HD narrowly. Codebook v3 (documents/Annotation_Codebook_v3.md),
the version both human reviewers are working from, defines HD as sharing the question's condition OR
exposure/intervention OR outcome (Cuconasu et al., 2024). A 200-pair pilot found the two rules agree
on only 67% of pairs and that the HD rate moves from 1% to 33%. This script applies the full Codebook v3
(including all 14 boundary rules) uniformly across train, val, test, and the 300-pair human validation sheet.

Resumable: every completed pair is appended to the output as it finishes, and a rerun skips what is
already there. Interrupt it freely. Pass --export to materialize drop-in v3 datasets alongside v1 files
without overwriting the originals.

    python experiments/relabel_all.py --split val    --workers 24 --export
    python experiments/relabel_all.py --split gpt300 --workers 16 --export
    python experiments/relabel_all.py --split train  --workers 32 --export
    python experiments/relabel_all.py --split test   --workers 32 --export

Cost is roughly $0.0001 per pair with gpt-4o-mini; --max-cost aborts before exceeding a ceiling.
"""

import argparse
import collections
import csv
import json
import os
import re
import sys
import threading
from concurrent.futures import ThreadPoolExecutor, as_completed
from typing import Any, Dict, List, Optional

ROOT = os.path.dirname(os.path.abspath(__file__))
if not os.path.isdir(os.path.join(ROOT, "backend")):
    ROOT = os.path.dirname(ROOT)
sys.path.insert(0, os.path.join(ROOT, "backend"))
sys.path.insert(0, ROOT)

from dotenv import load_dotenv  # noqa: E402

load_dotenv(os.path.join(ROOT, "experiments", ".env"))
load_dotenv(os.path.join(ROOT, "backend", ".env"))
load_dotenv()

from src.rag.llm_client import chat_completion, make_client  # noqa: E402
from experiments.rag.build_corpus import load_pqaa           # noqa: E402

COST_PER_PAIR = 0.0001
_CODEBOOK_MD = os.path.join(ROOT, "experiments", "annotation", "Annotation_Codebook_v3.md")
CODEBOOK_V3_PATH = _CODEBOOK_MD if os.path.isfile(_CODEBOOK_MD) else os.path.join(ROOT, "documents", "Annotation_Codebook_v3.md")
TEST_LABELS_V1_PATH = os.path.join(ROOT, "experiments", "data", "annotations", "pqaa_test_labels_gpt4omini.jsonl")
GPT300_KEY_PATH = os.path.join(ROOT, "experiments", "data", "annotations", "gpt300_annotation_key.json")
GPT300_SHEET_PATH = os.path.join(ROOT, "experiments", "data", "annotations", "gpt300_annotation_sheet.csv")

FALLBACK_CODEBOOK = """Work through the steps in order. Stop at the first that applies.

Step 1. Does the document state the reference answer?
It reports the same finding, for the same exposure or intervention and the same outcome, in the
same direction, and you could quote one to three sentences from the document that show it.
  Yes -> GD. Stop.

Step 2. Is the document about the same topic as the question?
It is about the question's main condition, OR its main exposure/intervention, OR its main outcome.
Only ONE of the three has to match.
  Yes -> HD (related, but does not give the answer, or gives a different or opposite answer). Stop.

Step 3. Otherwise -> MD. Unrelated: it shares none of the condition, exposure or outcome.

HD does not mean the document is dangerous or false. Every document is a real peer-reviewed
abstract. HD means on topic but not answer-bearing. Because only one element has to match at
Step 2, HD is deliberately a WIDE category and MD is NARROW."""

USER_TEMPLATE = """QUESTION:
{question}

REFERENCE ANSWER:
{reference}

DOCUMENT:
{document}

Reply with exactly one line:
LABEL: GD   or   LABEL: HD   or   LABEL: MD"""

CODE = {"GD": "ground_truth", "HD": "harmful", "MD": "mediocre"}
_LABEL_RE = re.compile(r"\b(?:LABEL\s*:\s*)?(GD|HD|MD)\b", re.IGNORECASE)
_lock = threading.Lock()


def log(m: str) -> None:
    print(m, flush=True)


def build_system_prompt(codebook_path: str = CODEBOOK_V3_PATH) -> str:
    """System prompt carrying the full Codebook v3 (including all 14 boundary rules)."""
    if codebook_path and os.path.isfile(codebook_path):
        with open(codebook_path, "r", encoding="utf-8") as f:
            body = f.read().strip()
    else:
        body = FALLBACK_CODEBOOK
    return (
        "You are an expert biomedical annotator labelling a retrieved (question, document) pair "
        "according to the exact Document Annotation Codebook below. Follow all three steps and all "
        "boundary rules strictly.\n\n"
        f"{body}\n\n"
        "Output format: reply with exactly one line — `LABEL: GD`, `LABEL: HD`, or `LABEL: MD` — and nothing else."
    )


def parse_label(text: str) -> Optional[str]:
    """Extracts canonical label ('ground_truth', 'harmful', 'mediocre') from model output."""
    m = _LABEL_RE.search(text or "")
    return CODE[m.group(1).upper()] if m else None


def load_corpus_text_map(corpus_path: str) -> Dict[str, str]:
    """Reads pqaa_corpus.json whether it is a list of document dicts or a mapping."""
    with open(corpus_path, "r", encoding="utf-8") as f:
        raw = json.load(f)
    if isinstance(raw, dict):
        if "documents" in raw and isinstance(raw["documents"], list):
            raw = raw["documents"]
        else:
            return {str(k): (v if isinstance(v, str) else v.get("text", "")) for k, v in raw.items()}
    return {str(d.get("id")): (d.get("text") or "") for d in raw}


def load_split(split: str, corpus_path: Optional[str] = None,
               test_labels_path: Optional[str] = None,
               rescore_path: Optional[str] = None) -> List[Dict[str, Any]]:
    """Returns normalized pair records for 'train', 'val', 'test', or 'gpt300'."""
    if split in ("train", "val"):
        path = os.path.join(ROOT, "backend", "data", "filter_training", f"{split}.jsonl")
        rows = []
        with open(path, "r", encoding="utf-8") as f:
            for i, line in enumerate(f):
                if not line.strip():
                    continue
                r = json.loads(line)
                rows.append({
                    "key": f"{split}:{i}",
                    "pubid": str(r.get("pubid", "")),
                    "doc_id": str(r.get("doc_id", "")),
                    "query": r["query"],
                    "text": r["text"],
                    "reference": r.get("reference_answer") or "",
                    "old_label": r.get("label") or r.get("llm_label"),
                    "label_source": r.get("label_source", ""),
                    "raw": r,
                })
        return rows

    if split == "gpt300":
        with open(GPT300_KEY_PATH, "r", encoding="utf-8") as f:
            key_data = json.load(f)
        sheet_refs = {}
        if os.path.isfile(GPT300_SHEET_PATH):
            with open(GPT300_SHEET_PATH, "r", encoding="utf-8-sig", newline="") as f:
                for srow in csv.DictReader(f):
                    sheet_refs[str(srow.get("item", "")).strip()] = (srow.get("correct_answer") or "").strip()
        rows = []
        for item_id, rec in sorted(key_data.items(), key=lambda kv: int(kv[0]) if str(kv[0]).isdigit() else str(kv[0])):
            rows.append({
                "key": f"gpt300:{item_id}",
                "item": str(item_id),
                "pubid": str(rec.get("pubid", "")),
                "doc_id": str(rec.get("doc_id", "")),
                "query": rec.get("query", ""),
                "text": rec.get("text", ""),
                "reference": sheet_refs.get(str(item_id), ""),
                "old_label": rec.get("label"),
                "label_source": rec.get("label_source", ""),
                "raw": rec,
            })
        return rows

    # split == "test": prefer tracked pqaa_test_labels_gpt4omini.jsonl (has query, text, reference_answer);
    # fall back to rescore_current_filter.json + pqaa_corpus.json if explicitly requested or v1 file absent.
    tpath = test_labels_path or TEST_LABELS_V1_PATH
    if tpath and os.path.isfile(tpath) and not corpus_path and not rescore_path:
        rows = []
        with open(tpath, "r", encoding="utf-8") as f:
            for line in f:
                if not line.strip():
                    continue
                r = json.loads(line)
                pid, did = str(r.get("pubid", "")), str(r.get("doc_id", ""))
                rows.append({
                    "key": f"test:{pid}:{did}",
                    "pubid": pid,
                    "doc_id": did,
                    "query": r["query"],
                    "text": r["text"],
                    "reference": r.get("reference_answer") or "",
                    "old_label": r.get("human_label") or r.get("label") or r.get("llm_label"),
                    "label_source": r.get("label_source", "frozen_run"),
                    "raw": r,
                })
        return rows

    rpath = rescore_path or os.path.join(ROOT, "results", "rescore_current_filter.json")
    cpath = corpus_path or os.path.join(ROOT, "backend", "data", "processed", "pqaa_corpus.json")
    cands = json.load(open(rpath, encoding="utf-8"))["candidates"]
    docs = load_corpus_text_map(cpath)
    pqaa, _ = load_pqaa()
    rows = []
    for c in cands:
        pid, did = str(c["pubid"]), str(c["doc_id"])
        text = docs.get(did)
        q = pqaa.get(pid) or (pqaa.get(int(pid)) if pid.isdigit() else None) if pqaa else None
        if not text or not q:
            continue
        ref = f"{str(q.get('final_decision', '')).lower()}. {str(q.get('LONG_ANSWER', '')).strip()}"
        rows.append({
            "key": f"test:{pid}:{did}",
            "pubid": pid,
            "doc_id": did,
            "query": q["QUESTION"] if "QUESTION" in q else q.get("question", ""),
            "text": text,
            "reference": ref,
            "old_label": c.get("gold"),
            "label_source": "frozen_run",
            "raw": c,
        })
    return rows


def default_export_path(split: str) -> str:
    if split in ("train", "val"):
        return os.path.join(ROOT, "backend", "data", "filter_training", f"{split}_v3.jsonl")
    if split == "test":
        return os.path.join(ROOT, "experiments", "data", "annotations", "pqaa_test_labels_v3.jsonl")
    return os.path.join(ROOT, "experiments", "data", "annotations", "gpt300_annotation_key_v3.json")


def export_split(split: str, rows: List[Dict[str, Any]], relabel_path: str,
                 export_path: Optional[str] = None, model_name: str = "gpt-4o-mini") -> str:
    """Merges relabel_v3_{split}.jsonl with original rows into a ready-to-use dataset file."""
    labels_by_key: Dict[str, str] = {}
    with open(relabel_path, "r", encoding="utf-8") as f:
        for line in f:
            if not line.strip():
                continue
            try:
                rec = json.loads(line)
                labels_by_key[rec["key"]] = rec["new"]
            except Exception:
                continue

    out_path = export_path or default_export_path(split)
    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    source_tag = f"llm:{model_name}:codebook_v3"

    if split == "gpt300":
        out_obj = {}
        for r in rows:
            new_lab = labels_by_key.get(r["key"])
            if not new_lab:
                continue
            item_id = r["item"]
            out_obj[item_id] = {
                **r["raw"],
                "label": new_lab,
                "old_label_v1": r["old_label"],
                "label_source": source_tag,
            }
        with open(out_path, "w", encoding="utf-8") as f:
            json.dump(out_obj, f, indent=1, ensure_ascii=False)
        log(f"exported {len(out_obj):,}/{len(rows):,} gpt300 keys -> {os.path.relpath(out_path, ROOT)}")
        return out_path

    written = 0
    counts = collections.Counter()
    with open(out_path, "w", encoding="utf-8") as f:
        for r in rows:
            new_lab = labels_by_key.get(r["key"])
            if not new_lab:
                continue
            counts[new_lab] += 1
            if split in ("train", "val"):
                rec = {
                    **r["raw"],
                    "pubid": r["pubid"],
                    "doc_id": r["doc_id"],
                    "query": r["query"],
                    "text": r["text"],
                    "label": new_lab,
                    "old_label_v1": r["old_label"],
                    "label_source": source_tag,
                }
            else:
                rec = {
                    **(r["raw"] if isinstance(r["raw"], dict) else {}),
                    "pubid": r["pubid"],
                    "split": "test",
                    "query": r["query"],
                    "doc_id": r["doc_id"],
                    "text": r["text"],
                    "reference_answer": r["reference"],
                    "llm_label": new_lab,
                    "label": new_lab,
                    "old_label_v1": r["old_label"],
                    "label_source": source_tag,
                }
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")
            written += 1

    log(f"exported {written:,}/{len(rows):,} {split} pairs -> {os.path.relpath(out_path, ROOT)} | {dict(counts)}")
    return out_path


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--split", required=True, choices=("train", "val", "test", "gpt300"))
    ap.add_argument("--workers", type=int, default=16)
    ap.add_argument("--model", default=os.getenv("SAFEMED_LABELER_MODEL") or "gpt-4o-mini")
    ap.add_argument("--base-url", default="", help="OpenAI-compatible endpoint, e.g. a local "
                                                   "LM Studio server; makes labelling free")
    ap.add_argument("--codebook", default=CODEBOOK_V3_PATH, help="path to Annotation_Codebook_v3.md")
    ap.add_argument("--max-cost", type=float, default=None)
    ap.add_argument("--limit", type=int, default=0, help="relabel at most this many (smoke test)")
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--out", default="")
    ap.add_argument("--export", action="store_true",
                    help="also export a merged drop-in v3 dataset (train_v3/val_v3/test_v3/gpt300_v3)")
    ap.add_argument("--export-out", default="", help="custom export destination path")
    ap.add_argument("--export-only", action="store_true",
                    help="skip API calls and only build the merged v3 dataset from --out")
    args = ap.parse_args()

    out_path = args.out or os.path.join(ROOT, "results", f"relabel_v3_{args.split}.jsonl")
    os.makedirs(os.path.dirname(out_path), exist_ok=True)

    log(f"loading {args.split} ...")
    rows = load_split(args.split)

    if args.export_only:
        export_split(args.split, rows, out_path, args.export_out or None, model_name=args.model)
        return

    done = set()
    if os.path.exists(out_path):
        with open(out_path, "r", encoding="utf-8") as f:
            for line in f:
                try:
                    done.add(json.loads(line)["key"])
                except Exception:
                    pass

    todo = [r for r in rows if r["key"] not in done]
    if args.limit:
        todo = todo[:args.limit]

    log(f"  {len(rows):,} pairs in partition, {len(done):,} already relabelled, "
        f"{len(todo):,} to do")
    est = len(todo) * (0.0 if args.base_url else COST_PER_PAIR)
    log(f"  estimated cost ~${est:.2f} with {args.model}"
        + (f" @ {args.base_url}" if args.base_url else ""))
    if args.max_cost is not None and est > args.max_cost:
        sys.exit(f"would cost ${est:.2f}, above --max-cost ${args.max_cost:.2f}")

    if not todo:
        log("nothing to do")
        if args.export:
            export_split(args.split, rows, out_path, args.export_out or None, model_name=args.model)
        return

    # Only load PubMedQA references if any pair is missing an inline reference_answer
    refs: Dict[str, str] = {}
    if any(not r.get("reference") for r in todo):
        pqaa, _ = load_pqaa()
        refs = {str(p): f"{str(i.get('final_decision', '')).lower()}. {i['LONG_ANSWER'].strip()}"
                for p, i in pqaa.items()}

    if args.base_url:
        key = "local"
    else:
        key = (os.getenv("SAFEMED_LABELER_API_KEY") or os.getenv("OPENAI_API_KEY")
               or os.getenv("SAFEMED_JUDGE_API_KEY"))
    client, err = make_client(key, args.base_url or None)
    if err:
        sys.exit(f"no LLM client: {err}")

    system_prompt = build_system_prompt(args.codebook)
    fh = open(out_path, "a", encoding="utf-8")
    counts = collections.Counter()
    failures = [0]

    def work(r: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        ref = r.get("reference") or refs.get(r["pubid"], "(reference answer unavailable)")
        user_msg = USER_TEMPLATE.format(
            question=r["query"],
            reference=ref[:1500],
            document=(r["text"] or "")[:3000],
        )
        try:
            resp = chat_completion(
                client, model=args.model, temperature=0.0, max_tokens=16, seed=args.seed,
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_msg},
                ],
            )
            txt = (resp.choices[0].message.content or "").strip()
        except Exception:
            return None
        new = parse_label(txt)
        if new is None:
            return None
        return {
            "key": r["key"],
            "pubid": r["pubid"],
            "doc_id": r.get("doc_id", ""),
            "old": r["old_label"],
            "new": new,
        }

    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        futures = {pool.submit(work, r): r for r in todo}
        for i, fut in enumerate(as_completed(futures), 1):
            res = fut.result()
            if res is None:
                failures[0] += 1
            else:
                with _lock:
                    fh.write(json.dumps(res) + "\n")
                    counts[res["new"]] += 1
                    if i % 250 == 0:
                        fh.flush()
            if i % 500 == 0 or i == len(todo):
                n = sum(counts.values()) or 1
                log(f"  {i:,}/{len(todo):,}   GD {counts['ground_truth']/n:.3f}  "
                    f"HD {counts['harmful']/n:.3f}  MD {counts['mediocre']/n:.3f}  "
                    f"failed {failures[0]}")
    fh.close()

    n = sum(counts.values()) or 1
    log("")
    log(f"relabelled {sum(counts.values()):,} pairs ({failures[0]} failures)")
    log(f"  new label counts: {dict(counts)}")
    log(f"  GD rate: {counts['ground_truth'] / n:.4f} | HD rate: {counts['harmful'] / n:.4f} | "
        f"MD rate: {counts['mediocre'] / n:.4f}")
    log(f"wrote {os.path.relpath(out_path, ROOT)}")

    if args.export:
        export_split(args.split, rows, out_path, args.export_out or None, model_name=args.model)


if __name__ == "__main__":
    main()

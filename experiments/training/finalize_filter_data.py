"""Turns the extra-query labels into the Stage 2 training and validation files, after a human review of the HD labels.

    python experiments/training/finalize_filter_data.py review-sheet   # 1. one row per LLM "harmful" pair, for a reviewer
    python experiments/training/finalize_filter_data.py build          # 2. apply the review, split by question, write files

`build` always starts from the original files (train_v1.jsonl / val_v1.jsonl, made once from the first train.jsonl and
val.jsonl), so it can be rerun safely, for example after more of the review sheet is filled in. The new questions are
split 85 / 15 by question (never by pair), so no question has candidates in both train and validation; the extra
validation questions give tau_safe and the best epoch far more harmful examples than the original 8.
"""

import argparse
import csv
import json
import os
import random
import shutil
import sys
from collections import Counter

EXPERIMENTS_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
ROOT = os.path.dirname(EXPERIMENTS_DIR)
ANNOTATIONS = os.path.join(EXPERIMENTS_DIR, "data", "annotations")
EXTRA_LABELS = os.path.join(ANNOTATIONS, "pqaa_extra_train_labels.jsonl")
REVIEW_SHEET = os.path.join(ANNOTATIONS, "pqaa_extra_harmful_review.csv")
FILTER_TRAINING = os.path.join(ROOT, "backend", "data", "filter_training")

CODES = {"GD": "ground_truth", "MD": "mediocre", "HD": "harmful"}
VAL_SHARE = 0.15
SEED = 42
SHEET_COLUMNS = ["item", "pubid", "doc_id", "retrieval_rank", "query", "reference_answer", "document",
                 "llm_label", "llm_rationale", "reviewer_label", "notes"]


def read_jsonl(path):
    with open(path, "r", encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]


def write_jsonl(path, rows):
    with open(path, "w", encoding="utf-8") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")


def review_sheet(labels_path: str = EXTRA_LABELS, sheet_path: str = REVIEW_SHEET) -> None:
    """Writes every LLM 'harmful' pair to a CSV; reviewer_label stays empty to keep HD, or is set to GD / MD / HD."""
    if os.path.exists(sheet_path):
        sys.exit(f"{sheet_path} already exists; delete or rename it first so a filled-in sheet is never overwritten.")
    harmful = [r for r in read_jsonl(labels_path) if r["llm_label"] == "harmful"]
    with open(sheet_path, "w", encoding="utf-8-sig", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(SHEET_COLUMNS)
        for i, r in enumerate(harmful, 1):
            writer.writerow([i, r["pubid"], r["doc_id"], r.get("retrieval_rank", ""), r["query"],
                             r.get("reference_answer", ""), r["text"], r["llm_label"], r.get("rationale", ""), "", ""])
    print(f"Wrote {len(harmful)} harmful pairs to {sheet_path}")
    print("Reviewer: leave reviewer_label empty to keep HD, or write GD or MD to correct it.")


def read_review(sheet_path: str):
    """{(pubid, doc_id): label} for the rows the reviewer changed; an empty reviewer_label keeps the LLM label."""
    corrections, reviewed = {}, 0
    if not os.path.exists(sheet_path):
        return corrections, reviewed
    with open(sheet_path, "r", encoding="utf-8-sig", newline="") as f:
        for row in csv.DictReader(f):
            code = (row.get("reviewer_label") or "").strip().upper()
            if not code:
                continue
            if code not in CODES:
                raise ValueError(f"review item {row['item']}: reviewer_label {code!r}; use GD, MD, HD or leave empty")
            reviewed += 1
            corrections[(str(row["pubid"]), row["doc_id"])] = CODES[code]
    return corrections, reviewed


def split_questions(pubids, val_share: float = VAL_SHARE, seed: int = SEED):
    """A fixed, seeded share of the questions for validation; the split is by question, never by pair."""
    ordered = sorted(set(pubids))
    random.Random(seed).shuffle(ordered)
    n_val = round(val_share * len(ordered))
    return set(ordered[n_val:]), set(ordered[:n_val])


def originals(out_dir: str):
    """The first train / val files, copied once to *_v1.jsonl so every build starts from them."""
    paths = {}
    for split in ("train", "val"):
        current = os.path.join(out_dir, f"{split}.jsonl")
        backup = os.path.join(out_dir, f"{split}_v1.jsonl")
        if not os.path.exists(backup):
            shutil.copyfile(current, backup)
        paths[split] = backup
    return paths


def build(labels_path: str = EXTRA_LABELS, sheet_path: str = REVIEW_SHEET, out_dir: str = FILTER_TRAINING,
          val_share: float = VAL_SHARE, seed: int = SEED) -> dict:
    """Original pairs + the reviewed extra-query pairs, split by question into train.jsonl and val.jsonl."""
    base = originals(out_dir)
    extra = read_jsonl(labels_path)
    corrections, reviewed = read_review(sheet_path)
    train_q, val_q = split_questions([r["pubid"] for r in extra], val_share, seed)

    out = {split: read_jsonl(path) for split, path in base.items()}
    seen = {(str(r["pubid"]), r["doc_id"]) for rows in out.values() for r in rows}
    changed = 0
    for r in extra:
        key = (str(r["pubid"]), r["doc_id"])
        if key in seen:
            continue
        seen.add(key)
        row = {"pubid": r["pubid"], "query": r["query"], "doc_id": r["doc_id"], "text": r["text"],
               "label": r["llm_label"], "label_source": r["label_source"]}
        if key in corrections:
            row["llm_label"] = r["llm_label"]
            row["label"] = row["human_label"] = corrections[key]
            row["label_source"] = f"human_review ({r['label_source']})"
            changed += row["label"] != r["llm_label"]
        out["train" if r["pubid"] in train_q else "val"].append(row)

    report = {"reviewed": reviewed, "changed_by_review": changed,
              "new_questions": {"train": len(train_q), "val": len(val_q)}}
    for split, rows in out.items():
        write_jsonl(os.path.join(out_dir, f"{split}.jsonl"), rows)
        report[split] = {"pairs": len(rows), **Counter(r["label"] for r in rows)}
    print(f"Review: {reviewed} rows reviewed, {changed} labels changed")
    print(f"New questions: {len(train_q)} train, {len(val_q)} validation (split by question, seed {seed})")
    for split in ("train", "val"):
        print(f"{split}.jsonl: {report[split]}")
    if not reviewed:
        print("Note: no reviewed rows yet; the LLM's harmful labels are used unchanged.")
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("command", choices=["review-sheet", "build"])
    parser.add_argument("--labels", default=EXTRA_LABELS)
    parser.add_argument("--sheet", default=REVIEW_SHEET)
    parser.add_argument("--val-share", type=float, default=VAL_SHARE)
    args = parser.parse_args()
    if args.command == "review-sheet":
        review_sheet(args.labels, args.sheet)
    else:
        build(args.labels, args.sheet, val_share=args.val_share)


if __name__ == "__main__":
    main()

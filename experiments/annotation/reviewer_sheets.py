"""Split one blind annotation sheet into two per-reviewer sheets, and merge the filled sheets back.

Why this exists: `training/annotation_sheet.py` writes a single sheet with both annotator_A and
annotator_B columns, so each reviewer can see the other's answers. Cohen's kappa is only a measure of
independent agreement if neither reviewer can see the other's labels, or the labelling model's. This
module writes one file per reviewer, containing the same pairs in the same order and no labels at all.

    python -m experiments.annotation.reviewer_sheets split --prefix gpt300 --out documents/annotation
    # ... the two reviewers fill in their own copy, independently ...
    python -m experiments.annotation.reviewer_sheets merge --prefix gpt300 \
        --a documents/annotation/reviewer_A_sheet.csv --b documents/annotation/reviewer_B_sheet.csv
    python -m experiments.training.annotation_sheet score --prefix gpt300

The key file (`<prefix>_annotation_key.csv/.json`) holds the labelling model's labels and must not be
given to either reviewer before both sheets are filled in and merged.
"""

import argparse
import csv
import os
import sys

EXPERIMENTS_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, os.path.dirname(EXPERIMENTS_DIR))
ANNOTATIONS = os.path.join(EXPERIMENTS_DIR, "data", "annotations")
REVIEWER_COLUMNS = ["item", "question", "reference_answer", "document", "label (GD/MD/HD)", "reason"]
CODES = ("GD", "MD", "HD")


def _sheet_path(prefix: str) -> str:
    name = (prefix + "_") if prefix else ""
    return os.path.join(ANNOTATIONS, f"{name}annotation_sheet.csv")


def _read(path: str):
    with open(path, "r", encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def split(prefix: str, out_dir: str) -> None:
    """Write reviewer_A_sheet.csv and reviewer_B_sheet.csv: same pairs, same order, no labels."""
    rows = _read(_sheet_path(prefix))
    if not rows:
        sys.exit(f"no rows in {_sheet_path(prefix)}")
    os.makedirs(out_dir, exist_ok=True)
    written = []
    for reviewer in ("A", "B"):
        path = os.path.join(out_dir, f"reviewer_{reviewer}_sheet.csv")
        with open(path, "w", encoding="utf-8-sig", newline="") as f:
            w = csv.writer(f)
            w.writerow(REVIEWER_COLUMNS)
            for row in rows:
                w.writerow([row["item"], row["question"], row.get("correct_answer", ""),
                            row.get("document_text", ""), "", ""])
        written.append(path)
    print(f"Wrote {len(rows)} pairs to each of:\n  " + "\n  ".join(written))
    print("Give one file to each reviewer. They fill 'label (GD/MD/HD)' with GD, MD or HD and a short reason.")
    print("Do not give either reviewer the key file, the other reviewer's file, or the model's labels.")


def _code(value: str, item: str, who: str) -> str:
    value = (value or "").strip().upper()
    if value not in CODES:
        raise ValueError(f"item {item}: reviewer {who} gave {value!r}; use GD, MD or HD")
    return value


def merge(prefix: str, path_a: str, path_b: str) -> None:
    """Copy both reviewers' labels back into the two-column sheet that `annotation_sheet.py score` reads."""
    sheet_path = _sheet_path(prefix)
    sheet, a_rows, b_rows = _read(sheet_path), _read(path_a), _read(path_b)
    label_col = "label (GD/MD/HD)"
    a = {str(r["item"]).strip(): r for r in a_rows}
    b = {str(r["item"]).strip(): r for r in b_rows}
    missing = [i for i in (str(r["item"]).strip() for r in sheet) if i not in a or i not in b]
    if missing:
        sys.exit(f"{len(missing)} items are absent from one of the reviewer sheets: {', '.join(missing[:10])}...")

    filled = 0
    notes = []
    for row in sheet:
        item = str(row["item"]).strip()
        va, vb = (a[item].get(label_col) or "").strip(), (b[item].get(label_col) or "").strip()
        if not va or not vb:
            row["annotator_A"], row["annotator_B"] = "", ""
            continue
        row["annotator_A"] = _code(va, item, "A")
        row["annotator_B"] = _code(vb, item, "B")
        reasons = [t for t in ((a[item].get("reason") or "").strip(), (b[item].get("reason") or "").strip()) if t]
        row["notes"] = " | ".join(f"{w}: {t}" for w, t in zip(("A", "B"), reasons)) if reasons else row.get("notes", "")
        filled += 1
        notes.append(item)

    columns = list(sheet[0].keys())
    with open(sheet_path, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=columns)
        w.writeheader()
        w.writerows(sheet)
    print(f"Merged {filled} of {len(sheet)} pairs into {sheet_path} ({len(sheet) - filled} still blank in one sheet).")
    print(f"Now run: python -m experiments.training.annotation_sheet score --prefix {prefix}")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="command", required=True)
    s = sub.add_parser("split", help="write one blind sheet per reviewer")
    s.add_argument("--prefix", default="gpt300", help="review round (default gpt300)")
    s.add_argument("--out", default=os.path.join(os.path.dirname(EXPERIMENTS_DIR), "documents", "annotation"))
    m = sub.add_parser("merge", help="copy both reviewers' labels back into the scoring sheet")
    m.add_argument("--prefix", default="gpt300")
    m.add_argument("--a", required=True, help="reviewer A's filled sheet")
    m.add_argument("--b", required=True, help="reviewer B's filled sheet")
    args = parser.parse_args()
    if args.command == "split":
        split(args.prefix, args.out)
    else:
        merge(args.prefix, args.a, args.b)


if __name__ == "__main__":
    main()

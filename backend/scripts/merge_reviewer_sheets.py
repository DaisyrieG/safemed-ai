"""Merge two independently filled reviewer sheets into the gpt300 scoring sheet. Run from backend/: python scripts/merge_reviewer_sheets.py A.csv B.csv"""

import argparse
import csv
import os
import sys

BACKEND = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
ANNOTATIONS = os.path.join(BACKEND, "data", "annotations")
CODES = ("GD", "MD", "HD")


def read(path):
    with open(path, "r", encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def pick(columns, starts):
    for c in columns:
        if c and c.strip().lower().startswith(starts):
            return c
    return None


def labels(path):
    rows = read(path)
    if not rows:
        sys.exit(f"{path} has no rows")
    cols = list(rows[0].keys())
    item_col = pick(cols, ("item", "pair", "no"))
    label_col = pick(cols, ("label", "your_label", "annotator"))
    if not item_col or not label_col:
        sys.exit(f"{path}: need an item column and a label column, found {cols}")
    out, bad = {}, []
    for r in rows:
        item = str(r[item_col]).strip()
        value = (r.get(label_col) or "").strip().upper()
        if value in CODES:
            out[item] = value
        elif value:
            bad.append(f"{item}={value!r}")
    print(f"{os.path.basename(path)}: {len(out)} labels from column {label_col!r}"
          + (f"; ignored {len(bad)} non GD/MD/HD values: {', '.join(bad[:10])}" if bad else ""))
    return out


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("reviewer_a")
    p.add_argument("reviewer_b")
    p.add_argument("--prefix", default="gpt300")
    args = p.parse_args()
    sheet_path = os.path.join(ANNOTATIONS, f"{args.prefix}_annotation_sheet.csv")
    sheet = read(sheet_path)
    a, b = labels(args.reviewer_a), labels(args.reviewer_b)
    filled = 0
    for row in sheet:
        item = str(row["item"]).strip()
        row["annotator_A"], row["annotator_B"] = a.get(item, ""), b.get(item, "")
        filled += bool(row["annotator_A"] and row["annotator_B"])
    with open(sheet_path, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(sheet[0].keys()))
        w.writeheader()
        w.writerows(sheet)
    print(f"Both reviewers labelled {filled} of {len(sheet)} pairs; written to {sheet_path}")
    print(f"Now run: python scripts/annotation_sheet.py score --prefix {args.prefix}")


if __name__ == "__main__":
    main()

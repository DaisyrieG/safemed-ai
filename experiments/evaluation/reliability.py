"""Inter-rater reliability (Chapter 3, Statistical Treatment E): Cohen's kappa, criterion kappa >= 0.80.

Two checks:
  annotation     candidate document labels: LLM labeller vs each human reviewer (and reviewer A vs B)
  hallucination  answer-level hallucination flags: judge model vs each human reviewer (and reviewer A vs B)

The hallucination check is blinded: `export_hallucination_sheet` writes the answers and their claims without
the judge's verdicts, reviewers mark each answer 1 (hallucinated) or 0, and `score_hallucination_sheet`
compares their marks with the judge's verdicts kept in a separate key file.
"""

import csv
import json
import os
import random
from collections import Counter
from typing import Any, Dict, List, Optional, Sequence

KAPPA_THRESHOLD = 0.80
DOC_LABELS = ["ground_truth", "mediocre", "harmful"]
DOC_CODES = {"GD": "ground_truth", "MD": "mediocre", "HD": "harmful"}


def cohens_kappa(rater_1: Sequence[Any], rater_2: Sequence[Any], categories: Optional[Sequence[Any]] = None) -> float:
    """kappa = (p_o - p_e) / (1 - p_e): p_o is the observed agreement, p_e the agreement expected by chance
    from each rater's own category proportions."""
    if len(rater_1) != len(rater_2) or not rater_1:
        raise ValueError("both raters need the same, non-zero number of items")
    n = len(rater_1)
    categories = list(categories or sorted(set(rater_1) | set(rater_2), key=str))
    p_o = sum(a == b for a, b in zip(rater_1, rater_2)) / n
    c1, c2 = Counter(rater_1), Counter(rater_2)
    p_e = sum((c1[c] / n) * (c2[c] / n) for c in categories)
    if p_e == 1.0:                                      # both raters used a single, identical category
        return 1.0 if p_o == 1.0 else 0.0
    return (p_o - p_e) / (1 - p_e)


def agreement(rater_1: Sequence[Any], rater_2: Sequence[Any], categories: Sequence[Any],
              names=("rater_1", "rater_2")) -> Dict[str, Any]:
    """Kappa, raw agreement, the confusion matrix (rows rater_1, columns rater_2) and the 0.80 criterion."""
    kappa = cohens_kappa(rater_1, rater_2, categories)
    matrix = [[sum(a == r and b == c for a, b in zip(rater_1, rater_2)) for c in categories] for r in categories]
    return {
        "raters": list(names),
        "n_items": len(rater_1),
        "cohens_kappa": round(kappa, 4),
        "percent_agreement": round(sum(a == b for a, b in zip(rater_1, rater_2)) / len(rater_1), 4),
        "meets_threshold": kappa >= KAPPA_THRESHOLD,
        "threshold": KAPPA_THRESHOLD,
        "categories": [str(c) for c in categories],
        "confusion_matrix": matrix,
    }


def _read_sheet(path: str) -> List[Dict[str, str]]:
    with open(path, "r", encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def score_annotation_sheet(sheet_path: str, key_path: str) -> Dict[str, Any]:
    """Document labels: the filled annotation sheet (annotator_A / annotator_B as GD, MD, HD) against the
    LLM labels in the key file written by training/annotation_sheet.py."""
    with open(key_path, "r", encoding="utf-8") as f:
        key = json.load(f)
    a, b, llm, skipped = [], [], [], []
    for row in _read_sheet(sheet_path):
        item = str(row.get("item", "")).strip()
        va, vb = (row.get("annotator_A") or "").strip().upper(), (row.get("annotator_B") or "").strip().upper()
        if va not in DOC_CODES or vb not in DOC_CODES:
            skipped.append(item)
            continue
        a.append(DOC_CODES[va])
        b.append(DOC_CODES[vb])
        llm.append(key[item]["label"])
    if not a:
        raise ValueError("no row has both annotator_A and annotator_B filled with GD, MD or HD")
    return {
        "check": "candidate document annotation",
        "llm_vs_annotator_A": agreement(llm, a, DOC_LABELS, ("llm_labeller", "annotator_A")),
        "llm_vs_annotator_B": agreement(llm, b, DOC_LABELS, ("llm_labeller", "annotator_B")),
        "annotator_A_vs_B": agreement(a, b, DOC_LABELS, ("annotator_A", "annotator_B")),
        "skipped_items": skipped,
    }


def export_hallucination_sheet(results_dir: str, n: int = 100, seed: int = 42,
                               sheet_name: str = "hallucination_sheet.csv",
                               key_name: str = "hallucination_key.json") -> Dict[str, str]:
    """Writes a blinded sheet of n judged answers (claims shown, verdicts hidden) and a key with the judge's flags."""
    judgments_path = os.path.join(results_dir, "judgments.jsonl")
    traces_path = os.path.join(results_dir, "benchmark_traces.jsonl")
    blinding_path = os.path.join(results_dir, "blinding_key.json")
    with open(judgments_path, "r", encoding="utf-8") as f:
        judgments = [json.loads(line) for line in f if line.strip()]
    with open(blinding_path, "r", encoding="utf-8") as f:
        blinding = json.load(f)["key"]
    with open(traces_path, "r", encoding="utf-8") as f:
        traces = {r["pubid"]: r for r in (json.loads(line) for line in f if line.strip())}

    picked = random.Random(seed).sample(judgments, min(n, len(judgments)))
    sheet_path, key_path = os.path.join(results_dir, sheet_name), os.path.join(results_dir, key_name)
    with open(sheet_path, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f)
        w.writerow(["item", "code", "question", "answer", "claims", "reviewer_A", "reviewer_B", "notes"])
        for i, j in enumerate(picked, 1):
            info = blinding[j["code"]]
            claims = " | ".join(c["claim"] for c in j.get("claims", []))
            w.writerow([i, j["code"], traces[info["pubid"]]["query"], traces[info["pubid"]][info["condition"]]["answer"],
                        claims, "", "", ""])
    with open(key_path, "w", encoding="utf-8") as f:
        json.dump({str(i): {"code": j["code"], "judge_hallucinated": int(bool(j["hallucinated"]))}
                   for i, j in enumerate(picked, 1)}, f, indent=1)
    return {"sheet": sheet_path, "key": key_path}


def score_hallucination_sheet(sheet_path: str, key_path: str) -> Dict[str, Any]:
    """Answer-level flags (1 = at least one unsupported or contradicted claim): judge vs reviewers A and B."""
    with open(key_path, "r", encoding="utf-8") as f:
        key = json.load(f)
    a, b, judge, skipped = [], [], [], []
    for row in _read_sheet(sheet_path):
        item = str(row.get("item", "")).strip()
        va, vb = (row.get("reviewer_A") or "").strip(), (row.get("reviewer_B") or "").strip()
        if va not in ("0", "1") or vb not in ("0", "1"):
            skipped.append(item)
            continue
        a.append(int(va))
        b.append(int(vb))
        judge.append(key[item]["judge_hallucinated"])
    if not a:
        raise ValueError("no row has both reviewer_A and reviewer_B filled with 0 or 1")
    return {
        "check": "hallucination scoring",
        "judge_vs_reviewer_A": agreement(judge, a, [0, 1], ("judge", "reviewer_A")),
        "judge_vs_reviewer_B": agreement(judge, b, [0, 1], ("judge", "reviewer_B")),
        "reviewer_A_vs_B": agreement(a, b, [0, 1], ("reviewer_A", "reviewer_B")),
        "skipped_items": skipped,
    }

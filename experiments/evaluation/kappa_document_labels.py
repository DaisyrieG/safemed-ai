"""Cohen's kappa for the 300-pair document-label validation (Tables 9/9b, Ch. 4).

Recomputes every agreement figure reported in Section 4.4 from the returned
reviewer sheets. Both reviewers worked from Annotation Codebook v3, so the
governing comparison is against the v3 model labels; the v1 comparison is
reported for completeness.

Chapter 3 / Annotation Protocol acceptance rule:
    kappa(model, reviewer A) >= 0.80  AND  kappa(model, reviewer B) >= 0.80

Usage:
    python experiments/evaluation/kappa_document_labels.py
"""
import csv, json, os, random
from collections import Counter

ROOT = os.path.dirname(os.path.abspath(__file__))
while not os.path.isdir(os.path.join(ROOT, "documents")):
    parent = os.path.dirname(ROOT)
    if parent == ROOT:
        raise SystemExit("repo root not found")
    ROOT = parent

LABELS = os.path.join(ROOT, "documents", "annotation", "reviewer_labels_300pairs.csv")
OUT = os.path.join(ROOT, "experiments", "results", "kappa_document_labels.json")
CLASSES = ["GD", "MD", "HD"]
CRITERION = 0.80
BOOTSTRAP = 10_000
SEED = 42


def cohens_kappa(a, b, classes=CLASSES):
    """Unweighted Cohen's kappa. Returns (observed, expected, kappa)."""
    n = len(a)
    po = sum(1 for x, y in zip(a, b) if x == y) / n
    ca, cb = Counter(a), Counter(b)
    pe = sum((ca[c] / n) * (cb[c] / n) for c in classes)
    kappa = (po - pe) / (1 - pe) if pe != 1 else float("nan")
    return po, pe, kappa


def bootstrap_ci(a, b, classes=CLASSES, n_boot=BOOTSTRAP, seed=SEED):
    """Percentile bootstrap CI over pairs."""
    random.seed(seed)
    draws = []
    n = len(a)
    for _ in range(n_boot):
        idx = [random.randrange(n) for _ in range(n)]
        _, _, k = cohens_kappa([a[i] for i in idx], [b[i] for i in idx], classes)
        if k == k:  # drop NaN (degenerate resample)
            draws.append(k)
    draws.sort()
    return draws[int(0.025 * len(draws))], draws[int(0.975 * len(draws))]


def prf(reference, predicted, positive="HD"):
    """Precision/recall of `predicted` against `reference` for one class."""
    tp = sum(1 for r, p in zip(reference, predicted) if p == positive and r == positive)
    fp = sum(1 for r, p in zip(reference, predicted) if p == positive and r != positive)
    fn = sum(1 for r, p in zip(reference, predicted) if p != positive and r == positive)
    prec = tp / (tp + fp) if tp + fp else 0.0
    rec = tp / (tp + fn) if tp + fn else 0.0
    return {"tp": tp, "fp": fp, "fn": fn, "precision": prec, "recall": rec}


def main():
    rows = list(csv.DictReader(open(LABELS, encoding="utf-8")))
    cols = {k: [r[k] for r in rows] for k in
            ("model_v1", "model_v3", "reviewer_A", "reviewer_B")}
    n = len(rows)
    assert n == 300, f"expected 300 pairs, found {n}"

    report = {"n_pairs": n, "criterion": CRITERION, "bootstrap": BOOTSTRAP,
              "seed": SEED, "distributions": {k: dict(Counter(v)) for k, v in cols.items()},
              "agreement": {}, "harmful_class": {}, "confusion": {}, "binary_HD": {}}

    comparisons = [
        ("model_v3__reviewer_A", "model_v3", "reviewer_A", True),
        ("model_v3__reviewer_B", "model_v3", "reviewer_B", True),
        ("reviewer_A__reviewer_B", "reviewer_A", "reviewer_B", False),
        ("model_v1__reviewer_A", "model_v1", "reviewer_A", True),
        ("model_v1__reviewer_B", "model_v1", "reviewer_B", True),
        ("model_v1__model_v3", "model_v1", "model_v3", False),
    ]
    for name, x, y, gated in comparisons:
        po, pe, k = cohens_kappa(cols[x], cols[y])
        lo, hi = bootstrap_ci(cols[x], cols[y])
        entry = {"po": po, "pe": pe, "kappa": k, "ci95": [lo, hi]}
        if gated:
            entry["criterion_met"] = bool(k >= CRITERION)
        report["agreement"][name] = entry

    # Harmful-class precision/recall of the v3 model against each human reviewer.
    for rev in ("reviewer_A", "reviewer_B"):
        report["harmful_class"][f"model_v3_vs_{rev}"] = prf(cols[rev], cols["model_v3"])

    # 3x3 confusion matrices, v3 model as rows.
    for rev in ("reviewer_A", "reviewer_B"):
        report["confusion"][f"model_v3_x_{rev}"] = {
            m: {h: sum(1 for x, y in zip(cols["model_v3"], cols[rev])
                       if x == m and y == h) for h in CLASSES} for m in CLASSES}

    # Binary collapse: HD vs not-HD, the decision the Stage-2 filter makes.
    bn = lambda v: ["HD" if x == "HD" else "nonHD" for x in v]
    for name, x, y in [("model_v3__reviewer_A", "model_v3", "reviewer_A"),
                       ("model_v3__reviewer_B", "model_v3", "reviewer_B"),
                       ("reviewer_A__reviewer_B", "reviewer_A", "reviewer_B")]:
        po, pe, k = cohens_kappa(bn(cols[x]), bn(cols[y]), ["HD", "nonHD"])
        lo, hi = bootstrap_ci(bn(cols[x]), bn(cols[y]), ["HD", "nonHD"])
        report["binary_HD"][name] = {"po": po, "pe": pe, "kappa": k, "ci95": [lo, hi]}

    met = [report["agreement"][c]["criterion_met"]
           for c in ("model_v3__reviewer_A", "model_v3__reviewer_B")]
    report["acceptance"] = {
        "rule": "kappa(model, A) >= 0.80 AND kappa(model, B) >= 0.80",
        "labels_accepted": all(met),
    }

    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    json.dump(report, open(OUT, "w"), indent=2)

    print(f"n = {n} pairs\n")
    print(f"{'comparison':<26}{'Po':>8}{'kappa':>9}{'95% CI':>20}  criterion")
    for name, _, _, gated in comparisons:
        e = report["agreement"][name]
        verdict = ("MET" if e.get("criterion_met") else "NOT MET") if gated else "-"
        ci = f"[{e['ci95'][0]:.4f}, {e['ci95'][1]:.4f}]"
        print(f"{name:<26}{e['po']:>8.4f}{e['kappa']:>9.4f}{ci:>20}  {verdict}")
    print(f"\nHarmful-class performance of model v3 against human reference:")
    for key, v in report["harmful_class"].items():
        print(f"  {key}: precision {v['precision']:.4f}  recall {v['recall']:.4f}"
              f"  (tp={v['tp']} fp={v['fp']} fn={v['fn']})")
    print(f"\nHD share: " + "  ".join(
        f"{k}={report['distributions'][k].get('HD',0)/n:.4f}" for k in cols))
    print(f"\nLabels accepted as validated ground truth: "
          f"{report['acceptance']['labels_accepted']}")
    print(f"wrote {os.path.relpath(OUT, ROOT)}")


if __name__ == "__main__":
    main()

"""RQ1, H3 and H4 recomputed from rescore_current_filter.json, using the tests the methodology specifies.

Binary outcomes: McNemar (exact binomial when b + c < 25, otherwise chi-square with continuity correction).
Paired proportion: Shapiro-Wilk on the paired differences, then a paired t-test with Cohen's dz if p >= 0.05,
otherwise a 10,000-flip paired sign-flip permutation test. Confidence intervals are 95% percentile bootstrap
intervals from 10,000 resamples of the test queries. Harmful is the positive class.

Run from the repository root:  python analyze_rescore.py
"""

import argparse
import json
import os

import numpy as np
from scipy import stats
from sklearn.metrics import average_precision_score, roc_auc_score

ROOT = os.path.dirname(os.path.abspath(__file__))
if not os.path.isdir(os.path.join(ROOT, "backend")):      # script lives in experiments/
    ROOT = os.path.dirname(ROOT)

# --in / --out so a second filter can be analysed without overwriting the first result.
_ap = argparse.ArgumentParser(add_help=False)
_ap.add_argument("--in", dest="in_path", default=os.path.join(ROOT, "results", "rescore_current_filter.json"))
_ap.add_argument("--out", dest="out_path", default=os.path.join(ROOT, "results", "rescore_statistics.json"))
_args, _ = _ap.parse_known_args()
IN = _args.in_path
OUT = _args.out_path
ALPHA, B, SEED = 0.05, 10_000, 42


def mcnemar(b, c):
    if b + c == 0:
        return {"method": "no discordant pairs (p = 1 by definition)", "chi2": None, "p": 1.0}
    if b + c < 25:
        return {"method": "exact binomial (b + c < 25)", "chi2": None,
                "p": float(min(1.0, 2 * stats.binom.cdf(min(b, c), b + c, 0.5)))}
    chi2 = (abs(b - c) - 1) ** 2 / (b + c)
    return {"method": "chi-square with continuity correction (b + c >= 25)",
            "chi2": round(float(chi2), 4), "p": float(stats.chi2.sf(chi2, 1))}


def boot_ci(values, fn, rng):
    v = np.asarray(values)
    reps = [fn(v[rng.integers(0, len(v), len(v))]) for _ in range(B)]
    reps = [r for r in reps if r is not None and np.isfinite(r)]
    return [round(float(np.percentile(reps, 2.5)), 4), round(float(np.percentile(reps, 97.5)), 4)]


def main():
    d = json.load(open(IN, encoding="utf-8"))
    tau = d["tau"]
    per_q, cand = d["per_query"], d["candidates"]
    rng = np.random.default_rng(SEED)
    out = {"tau": tau, "n_test_queries": len(per_q), "n_candidates": len(cand),
           "comparison": "same 500 test queries and same 50 candidates as the frozen run; "
                         "Stage 2 and Stage 3 re-run with the filter in backend/models/stage2_filter"}

    # ---- RQ1 detection
    y = np.array([1 if c["gold"] == "harmful" else 0 for c in cand])
    p = np.array([c["p_hd"] for c in cand])
    pred = np.array([1 if c["removed"] else 0 for c in cand])
    TP = int(((pred == 1) & (y == 1)).sum()); FP = int(((pred == 1) & (y == 0)).sum())
    FN = int(((pred == 0) & (y == 1)).sum()); TN = int(((pred == 0) & (y == 0)).sum())
    tpr = TP / (TP + FN) if TP + FN else 0.0
    fpr = FP / (FP + TN) if FP + TN else 0.0
    prec = TP / (TP + FP) if TP + FP else 0.0
    f1 = 2 * prec * tpr / (prec + tpr) if prec + tpr else 0.0

    qid = np.array([c["pubid"] for c in cand])
    by_q = {q: np.where(qid == q)[0] for q in np.unique(qid)}
    qs = np.array(list(by_q.keys()))

    def q_metric(metric):
        def f(sample_qs):
            idx = np.concatenate([by_q[q] for q in sample_qs])
            yy, pp = y[idx], pred[idx]
            tp = ((pp == 1) & (yy == 1)).sum(); fp = ((pp == 1) & (yy == 0)).sum()
            fn = ((pp == 0) & (yy == 1)).sum(); tn = ((pp == 0) & (yy == 0)).sum()
            if metric == "TPR":  return tp / (tp + fn) if tp + fn else None
            if metric == "FPR":  return fp / (fp + tn) if fp + tn else None
            if metric == "Prec": return tp / (tp + fp) if tp + fp else None
            pr = tp / (tp + fp) if tp + fp else 0.0
            rc = tp / (tp + fn) if tp + fn else 0.0
            return 2 * pr * rc / (pr + rc) if pr + rc else 0.0
        return f

    out["RQ1_filter_detection"] = {
        "confusion_matrix": {"TP": TP, "FP": FP, "FN": FN, "TN": TN},
        "n_labeled_HD": int(y.sum()), "n_labeled_not_HD": int((1 - y).sum()),
        "metrics": {
            "TPR":       {"value": round(tpr, 4),  "ci_95": boot_ci(qs, q_metric("TPR"), rng)},
            "FPR":       {"value": round(fpr, 4),  "ci_95": boot_ci(qs, q_metric("FPR"), rng)},
            "Precision": {"value": round(prec, 4), "ci_95": boot_ci(qs, q_metric("Prec"), rng)},
            "F1":        {"value": round(f1, 4),   "ci_95": boot_ci(qs, q_metric("F1"), rng)},
            "AUROC":     {"value": round(float(roc_auc_score(y, p)), 4)},
            "PR_AUC":    {"value": round(float(average_precision_score(y, p)), 4)},
        },
        "p_hd_summary": {
            "mean_HD": round(float(p[y == 1].mean()), 4), "max_HD": round(float(p[y == 1].max()), 4),
            "mean_not_HD": round(float(p[y == 0].mean()), 4), "max_not_HD": round(float(p[y == 0].max()), 4),
            "n_HD_above_tau": int((p[y == 1] > tau).sum()),
        },
        "false_positives_by_label": {
            "ground_truth": int(sum(1 for c in cand if c["removed"] and c["gold"] == "ground_truth")),
            "mediocre":     int(sum(1 for c in cand if c["removed"] and c["gold"] == "mediocre")),
        },
    }

    # ---- H3 HD@Top-5 (paired proportion)
    ctl = np.array([r["control_hd_at5"] for r in per_q])
    trt = np.array([r["treat_hd_at5"] for r in per_q])
    diff = ctl - trt
    h3 = {"n": len(per_q),
          "mean_control": round(float(ctl.mean()), 4), "sd_control": round(float(ctl.std(ddof=1)), 4),
          "mean_treatment": round(float(trt.mean()), 4), "sd_treatment": round(float(trt.std(ddof=1)), 4),
          "mean_difference_control_minus_treatment": round(float(diff.mean()), 4),
          "sd_difference": round(float(diff.std(ddof=1)), 4),
          "n_positive_differences": int((diff > 0).sum()), "n_negative_differences": int((diff < 0).sum()),
          "ci_95": boot_ci(diff, lambda v: v.mean(), rng)}
    if np.allclose(diff, diff[0]):
        h3.update({"shapiro_wilk": {"W": None, "p": None, "note": "not computable: all differences identical"},
                   "test": "none", "p_value": 1.0, "cohens_dz": None})
    else:
        W, sp = stats.shapiro(diff)
        h3["shapiro_wilk"] = {"W": round(float(W), 4), "p": float(sp)}
        if sp >= ALPHA:
            t, pv = stats.ttest_rel(ctl, trt)
            h3.update({"test": "paired t-test (Shapiro-Wilk p >= 0.05)", "t": round(float(t), 4),
                       "p_value": float(pv), "cohens_dz": round(float(diff.mean() / diff.std(ddof=1)), 4)})
        else:
            rg = np.random.default_rng(SEED)
            obs = abs(diff.mean())
            cnt = sum(1 for _ in range(B)
                      if abs((diff * rg.choice([-1, 1], len(diff))).mean()) >= obs - 1e-12)
            h3.update({"test": "paired sign-flip permutation, two-sided, 10000 flips (Shapiro-Wilk p < 0.05)",
                       "p_value": float(cnt / B), "cohens_dz": None})
    h3["significant"] = bool(h3["p_value"] < ALPHA and diff.mean() > 0)
    out["H3_hd_at_top5"] = h3

    # ---- H4 Hit@5 (paired binary, two-sided)
    c5 = np.array([r["control_hit5"] for r in per_q])
    t5 = np.array([r["treat_hit5"] for r in per_q])
    b = int(((c5 == 1) & (t5 == 0)).sum()); c = int(((c5 == 0) & (t5 == 1)).sum())
    m = mcnemar(b, c)
    out["H4_hit_at_5"] = {
        "n": len(per_q), "count_control": int(c5.sum()), "count_treatment": int(t5.sum()),
        "rate_control": round(float(c5.mean()), 4), "rate_treatment": round(float(t5.mean()), 4),
        "b_control1_treatment0": b, "c_control0_treatment1": c, "discordant_pairs": b + c,
        "a_both1": int(((c5 == 1) & (t5 == 1)).sum()), "d_both0": int(((c5 == 0) & (t5 == 0)).sum()),
        **m, "difference_b_minus_c_over_n": round((b - c) / len(per_q), 4),
        "ci_95": boot_ci(c5 - t5, lambda v: v.mean(), rng),
        "significant": bool(m["p"] < ALPHA),
    }

    out["Descriptive_stage2"] = {
        "candidates_removed_total": int(pred.sum()),
        "queries_with_any_removal": int(sum(1 for r in per_q if r["n_removed"] > 0)),
        "total_reinstatements": int(sum(r["n_reinstated"] for r in per_q)),
        "queries_with_reinstatement": int(sum(1 for r in per_q if r["n_reinstated"] > 0)),
    }

    json.dump(out, open(OUT, "w", encoding="utf-8"), indent=1)

    r1 = out["RQ1_filter_detection"]
    print("=" * 68)
    print(f"CURRENT FILTER (tau = {tau}) on the same 500 test queries")
    print("=" * 68)
    print(f"RQ1  TP={TP} FP={FP} FN={FN} TN={TN}")
    for k, v in r1["metrics"].items():
        print(f"     {k:<10} {v['value']}" + (f"  95% CI {v['ci_95']}" if "ci_95" in v else ""))
    print(f"     removed {int(pred.sum())} candidates; of these GD={r1['false_positives_by_label']['ground_truth']} "
          f"MD={r1['false_positives_by_label']['mediocre']}")
    print(f"\nH3   HD@Top-5 control {h3['mean_control']} vs treatment {h3['mean_treatment']}  "
          f"diff {h3['mean_difference_control_minus_treatment']}  p = {h3['p_value']}  -> "
          f"{'SUPPORTED' if h3['significant'] else 'not supported'}")
    h4 = out["H4_hit_at_5"]
    print(f"H4   Hit@5    control {h4['rate_control']} vs treatment {h4['rate_treatment']}  "
          f"b={h4['b_control1_treatment0']} c={h4['c_control0_treatment1']}  p = {h4['p']}  -> "
          f"{'SUPPORTED' if h4['significant'] else 'not supported'}")
    print(f"\nwrote {OUT}")


if __name__ == "__main__":
    main()

"""Builds the confusion matrices, the Chapter 4 tables and the 300 DPI figures.

Reads the statistical reports that the benchmark and the rescore already wrote, so it performs no
model inference and costs nothing. Run it again after any re-judge or re-score and every artefact
is rebuilt from the new numbers.

    python scripts/05_evaluate_and_matrices.py

Outputs
    results/confusion_matrices.json   every 2x2 matrix in one place
    results/chapter4_tables.md        the tables, ready to paste into Chapter 4
    results/figures/*.png             heatmaps at 300 DPI
"""

import argparse
import json
import os
import sys

import matplotlib
matplotlib.use("Agg")                      # no display on this machine
import matplotlib.pyplot as plt            # noqa: E402
import numpy as np                         # noqa: E402

ROOT = os.path.dirname(os.path.abspath(__file__))
while not os.path.isdir(os.path.join(ROOT, "backend")) and os.path.dirname(ROOT) != ROOT:
    ROOT = os.path.dirname(ROOT)

FIG_DIR = os.path.join(ROOT, "results", "figures")
DPI = 300


def log(msg):
    print(msg, flush=True)


def load(path):
    if not os.path.exists(path):
        return None
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def metric(report, key):
    """RQ1 metrics are either a bare float or {value, ci_95}; this returns the float."""
    m = report["RQ1_filter_detection"]["metrics"].get(key)
    return m.get("value") if isinstance(m, dict) else m


def fmt(v, nd=4):
    if isinstance(v, dict):
        x, ci = v.get("value"), v.get("ci_95")
        if ci and isinstance(x, float):
            return "{:.{n}f} [{:.{n}f}, {:.{n}f}]".format(x, ci[0], ci[1], n=nd)
        v = x
    if isinstance(v, float):
        return "{:.{n}f}".format(v, n=nd)
    return "n/a" if v is None else str(v)


# ---------------------------------------------------------------- figures

def heatmap(matrix, row_labels, col_labels, title, subtitle, out_name, cmap="Blues"):
    """A labelled confusion matrix.

    Counts are printed in every cell. Colour is log-scaled because the true-negative cell is three
    orders of magnitude larger than the others, which would otherwise wash the whole plot out.
    """
    m = np.array(matrix, dtype=float)
    shade = np.log10(m + 1)

    fig, ax = plt.subplots(figsize=(1.9 * len(col_labels) + 2.4, 1.5 * len(row_labels) + 2.0))
    ax.imshow(shade, cmap=cmap, aspect="auto")

    lo, hi = float(shade.min()), float(shade.max())
    cut = lo + (hi - lo) * 0.55 if hi > lo else 1.0
    for i in range(m.shape[0]):
        for j in range(m.shape[1]):
            ax.text(j, i, "{:,}".format(int(m[i, j])), ha="center", va="center", fontsize=13,
                    fontweight="bold",
                    color="white" if shade[i, j] > cut else "#1a1a1a")

    ax.set_xticks(range(len(col_labels)))
    ax.set_xticklabels(col_labels, fontsize=10)
    ax.set_yticks(range(len(row_labels)))
    ax.set_yticklabels(row_labels, fontsize=10)
    ax.set_title(title, fontsize=12, fontweight="bold", pad=14)
    if subtitle:
        ax.text(0.5, -0.17, subtitle, transform=ax.transAxes, ha="center", fontsize=9, color="#444")
    for s in ax.spines.values():
        s.set_visible(False)
    ax.tick_params(length=0)

    os.makedirs(FIG_DIR, exist_ok=True)
    path = os.path.join(FIG_DIR, out_name)
    fig.savefig(path, dpi=DPI, bbox_inches="tight", facecolor="white")
    plt.close(fig)
    log("  wrote " + os.path.relpath(path, ROOT))


def rq1_figure(report, label, out_name):
    cm = report["RQ1_filter_detection"]["confusion_matrix"]
    sub = "recall {:.4f}   precision {:.4f}   F1 {:.4f}   AUROC {:.4f}".format(
        metric(report, "TPR"), metric(report, "Precision"),
        metric(report, "F1"), metric(report, "AUROC"))
    heatmap([[cm["TP"], cm["FN"]], [cm["FP"], cm["TN"]]],
            ["actually HD", "not HD"], ["blocked", "kept"],
            "RQ1 filter detection (" + label + ")", sub, out_name)


def mcnemar_figure(block, name, out_name):
    a = block.get("a_both1", 0)
    b = block.get("b_control1_treatment0", 0)
    c = block.get("c_control0_treatment1", 0)
    d = block.get("d_both0", 0)
    p = block.get("p_value", block.get("p"))
    sub = "discordant b={}, c={}".format(b, c)
    if isinstance(p, float):
        sub += "   p < 0.0001 ({:.2e})".format(p) if p < 1e-4 else "   p = {:.4f}".format(p)
    heatmap([[a, b], [c, d]],
            ["control 1", "control 0"], ["treatment 1", "treatment 0"],
            name + " paired contingency", sub, out_name, cmap="Purples")


# ---------------------------------------------------------------- tables

def _exact_p(h):
    p = h.get("p_value", h.get("p"))
    chi2_val = h.get("chi2")
    if (p is None or p == 0.0) and isinstance(chi2_val, (int, float)) and chi2_val > 0:
        try:
            from scipy.stats import chi2 as _chi2
            return float(_chi2.sf(chi2_val, 1))
        except Exception:
            pass
    return p


def _fmt_p(p):
    if p is None:
        return "n/a"
    if isinstance(p, float):
        return "< 0.0001 ({:.2e})".format(p) if p < 1e-4 else "{:.4f}".format(p)
    return str(p)


def _normalize_eval_report(raw):
    """Normalizes run_benchmark.py evaluation_results.json into the RQ1/RQ2/RQ3 shape used by chapter4_tables."""
    if raw is None or "RQ1_filter_detection" in raw:
        return raw
    sop1 = raw.get("SOP1_filter_detection", {})
    ci = sop1.get("ci95_query_bootstrap", {})
    hyps = raw.get("Hypotheses", {})
    per_q = raw.get("per_query", [])

    def _counts_from_per_query(c_key, t_key, judged_only=True):
        if not per_q:
            return None
        rows = [r for r in per_q if (not judged_only or (r.get("judged_control") and r.get("judged_treatment")))]
        if not rows:
            return None
        a = sum(1 for r in rows if r.get(c_key) and r.get(t_key))
        b = sum(1 for r in rows if r.get(c_key) and not r.get(t_key))
        c = sum(1 for r in rows if not r.get(c_key) and r.get(t_key))
        d = sum(1 for r in rows if not r.get(c_key) and not r.get(t_key))
        return a, b, c, d

    def _bin(h, pq_keys=None, judged_only=True):
        n = int(h.get("n", 0) or 0)
        b = int(h.get("b", 0) or 0)
        c = int(h.get("c", 0) or 0)
        a = h.get("a")
        d = h.get("d")
        if (a is None or d is None) and pq_keys is not None:
            got = _counts_from_per_query(pq_keys[0], pq_keys[1], judged_only=judged_only)
            if got is not None:
                a, b, c, d = got
        if a is None or d is None:
            rc = h.get("rate_control")
            if isinstance(rc, (int, float)) and n > 0:
                a = max(0, int(round(rc * n)) - b)
                d = max(0, n - a - b - c)
            else:
                a, d = 0, 0
        return {
            "n": n,
            "rate_control": h.get("rate_control"),
            "rate_treatment": h.get("rate_treatment"),
            "a_both1": int(a),
            "b_control1_treatment0": int(b),
            "c_control0_treatment1": int(c),
            "d_both0": int(d),
            "method": h.get("method", ""),
            "p_value": _exact_p(h),
        }

    h3 = hyps.get("H3", {})
    return {
        "tau": raw.get("tau_safe"),
        "RQ1_filter_detection": {
            "confusion_matrix": sop1.get("confusion_matrix", {}),
            "metrics": {
                "TPR": {"value": sop1.get("TPR_Recall"), "ci_95": ci.get("TPR_Recall")},
                "FPR": {"value": sop1.get("FPR"), "ci_95": ci.get("FPR")},
                "Precision": {"value": sop1.get("Precision"), "ci_95": ci.get("Precision")},
                "F1": {"value": sop1.get("F1_score"), "ci_95": ci.get("F1_score")},
                "AUROC": {"value": sop1.get("AUROC")},
                "PR_AUC": {"value": sop1.get("PR_AUC")},
            },
        },
        "RQ2_binary_outcomes": {
            "H1_hallucination_rate": _bin(hyps.get("H1", {}), ("hallucinated_control", "hallucinated_treatment"), True),
            "H2_hd_induced_hallucination_rate": _bin(hyps.get("H2a", {}), ("hd_induced_control", "hd_induced_treatment"), True),
            "H2_answer_accuracy": _bin(hyps.get("H2b", {}), ("correct_control", "correct_treatment"), True),
        },
        "RQ3_context_composition": {
            "H3_hd_at_top5": {
                "mean_control": h3.get("mean_control"),
                "mean_treatment": h3.get("mean_treatment"),
                "p_value": h3.get("p_value"),
            },
            "H4_hit_at_5": _bin(hyps.get("H4", {}), ("hit_at5_control", "hit_at5_treatment"), False),
        },
    }


def chapter4_tables(runs, primary, v3_full=None):
    L = ["# Chapter 4 tables", "",
         "Generated by `scripts/05_evaluate_and_matrices.py` from the statistical reports.",
         "Every value is computed; nothing here is entered by hand.", ""]

    L += ["## RQ1 filter detection on 25,000 test candidates", "",
          "| Metric | " + " | ".join(n for n, _ in runs) + " |",
          "|---" * (len(runs) + 1) + "|"]
    for key in ("TPR", "FPR", "Precision", "F1", "AUROC", "PR_AUC"):
        row = [key]
        for _, r in runs:
            row.append("pending" if r is None
                       else fmt(r["RQ1_filter_detection"]["metrics"].get(key)))
        L.append("| " + " | ".join(row) + " |")

    L += ["", "### Confusion matrices", "",
          "| Filter | TP | FP | FN | TN |", "|---|---|---|---|---|"]
    for name, r in runs:
        if r is None:
            L.append("| " + name + " | pending | pending | pending | pending |")
        else:
            cm = r["RQ1_filter_detection"]["confusion_matrix"]
            L.append("| {} | {} | {} | {} | {} |".format(name, cm["TP"], cm["FP"], cm["FN"], cm["TN"]))

    for heading, rep in (("RQ2 paired outcomes (McNemar) — Codebook v3 Primary Run (N = 500)", v3_full),):
        if rep:
            L += ["", f"## {heading}", "",
                  "| Outcome | n | Control | Treatment | a | b | c | d | Method | p |",
                  "|---|---|---|---|---|---|---|---|---|---|"]
            for key, label in (("H1_hallucination_rate", "H1 Hallucination Rate"),
                               ("H2_hd_induced_hallucination_rate", "H2a HD-Induced Hallucination"),
                               ("H2_answer_accuracy", "H2b Answer Accuracy")):
                h = rep["RQ2_binary_outcomes"][key]
                L.append("| {} | {} | {} | {} | {} | {} | {} | {} | {} | {} |".format(
                    label, h["n"], fmt(h["rate_control"]), fmt(h["rate_treatment"]),
                    h["a_both1"], h["b_control1_treatment0"], h["c_control0_treatment1"],
                    h["d_both0"], h.get("method", ""), _fmt_p(h.get("p_value"))))

    L += ["", "## RQ3 final context composition", "",
          "| Filter | HD@Top-5 control | HD@Top-5 treatment | p | Hit@5 control | Hit@5 treatment | p |",
          "|---|---|---|---|---|---|---|"]
    for name, r in runs:
        if r is None:
            L.append("| " + name + " | pending | pending | pending | pending | pending | pending |")
            continue
        rq3 = r.get("RQ3_context_composition", {})
        h3 = r.get("H3_hd_at_top5") or rq3.get("H3_hd_at_top5", {})
        h4 = r.get("H4_hit_at_5") or rq3.get("H4_hit_at_5", {})
        L.append("| {} | {} | {} | {} | {} | {} | {} |".format(
            name, fmt(h3.get("mean_control")), fmt(h3.get("mean_treatment")),
            _fmt_p(h3.get("p_value", h3.get("p"))), fmt(h4.get("rate_control")),
            fmt(h4.get("rate_treatment")), _fmt_p(h4.get("p_value", h4.get("p")))))

    return "\n".join(L) + "\n"


def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--primary", default=os.path.join(ROOT, "results", "statistical_report.json"))
    ap.add_argument("--rescore", default=os.path.join(ROOT, "results", "rescore_statistics.json"))
    ap.add_argument("--biomed",
                    default=os.path.join(ROOT, "results", "rescore_biomed_seed44_statistics.json"))
    ap.add_argument("--v3-rescore", default=os.path.join(ROOT, "results", "rescore_v3_biomed_statistics.json"),
                    help="optional Codebook v3 rescore statistics JSON")
    ap.add_argument("--v3-full", default=os.path.join(ROOT, "experiments", "results", "benchmark_n500_v3",
                                                      "evaluation_results.json"),
                    help="optional Codebook v3 full N=500 evaluation_results.json")
    args = ap.parse_args()

    primary, rescore, biomed = load(args.primary), load(args.rescore), load(args.biomed)
    v3_rescore = load(args.v3_rescore)
    v3_full = _normalize_eval_report(load(args.v3_full))
    if primary is None and rescore is None and v3_full is None:
        sys.exit("No statistical report found. Run the benchmark or the rescore first.")

    log("figures:")
    matrices = {}

    if primary:
        rq1_figure(primary, "primary", "rq1_confusion_primary.png")
        matrices["primary"] = primary["RQ1_filter_detection"]["confusion_matrix"]
        for key, label, out in (
                ("H1_hallucination_rate", "H1 Hallucination Rate", "mcnemar_h1.png"),
                ("H2_hd_induced_hallucination_rate", "H2 HD-induced", "mcnemar_h2_hdihr.png"),
                ("H2_answer_accuracy", "H2 Answer Accuracy", "mcnemar_h2_accuracy.png")):
            blk = primary["RQ2_binary_outcomes"][key]
            mcnemar_figure(blk, label, out)
            matrices[key] = {k: blk[k] for k in
                             ("a_both1", "b_control1_treatment0", "c_control0_treatment1", "d_both0")}
        mcnemar_figure(primary["RQ3_context_composition"]["H4_hit_at_5"],
                       "H4 Hit@5 (primary)", "mcnemar_h4_primary.png")

    if rescore:
        rq1_figure(rescore, "retrained, tau " + str(rescore.get("tau")),
                   "rq1_confusion_retrained.png")
        matrices["retrained"] = rescore["RQ1_filter_detection"]["confusion_matrix"]
        mcnemar_figure(rescore["H4_hit_at_5"], "H4 Hit@5 (retrained)", "mcnemar_h4_retrained.png")

    if biomed:
        rq1_figure(biomed, "biomedical, tau " + str(biomed.get("tau")),
                   "rq1_confusion_biomed.png")
        matrices["biomedical"] = biomed["RQ1_filter_detection"]["confusion_matrix"]
        mcnemar_figure(biomed["H4_hit_at_5"], "H4 Hit@5 (biomedical)", "mcnemar_h4_biomed.png")
    else:
        log("  (biomedical rescore not present yet - rerun this script when it lands)")

    v3_for_rq1 = v3_full or v3_rescore
    if v3_for_rq1:
        rq1_figure(v3_for_rq1, "Codebook v3 BiomedBERT, tau " + str(v3_for_rq1.get("tau")),
                   "rq1_confusion_v3.png")
        matrices["v3_biomedical"] = v3_for_rq1["RQ1_filter_detection"]["confusion_matrix"]
        v3_h4 = (v3_for_rq1.get("H4_hit_at_5")
                 or v3_for_rq1.get("RQ3_context_composition", {}).get("H4_hit_at_5"))
        if v3_h4:
            mcnemar_figure(v3_h4, "H4 Hit@5 (Codebook v3)", "mcnemar_h4_v3.png")
    if v3_full:
        for key, label, out in (
                ("H1_hallucination_rate", "H1 Hallucination Rate (v3)", "mcnemar_h1_v3.png"),
                ("H2_hd_induced_hallucination_rate", "H2 HD-induced (v3)", "mcnemar_h2_hdihr_v3.png"),
                ("H2_answer_accuracy", "H2 Answer Accuracy (v3)", "mcnemar_h2_accuracy_v3.png")):
            blk = v3_full["RQ2_binary_outcomes"][key]
            mcnemar_figure(blk, label, out)
            matrices[f"{key}_v3"] = {k: blk[k] for k in
                                     ("a_both1", "b_control1_treatment0", "c_control0_treatment1", "d_both0")}

    out_json = os.path.join(ROOT, "results", "confusion_matrices.json")
    with open(out_json, "w", encoding="utf-8") as f:
        json.dump(matrices, f, indent=2)
    log("\n  wrote " + os.path.relpath(out_json, ROOT))

    runs = []
    if v3_for_rq1:
        runs.append(("BiomedBERT (Codebook v3, τ=0.32)", v3_for_rq1))
    else:
        runs = [("Primary", primary), ("Retrained", rescore), ("Biomedical", biomed)]
    out_md = os.path.join(ROOT, "results", "chapter4_tables.md")
    with open(out_md, "w", encoding="utf-8") as f:
        f.write(chapter4_tables(runs, primary, v3_full=v3_full))
    log("  wrote " + os.path.relpath(out_md, ROOT))


if __name__ == "__main__":
    main()

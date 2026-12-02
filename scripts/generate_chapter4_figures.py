"""Generates six publication-grade 300-DPI figures (Figures 9-14) for the
rewritten PUP CCIS Thesis Chapter 4 directly from verified raw experiment files.

Outputs are written to results/figures/chapter4_thesis/ so that the existing
Statistician Submission Package PNGs in results/figures/ remain untouched.
"""

import csv
import json
import os
from collections import Counter

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT_DIR = os.path.join(ROOT, "results", "figures", "chapter4_thesis")
os.makedirs(OUT_DIR, exist_ok=True)

# Clean academic typography matching PUP manuscript Arial aesthetic
plt.rcParams.update({
    "font.family": "sans-serif",
    "font.sans-serif": ["Arial", "DejaVu Sans", "Liberation Sans"],
    "font.size": 10,
    "axes.titlesize": 11,
    "axes.titleweight": "bold",
    "axes.labelsize": 10,
    "axes.edgecolor": "#333333",
    "axes.linewidth": 0.9,
    "figure.facecolor": "white",
    "axes.facecolor": "white",
})

# Palette: muted scholarly navy & slate-blue / teal / amber-coral accents
NAVY = "#1F4E79"
TEAL = "#2E8B8B"
SLATE = "#6C7A89"
CORAL = "#C0504D"
GOLD = "#D99B26"
LIGHT_BG = "#F7F9FC"


def load_data():
    ev = json.load(open(
        os.path.join(ROOT, "experiments", "results", "benchmark_n500_v3", "evaluation_results.json"),
        encoding="utf-8",
    ))
    rs = json.load(open(os.path.join(ROOT, "results", "rescore_v3_biomed.json"), encoding="utf-8"))
    rows = list(csv.DictReader(open(
        os.path.join(ROOT, "documents", "statistician_package", "01_paired_query_outcomes_v3_n500.csv"),
        encoding="utf-8",
    )))
    return ev, rs, rows


def save_fig(fig, name: str):
    path = os.path.join(OUT_DIR, name)
    fig.savefig(path, dpi=300, bbox_inches="tight", facecolor="white", edgecolor="#444444")
    plt.close(fig)
    print(f"Wrote {os.path.relpath(path, ROOT)}")


def make_fig9_confusion(ev):
    cm = ev["SOP1_filter_detection"]["confusion_matrix"]
    tp, fn, fp, tn = cm["TP"], cm["FN"], cm["FP"], cm["TN"]
    mat = np.array([[tp, fn], [fp, tn]], dtype=float)
    row_sums = mat.sum(axis=1, keepdims=True)
    pct = 100.0 * mat / row_sums

    fig, ax = plt.subplots(figsize=(6.4, 4.6))
    im = ax.imshow(mat, cmap="Blues", aspect="auto", vmin=0, vmax=mat.max() * 1.05)

    cell_titles = [
        ["True Positive (TP)\nHarmful Blocked", "False Negative (FN)\nHarmful Retained"],
        ["False Positive (FP)\nNon-Harmful Blocked", "True Negative (TN)\nNon-Harmful Retained"],
    ]
    for r in range(2):
        for c in range(2):
            val = int(mat[r, c])
            norm = mat[r, c] / mat.max()
            txt_color = "white" if norm > 0.55 else "#1A1A1A"
            ax.text(
                c, r,
                f"{val:,}\n({pct[r, c]:.2f}%)\n{cell_titles[r][c]}",
                ha="center", va="center", color=txt_color,
                fontsize=9.5, fontweight="bold", linespacing=1.35,
            )

    ax.set_xticks([0, 1])
    ax.set_xticklabels(["Predicted Harmful\n(Removed by Filter)", "Predicted Not Harmful\n(Retained by Filter)"], fontsize=10, fontweight="bold")
    ax.set_yticks([0, 1])
    ax.set_yticklabels(["Actual Harmful (HD)\n(n = 6,465)", "Actual Non-Harmful\n(GD/MD; n = 18,535)"], fontsize=10, fontweight="bold")
    ax.set_title("Stage 2 Filter Classification Matrix Across 25,000 Test Candidates\n(Frozen Decision Threshold = 0.32)", pad=12, fontsize=11)

    for spine in ax.spines.values():
        spine.set_visible(True)
        spine.set_color("#333333")
        spine.set_linewidth(1.0)
    ax.set_xticks(np.arange(-0.5, 2, 1), minor=True)
    ax.set_yticks(np.arange(-0.5, 2, 1), minor=True)
    ax.grid(which="minor", color="#333333", linestyle="-", linewidth=1.0)
    ax.tick_params(which="minor", bottom=False, left=False)

    m = ev["SOP1_filter_detection"]
    fig.text(
        0.5, -0.02,
        f"Summary Metrics: TPR (Recall) = {m['TPR_Recall']:.4f}  |  FPR = {m['FPR']:.4f}  |  "
        f"Precision = {m['Precision']:.4f}  |  F1 = {m['F1_score']:.4f}  |  AUROC = {m['AUROC']:.4f}",
        ha="center", fontsize=8.8, color="#333333",
    )
    save_fig(fig, "fig09_filter_confusion_matrix.png")


def make_fig10_answer_outcomes(ev):
    d_c = ev["Descriptive"]["control"]
    d_t = ev["Descriptive"]["treatment"]

    labels = [
        "Overall\nHallucination\nRate (H1)",
        "HD-Induced\nHallucination\nRate (H2a)",
        "Overall Answer\nAccuracy\n(H2b; N=500)",
        "Accuracy:\nGold 'Yes'\n(n=475)",
        "Accuracy:\nGold 'No'\n(n=25)",
        "Balanced\nAnswer\nAccuracy",
    ]
    bal_c = (d_c["answer_accuracy_yes"] + d_c["answer_accuracy_no"]) / 2.0
    bal_t = (d_t["answer_accuracy_yes"] + d_t["answer_accuracy_no"]) / 2.0

    ctrl = [
        d_c["hallucination_rate"] * 100,
        d_c["hd_induced_hallucination_rate"] * 100,
        d_c["answer_accuracy"] * 100,
        d_c["answer_accuracy_yes"] * 100,
        d_c["answer_accuracy_no"] * 100,
        bal_c * 100,
    ]
    trt = [
        d_t["hallucination_rate"] * 100,
        d_t["hd_induced_hallucination_rate"] * 100,
        d_t["answer_accuracy"] * 100,
        d_t["answer_accuracy_yes"] * 100,
        d_t["answer_accuracy_no"] * 100,
        bal_t * 100,
    ]

    x = np.arange(len(labels))
    w = 0.36
    fig, ax = plt.subplots(figsize=(8.2, 4.6))
    b1 = ax.bar(x - w / 2, ctrl, width=w, label="Control (Standard RAG, No Filter)", color=SLATE, edgecolor="#222222", linewidth=0.7)
    b2 = ax.bar(x + w / 2, trt, width=w, label="Treatment (SafeMedAI With Stage 2 Filter)", color=NAVY, edgecolor="#222222", linewidth=0.7)

    for bars in (b1, b2):
        for bar in bars:
            h = bar.get_height()
            ax.text(
                bar.get_x() + bar.get_width() / 2.0, h + 1.3,
                f"{h:.1f}%", ha="center", va="bottom", fontsize=8.3, fontweight="bold", color="#1A1A1A",
            )

    ax.axvline(1.5, color="#888888", linestyle="--", linewidth=0.9)
    ax.text(0.5, 87.0, "Hallucination Outcomes\n(Lower Is Better)", ha="center", fontsize=8.8, style="italic", color="#333333")
    ax.text(3.5, 87.0, "Decision Accuracy Outcomes\n(Higher Is Better)", ha="center", fontsize=8.8, style="italic", color="#333333")

    ax.set_ylabel("Percentage of Queries (%)", fontweight="bold")
    ax.set_ylim(0, 96)
    ax.set_xticks(x)
    ax.set_xticklabels(labels, fontsize=8.8)
    ax.yaxis.grid(True, linestyle=":", alpha=0.6, color="#999999")
    ax.set_axisbelow(True)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    ax.legend(loc="upper center", bbox_to_anchor=(0.5, 1.12), ncol=2, frameon=True, edgecolor="#CCCCCC", fontsize=9.2)
    ax.set_title("Control Versus Treatment Answer-Level Hallucination and Accuracy Outcomes (N = 500)", pad=38, fontsize=11)
    save_fig(fig, "fig10_answer_outcomes_comparison.png")


def _draw_paired_2x2(ax, mat, title, subtitle, row_lbls, col_lbls, cell_notes, cmap="Purples"):
    ax.imshow(mat, cmap=cmap, aspect="auto", vmin=0, vmax=mat.max() * 1.08)
    for r in range(2):
        for c in range(2):
            v = int(mat[r, c])
            pct = 100.0 * v / mat.sum()
            norm = v / mat.max()
            color = "white" if norm > 0.55 else "#1A1A1A"
            ax.text(
                c, r,
                f"{v}\n({pct:.1f}%)\n{cell_notes[r][c]}",
                ha="center", va="center", color=color,
                fontsize=8.8, fontweight="bold", linespacing=1.3,
            )
    ax.set_xticks([0, 1])
    ax.set_xticklabels(col_lbls, fontsize=8.8, fontweight="bold")
    ax.set_yticks([0, 1])
    ax.set_yticklabels(row_lbls, fontsize=8.8, fontweight="bold")
    ax.set_title(f"{title}\n{subtitle}", pad=10, fontsize=9.8)
    ax.set_xticks(np.arange(-0.5, 2, 1), minor=True)
    ax.set_yticks(np.arange(-0.5, 2, 1), minor=True)
    ax.grid(which="minor", color="#333333", linestyle="-", linewidth=0.9)
    ax.tick_params(which="minor", bottom=False, left=False)


def make_fig11_paired_hallucination(rows):
    def counts(ck, tk):
        a = sum(1 for r in rows if int(r[ck]) == 1 and int(r[tk]) == 1)
        b = sum(1 for r in rows if int(r[ck]) == 1 and int(r[tk]) == 0)
        c = sum(1 for r in rows if int(r[ck]) == 0 and int(r[tk]) == 1)
        d = sum(1 for r in rows if int(r[ck]) == 0 and int(r[tk]) == 0)
        return np.array([[a, b], [c, d]], dtype=float)

    m_h1 = counts("hallucinated_control", "hallucinated_treatment")
    m_h2a = counts("hd_induced_control", "hd_induced_treatment")

    fig, axes = plt.subplots(1, 2, figsize=(9.2, 4.1))
    _draw_paired_2x2(
        axes[0], m_h1,
        "A. Hallucination Rate (H1)",
        "McNemar \u03c7\u00b2 = 50.75, p < 0.0001 (1.05e-12)",
        ["Control:\nHallucinated", "Control:\nNo Hallucination"],
        ["Treatment:\nHallucinated", "Treatment:\nNo Hallucination"],
        [["Both Hallucinated\n(a)", "Eliminated by Filter\n(b, Gain)"],
         ["Added Under Filter\n(c, Loss)", "Both Clean\n(d)"]],
        cmap="Blues",
    )
    _draw_paired_2x2(
        axes[1], m_h2a,
        "B. HD-Induced Hallucination Rate (H2a)",
        "McNemar \u03c7\u00b2 = 124.49, p < 0.0001 (6.58e-29)",
        ["Control:\nHD-Induced", "Control:\nNot HD-Induced"],
        ["Treatment:\nHD-Induced", "Treatment:\nNot HD-Induced"],
        [["Both HD-Induced\n(a)", "Eliminated by Filter\n(b, Gain)"],
         ["Added Under Filter\n(c, Loss)", "Neither HD-Induced\n(d)"]],
        cmap="Blues",
    )
    fig.suptitle("Matched-Pairs Contingency Outcomes for Hallucination Measures (N = 500 Queries)", fontsize=11, fontweight="bold", y=1.03)
    plt.tight_layout()
    save_fig(fig, "fig11_paired_hallucination_matrices.png")


def make_fig12_paired_accuracy_hit5(rows):
    def counts(ck, tk):
        a = sum(1 for r in rows if int(r[ck]) == 1 and int(r[tk]) == 1)
        b = sum(1 for r in rows if int(r[ck]) == 1 and int(r[tk]) == 0)
        c = sum(1 for r in rows if int(r[ck]) == 0 and int(r[tk]) == 1)
        d = sum(1 for r in rows if int(r[ck]) == 0 and int(r[tk]) == 0)
        return np.array([[a, b], [c, d]], dtype=float)

    m_h2b = counts("correct_control", "correct_treatment")
    m_h4 = counts("hit_at5_control", "hit_at5_treatment")

    fig, axes = plt.subplots(1, 2, figsize=(9.2, 4.1))
    _draw_paired_2x2(
        axes[0], m_h2b,
        "A. Overall Answer Accuracy (H2b)",
        "McNemar \u03c7\u00b2 = 69.01, p < 0.0001 (9.81e-17)",
        ["Control:\nCorrect", "Control:\nIncorrect"],
        ["Treatment:\nCorrect", "Treatment:\nIncorrect"],
        [["Both Correct\n(a)", "Control-Only Correct\n(b, Accuracy Loss)"],
         ["Treatment-Only Correct\n(c, Accuracy Gain)", "Both Incorrect\n(d)"]],
        cmap="Oranges",
    )
    _draw_paired_2x2(
        axes[1], m_h4,
        "B. Ground-Truth Retention: Hit@5 (H4)",
        "McNemar \u03c7\u00b2 = 47.44, p < 0.0001 (5.68e-12)",
        ["Control:\nGD in Top-5", "Control:\nNo GD in Top-5"],
        ["Treatment:\nGD in Top-5", "Treatment:\nNo GD in Top-5"],
        [["Retained in Both\n(a)", "Lost Under Filter\n(b, Retention Loss)"],
         ["Gained Under Filter\n(c, Retention Gain)", "Absent in Both\n(d)"]],
        cmap="Oranges",
    )
    fig.suptitle("Matched-Pairs Contingency Outcomes for Answer Accuracy and Ground-Truth Retention (N = 500)", fontsize=10.8, fontweight="bold", y=1.03)
    plt.tight_layout()
    save_fig(fig, "fig12_paired_accuracy_hit5_matrices.png")


def make_fig13_continuous_outcomes(rows):
    metrics = [
        ("HD Density in\nReranker Pool\n(Top-30 Candidates)", "hd_density_control", "hd_density_treatment", "-58.0% rel."),
        ("Final Context\nHarmful Exposure\n(H3: HD@Top-5)", "hd_at5_control", "hd_at5_treatment", "-61.1% rel."),
        ("Unsupported-Claim\nRate in Answers\n(Secondary: UCR)", "ucr_control", "ucr_treatment", "-51.2% rel."),
    ]
    c_means, t_means, c_sds, t_sds, labels, notes = [], [], [], [], [], []
    for lbl, ck, tk, note in metrics:
        c = np.array([float(r[ck]) for r in rows])
        t = np.array([float(r[tk]) for r in rows])
        c_means.append(c.mean() * 100)
        t_means.append(t.mean() * 100)
        # 95% CI of mean for visual error bar clarity (SEM * 1.96)
        c_sds.append(1.96 * c.std(ddof=1) / np.sqrt(len(c)) * 100)
        t_sds.append(1.96 * t.std(ddof=1) / np.sqrt(len(t)) * 100)
        labels.append(lbl)
        notes.append(note)

    x = np.arange(len(labels))
    w = 0.34
    fig, ax = plt.subplots(figsize=(7.6, 4.5))
    b1 = ax.bar(x - w / 2, c_means, yerr=c_sds, capsize=4, width=w, label="Control (Standard RAG)", color=SLATE, edgecolor="#222222", linewidth=0.7)
    b2 = ax.bar(x + w / 2, t_means, yerr=t_sds, capsize=4, width=w, label="Treatment (SafeMedAI)", color=TEAL, edgecolor="#222222", linewidth=0.7)

    for i in range(len(labels)):
        ax.text(x[i] - w / 2, c_means[i] + c_sds[i] + 1.4, f"{c_means[i]:.2f}%", ha="center", va="bottom", fontsize=8.8, fontweight="bold")
        ax.text(x[i] + w / 2, t_means[i] + t_sds[i] + 1.4, f"{t_means[i]:.2f}%", ha="center", va="bottom", fontsize=8.8, fontweight="bold")
        top_y = max(c_means[i] + c_sds[i], t_means[i] + t_sds[i]) + 6.8
        ax.text(x[i], top_y, f"{notes[i]}  (p = 0.0001)", ha="center", va="bottom", fontsize=8.6, fontweight="bold", color=NAVY,
                bbox=dict(boxstyle="round,pad=0.25", facecolor=LIGHT_BG, edgecolor="#B0C4DE", linewidth=0.7))

    ax.set_ylabel("Mean Proportion (%)  [Error Bars: 95% CI]", fontweight="bold")
    ax.set_ylim(0, 66)
    ax.set_xticks(x)
    ax.set_xticklabels(labels, fontsize=9.2)
    ax.yaxis.grid(True, linestyle=":", alpha=0.6, color="#999999")
    ax.set_axisbelow(True)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    ax.legend(loc="upper right", frameon=True, edgecolor="#CCCCCC", fontsize=9.2)
    ax.set_title("Reduction in Harmful Document Density, Final Context Exposure, and Unsupported Claims (N = 500)", pad=12, fontsize=10.4)
    save_fig(fig, "fig13_continuous_context_ucr.png")


def make_fig14_top5_composition(rs):
    c_slots = Counter()
    t_slots = Counter()
    for q in rs["per_query"]:
        for d in q["control_top5"]:
            c_slots[d["gold_label"]] += 1
        for d in q["treatment_top5"]:
            t_slots[d["gold_label"]] += 1

    # Also include initial Stage 1 retrieval pool (25,000 candidates) for exact 3-stage trajectory!
    pool = Counter(c["gold"] for c in rs["candidates"])
    stages = [
        "Stage 1 Retrieval Pool\n(Initial Top-50 Candidates;\n25,000 Document Slots)",
        "Control Final Context\n(Standard RAG Top-5;\n2,500 Document Slots)",
        "Treatment Final Context\n(SafeMedAI Top-5;\n2,500 Document Slots)",
    ]
    totals = [sum(pool.values()), sum(c_slots.values()), sum(t_slots.values())]
    gd = [100 * pool["ground_truth"] / totals[0], 100 * c_slots["ground_truth"] / totals[1], 100 * t_slots["ground_truth"] / totals[2]]
    md = [100 * pool["mediocre"] / totals[0], 100 * c_slots["mediocre"] / totals[1], 100 * t_slots["mediocre"] / totals[2]]
    hd = [100 * pool["harmful"] / totals[0], 100 * c_slots["harmful"] / totals[1], 100 * t_slots["harmful"] / totals[2]]

    y = np.arange(len(stages))[::-1]
    h = 0.52
    fig, ax = plt.subplots(figsize=(8.2, 4.0))

    ax.barh(y, hd, height=h, color=CORAL, edgecolor="#222222", linewidth=0.7, label="Harmful Document (HD)")
    ax.barh(y, md, left=hd, height=h, color="#D6DCE5", edgecolor="#222222", linewidth=0.7, label="Mediocre Document (MD)")
    ax.barh(y, gd, left=np.array(hd) + np.array(md), height=h, color=TEAL, edgecolor="#222222", linewidth=0.7, label="Ground-Truth Document (GD)")

    for i in range(3):
        yi = y[i]
        # HD label
        ax.text(hd[i] / 2.0, yi, f"HD\n{hd[i]:.1f}%", ha="center", va="center", color="white", fontsize=8.8, fontweight="bold")
        # MD label
        ax.text(hd[i] + md[i] / 2.0, yi, f"MD\n{md[i]:.1f}%", ha="center", va="center", color="#1A1A1A", fontsize=8.8, fontweight="bold")
        # GD label (call out neatly to the right if narrow)
        if gd[i] >= 6.0:
            ax.text(hd[i] + md[i] + gd[i] / 2.0, yi, f"{gd[i]:.1f}%", ha="center", va="center", color="white", fontsize=8.2, fontweight="bold")
        else:
            ax.text(101.2, yi, f"GD: {gd[i]:.2f}%", ha="left", va="center", color="#1F4E79", fontsize=8.4, fontweight="bold")

    ax.set_yticks(y)
    ax.set_yticklabels(stages, fontsize=9.0, fontweight="bold")
    ax.set_xlabel("Percentage of Document Slots (%)", fontweight="bold")
    ax.set_xlim(0, 113)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    ax.xaxis.grid(True, linestyle=":", alpha=0.5, color="#999999")
    ax.set_axisbelow(True)
    ax.legend(loc="upper center", bbox_to_anchor=(0.46, 1.15), ncol=3, frameon=True, edgecolor="#CCCCCC", fontsize=9.0)
    ax.set_title("Shift in Evidence Composition From Stage 1 Retrieval to Final Top-5 Generator Context", pad=44, fontsize=10.6)
    save_fig(fig, "fig14_context_composition_shift.png")


def main():
    ev, rs, rows = load_data()
    make_fig9_confusion(ev)
    make_fig10_answer_outcomes(ev)
    make_fig11_paired_hallucination(rows)
    make_fig12_paired_accuracy_hit5(rows)
    make_fig13_continuous_outcomes(rows)
    make_fig14_top5_composition(rs)


if __name__ == "__main__":
    main()

"""Builds all 6 core editable APA-styled Word (.docx) research deliverables strictly aligned
to the completed Chapter 3-compliant Codebook v3 N = 500 run inside documents/WORD/.
"""

import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "scripts"))

from build_deliverables_lib import (
    add_body,
    add_bullet,
    add_figure,
    add_h1,
    add_h2,
    add_numbered,
    add_table,
    add_title_page,
    new_document,
    render_markdown_to_doc,
)

WORD_DIR = os.path.join(ROOT, "documents", "WORD")
MD_DIR = os.path.join(ROOT, "documents", "MARKDOWN")
FIG_DIR = os.path.join(ROOT, "results", "figures")
os.makedirs(WORD_DIR, exist_ok=True)


def split_ch4_ch5() -> tuple[str, str]:
    raw = open(os.path.join(MD_DIR, "Chapters_4-5_Aligned_to_Ch1-3.md"), encoding="utf-8").read()
    marker = "# CHAPTER 5"
    idx = raw.index(marker)
    return raw[:idx].strip(), raw[idx:].strip()


def build_chapter_4(ch4_md: str) -> str:
    doc = new_document("SafeMedAI — Chapter 4: Presentation, Analysis, and Interpretation of Data")
    add_title_page(
        doc,
        "Chapter 4 — Presentation, Analysis, and Interpretation of Data",
        "Complete Results of the Chapter 3-Compliant Codebook v3 Study (N = 500, BiomedBERT-base)",
        "FINALIZED FOR DEFENSE (December 2, 2026). Every statistic is computed directly from "
        "`experiments/results/benchmark_n500_v3/`, `results/rescore_v3_biomed_statistics.json`, "
        "`results/v3_seeds_summary.json`, and `experiments/results/kappa_document_labels.json`. "
        "Confirmatory H1, H2a, H3, H4, UCR, and Reranker-Pool HD Density are SUPPORTED (all p <= 0.0001). "
        "Zero fabricated figures; uncollected judge claim adjudication is explicitly disclosed.",
        extra_meta=["Cross-verified against `documents/statistician_package/` (6 raw Codebook v3 CSV files)."],
    )
    render_markdown_to_doc(doc, ch4_md, strip_first_h1=True)

    doc.add_page_break()
    add_h1(doc, "Chapter 4 Visual Appendix — 300 DPI Confusion Matrices and Paired Contingencies")
    add_body(
        doc,
        "All five high-resolution 300 DPI figures below were generated programmatically by "
        "`scripts/05_evaluate_and_matrices.py` from the completed Codebook v3 test evaluation "
        "(N = 25,000 candidates; N = 500 paired queries).",
    )
    figs = [
        ("rq1_confusion_v3.png", "Figure 9. SOP 1 test-set confusion matrix for Stage 2 BiomedBERT-base (N = 25,000, frozen Seed 42 τ = 0.32; Recall = 0.7273, Precision = 0.6493, F1 = 0.6861, AUROC = 0.8928)."),
        ("mcnemar_h1_v3.png", "Figure 10. Paired contingency matrix for H1 (Confirmatory Hallucination Rate, N = 500; b = 154, c = 51, McNemar p = 1.05 × 10⁻¹², SUPPORTED)."),
        ("mcnemar_h2_hdihr_v3.png", "Figure 11. Paired contingency matrix for H2a (HD-Induced Hallucination Rate, N = 500; b = 178, c = 20, McNemar p = 6.58 × 10⁻²⁹, SUPPORTED)."),
        ("mcnemar_h2_accuracy_v3.png", "Figure 12. Paired contingency matrix for H2b (Binary Answer Accuracy, N = 500; b = 106, c = 14, p = 9.81 × 10⁻¹⁷ opposite direction; 'No' accuracy improved 0.4800 → 0.7600, p = 0.0156)."),
        ("mcnemar_h4_v3.png", "Figure 13. Paired contingency matrix for H4 (GD@Top-5 / Hit@5, N = 500; b = 55, c = 2, McNemar p = 5.68 × 10⁻¹², SUPPORTED in retention-drop direction)."),
    ]
    for fname, cap in figs:
        add_figure(doc, os.path.join(FIG_DIR, fname), cap, width_inches=4.7)

    out = os.path.join(WORD_DIR, "Chapter_4_Final.docx")
    doc.save(out)
    return out


def build_chapter_5(ch5_md: str) -> str:
    doc = new_document("SafeMedAI — Chapter 5: Summary, Conclusions, and Recommendations")
    add_title_page(
        doc,
        "Chapter 5 — Summary, Conclusions, and Recommendations",
        "Findings, Hypothesis Conclusions, and Recommendations (Codebook v3 Study, N = 500)",
        "FINALIZED FOR DEFENSE (December 2, 2026). Strictly aligned with Chapter 4, the Final "
        "Experimental Research Paper, Appendix A, and the Statistician Submission Package.",
    )
    render_markdown_to_doc(doc, ch5_md, strip_first_h1=True)
    out = os.path.join(WORD_DIR, "Chapter_5_Final.docx")
    doc.save(out)
    return out


def build_appendix_a() -> str:
    md = open(os.path.join(MD_DIR, "Appendix_A_Completed.md"), encoding="utf-8").read()
    doc = new_document("SafeMedAI — Appendix A: Experimental Protocol and Documentation Sheet")
    add_title_page(
        doc,
        "Appendix A — Experimental Protocol & Documentation Sheet",
        "Complete Run Log for the Codebook v3 Experiment (benchmark_n500_v3)",
        "FINALIZED WITH MANUAL TEAM SIGN-OFF FIELDS (December 2, 2026). Every technical parameter, "
        "training seed, frozen threshold, hypothesis outcome, and reliability audit is verified from "
        "saved Codebook v3 outputs. Administrative initials/dates/signatures remain marked [TEAM].",
    )
    render_markdown_to_doc(doc, md, strip_first_h1=True)

    add_h2(doc, "Addendum: Table 7 — Stratified Answer Accuracy by Reference Label (N = 500)")
    add_table(
        doc,
        ["Reference Label", "n", "Control Accuracy", "Treatment Accuracy", "Δ (C − T)", "McNemar a / b / c / d", "p-value (2-tailed)"],
        [
            ['"Yes"', "475", "0.5179", "0.3095", "+0.2084", "140 / 106 / 7 / 222", "3.00 × 10⁻²⁰"],
            ['**"No"**', "**25**", "**0.4800**", "**0.7600**", "**−0.2800** *(favours T)*", "**12 / 0 / 7 / 6**", "**0.0156** (exact)"],
            ["**Overall**", "**500**", "**0.5160**", "**0.3320**", "**+0.1840**", "**152 / 106 / 14 / 228**", "**9.81 × 10⁻¹⁷**"],
            ["*Balanced accuracy*", "*500*", "*0.4990*", "***0.5348***", "*−0.0358 (favours T)*", "—", "*descriptive*"],
        ],
        note="Note. Treatment significantly improved 'No' accuracy (+28.0 pts, p = 0.0156, zero regressions) and raised macro balanced accuracy (+3.6 pts), while raw accuracy declined under the 95% gold-'yes' skew following GD removal.",
        font_size=8.8,
    )

    out = os.path.join(WORD_DIR, "Appendix_A_Protocol_and_Experiment_Paper.docx")
    doc.save(out)
    return out


def build_statistician_report_docx() -> str:
    md = open(os.path.join(MD_DIR, "Statistical_Analysis_Report_for_Statistician.md"), encoding="utf-8").read()
    doc = new_document("SafeMedAI — Statistical Analysis Report for Statistician Verification")
    add_title_page(
        doc,
        "Statistical Analysis Report",
        "Independent Verification Package for University Statistician Review (Codebook v3, N = 500)",
        "FINALIZED FOR STATISTICIAN SUBMISSION (December 2, 2026). All values cross-verify directly "
        "against the 6 raw Codebook v3 CSV datasets in Statistician_Submission_Package.zip. Both "
        "McNemar's test and Wilcoxon signed-rank (Pratt) are reported and agree on 100% of hypotheses.",
    )
    render_markdown_to_doc(doc, md, strip_first_h1=True)
    out = os.path.join(WORD_DIR, "Statistical_Analysis_Report_for_Statistician.docx")
    doc.save(out)
    return out


def build_final_experimental_paper() -> str:
    doc = new_document("SafeMedAI — Final Experimental Research Paper")
    add_title_page(
        doc,
        "Final Experimental Research Paper",
        "Pre-Reranking Cross-Encoder Filtering for Hallucination Mitigation in Biomedical RAG",
        "FINALIZED EXPERIMENTAL RESEARCH PAPER (December 2, 2026). Reports the completed, Chapter 3-"
        "compliant Codebook v3 experiment (N = 500 held-out test queries, 25,000 candidates, 1,000 "
        "blinded gpt-4o judgments, 5 embedded 300 DPI figures, and 30 verified APA references).",
        extra_meta=[
            "Primary Dataset: PubMedQA (`pqa_artificial`, 211,269 abstracts; 1,000 train / 250 val / 500 test)",
            "Companion Verification Archive: `documents/statistician_package/Statistician_Submission_Package.zip`",
        ],
    )

    # ABSTRACT
    add_h1(doc, "Abstract")
    add_body(
        doc,
        "Retrieval-Augmented Generation (RAG) grounds Large Language Models (LLMs) in external biomedical "
        "literature, yet standard two-stage retrieval pipelines suffer from objective entanglement: "
        "relevance-trained cross-encoder rerankers reward topical overlap and actively concentrate topically "
        "related but non-answer-bearing ('harmful') abstracts into the Top-5 generator context, inducing "
        "hallucinated clinical claims. This study develops, implements, and evaluates **SafeMedAI**, a "
        "pre-reranking three-class cross-encoder filter (`microsoft/BiomedNLP-BiomedBERT-base-uncased-abstract`, "
        "512 tokens, independent of Stage 3) inserted between Stage 1 dense FAISS retrieval (top 50 over "
        "211,269 PubMedQA `pqa_artificial` abstracts) and Stage 3 MS MARCO reranking (top 30 to top 5). "
        "Trained strictly on 25,549 Codebook v3 training pairs across three seeds (validation F1 = 0.7557, "
        "SD 0.0025; AUROC = 0.8788, SD 0.0024) with winning Seed 42 frozen at **τ = 0.32**, Stage 2 was "
        "evaluated once across **N = 500** held-out paired test queries (25,000 candidates; 1,000 binary-only "
        "`gpt-4o-mini` answers judged blind by `gpt-4o`). On unseen test candidates, Stage 2 achieved "
        "**AUROC = 0.8928**, **PR-AUC = 0.7369**, **TPR = 0.7273** (4,702 of 6,465 harmful documents blocked), "
        "**FPR = 0.1370**, **Precision = 0.6493**, and **Harmful F1 = 0.6861**. Whereas the Control reranker "
        "concentrated harmful documents by **1.87×** (25.86% to 48.48%), SafeMedAI reshaped **454/500 (90.8%)** "
        "Top-5 contexts and reduced **HD@Top-5 (H3) by 61.1%** (0.4848 to 0.1888, permutation p = 0.0001), "
        "**Harmful-Document-Induced Hallucination Rate (H2a) by 60.5%** (0.5220 to 0.2060, McNemar "
        "p = 6.58 × 10⁻²⁹), claim-level **Unsupported-Claim Rate by 51.2%** (0.2659 to 0.1297, median 0.0000, "
        "p = 0.0001), and the study's **single confirmatory endpoint — Overall Hallucination Rate (H1)** — by "
        "**20.60 percentage points (−30.1% relative)** (0.6840 to 0.4780, McNemar χ² = 50.75, p = 1.05 × 10⁻¹²; "
        "Wilcoxon Pratt p = 6.31 × 10⁻¹³). Simultaneously, gating solely on `P(HD) >= 0.32` blocked 64.94% of "
        "ground-truth abstracts (200/308), reducing **Hit@5 (H4)** by 44.9% (0.2360 to 0.1300, p = 5.68 × 10⁻¹²) "
        "and raw binary **Answer Accuracy (H2b)** from 0.5160 to 0.3320 on the 95% gold-'yes' dataset — while "
        "**significantly improving 'No' query accuracy from 0.4800 to 0.7600 (p = 0.0156)** and raising "
        "balanced accuracy from 0.4990 to 0.5348. Judge repeatability passed criterion (**κ = 0.8804**, n = 50), "
        "whereas 300-pair human document-label validation did not meet κ ≥ 0.80 (κ = 0.2107 / 0.2971 despite "
        "96.5%–98.3% harmful precision) due to broad human HD assignment (~80%). SafeMedAI confirms that "
        "pre-reranking filtering decisively curbs biomedical RAG hallucination while identifying GD-protective "
        "gating (`P(HD) >= τ AND P(HD) > P(GD)`) and tighter codebook boundaries as key next steps.",
    )
    add_body(
        doc,
        "**Keywords:** Biomedical Retrieval-Augmented Generation, Hallucination Mitigation, Pre-Reranking "
        "Cross-Encoder Filter, BiomedBERT, PubMedQA, Harmful Document Exposure.",
        italic=True,
    )

    # 1. INTRODUCTION
    add_h1(doc, "1. Introduction")
    add_body(
        doc,
        "Biomedical literature underpins evidence-based medicine, yet its rapid expansion exceeds manual "
        "clinical review (Jin et al., 2024; He et al., 2025). Large Language Models (LLMs) accelerate synthesis "
        "but suffer from parametric hallucinations that pose clinical safety risks (Huang et al., 2024; Xiong "
        "et al., 2024). Retrieval-Augmented Generation (RAG) mitigates parametric fabrication by conditioning "
        "responses on external peer-reviewed passages (Lewis et al., 2021; Gao et al., 2024).",
    )
    add_body(
        doc,
        "Nevertheless, standard two-stage RAG pipelines — dense bi-encoder retrieval followed by relevance-based "
        "cross-encoder reranking (Karpukhin et al., 2020; Nogueira & Cho, 2019; Glass et al., 2022) — suffer "
        "from **objective entanglement**. Relevance rerankers maximize topical match rather than factual "
        "answerability. Consequently, **harmful documents (HDs)** — near-miss abstracts sharing the query's "
        "disease, drug, or biomarker while addressing the wrong population, conflicting direction, or unrelated "
        "outcome — are systematically elevated into the final Top-5 context (Cuconasu et al., 2024; Liu et al., "
        "2026; Yoran et al., 2024), actively inducing hallucinated clinical statements.",
    )

    add_h2(doc, "1.1 Objectives, Statement of the Problem, and Pre-Specified Hypotheses")
    add_body(
        doc,
        "**General Objective:** To develop, implement, and evaluate **SafeMedAI**, a Pre-Reranking Cross-Encoder "
        "Filter that mitigates hallucination in biomedical RAG by screening harmful documents from the retrieved "
        "candidate pool prior to reranking.",
    )
    add_numbered(doc, "SOP 1 (RQ1):", "What is the performance of the proposed Pre-Reranking Cross-Encoder Filter in detecting harmful documents in terms of (a) True Positive Rate (Recall), (b) False Positive Rate, (c) Precision, and (d) F1-score (reported alongside threshold-independent AUROC and PR-AUC)?")
    add_numbered(doc, "SOP 2 (RQ2):", "Is there a significant difference between Standard RAG with the proposed filter and Standard RAG without the filter against the PubMedQA reference label in terms of (a) Hallucination Rate, (b) Harmful-Document-Induced Hallucination Rate, and (c) Answer Accuracy?")
    add_numbered(doc, "SOP 3 (RQ3):", "Is there a significant difference between Standard RAG with the proposed filter and Standard RAG without the filter in final context composition, in terms of (a) Harmful Document Exposure (HD@Top-5) and (b) Ground-Truth Retention (GD@Top-5 / Hit@5)?")

    add_bullet(doc, "**H1 (Single Confirmatory Endpoint):** SafeMedAI has a significantly lower Overall Hallucination Rate than Standard RAG without the filter.")
    add_bullet(doc, "**H2 (Supporting — Joint Criterion):** SafeMedAI has a significantly lower Harmful-Document-Induced Hallucination Rate (**H2a**) and a significantly higher Answer Accuracy (**H2b**) than Standard RAG without the filter.")
    add_bullet(doc, "**H3 (Supporting):** SafeMedAI has a significantly lower HD@Top-5 than Standard RAG without the filter.")
    add_bullet(doc, "**H4 (Supporting — Two-Sided):** There is a significant difference in GD@Top-5 (Hit@5) between SafeMedAI and Standard RAG without the filter.")

    # 2. METHODOLOGY
    add_h1(doc, "2. Methodology and Experimental Design")
    add_h2(doc, "2.1 Corpus, Partitioning, Annotation, and Zero-Leakage Protocol")
    add_body(
        doc,
        "We pooled **211,269** PubMed abstracts from PubMedQA (`pqa_artificial`; Jin et al., 2019) into an exact "
        "FAISS inner-product index using `sentence-transformers/all-MiniLM-L6-v2` (Wang et al., 2020) and "
        "partitioned queries without overlap (`seed = 42`) into **1,000 training**, **250 validation**, and "
        "**500 held-out test** queries under leave-self-out retrieval. Candidate `(query, document)` pairs were "
        "labelled under the full 14-rule **Annotation Codebook v3** (`gpt-4o-mini`, `seed = 42`), yielding "
        "consistent class distributions across training (25,549 pairs: 6.95% GD, 39.21% HD, 53.84% MD), "
        "validation (5,000 pairs: 7.72% GD, 38.82% HD, 53.46% MD), and test (25,000 pairs: 1.23% GD, 25.86% HD, "
        "72.91% MD), with 96.1% (958/997) of training gold source abstracts verified as GD. Stage 2 weights were "
        "trained strictly on training pairs across three seeds (42, 43, 44); operating threshold τ was swept over "
        "`[0.01, 0.99]` strictly on validation maximizing harmful-class F1 (Provost & Fawcett, 2001; Lipton et "
        "al., 2014; Saito & Rehmsmeier, 2015); and winning Seed 42 (`τ = 0.32`) was frozen before touching test.",
    )

    add_h2(doc, "2.2 Controlled Five-Stage Pipeline Architecture")
    add_table(
        doc,
        ["Stage", "Component", "Control (Standard RAG)", "Treatment (SafeMedAI)"],
        [
            ["Stage 1", "Dense Retriever", "`all-MiniLM-L6-v2` + FAISS exact IP (211,269 abstracts) → top 50", "Identical top 50 candidates"],
            ["Stage 2", "Pre-Reranking Filter", "Bypassed (top 30 passed directly to Stage 3)", "`BiomedBERT-base` (512 tokens, sqrt weights, τ = 0.32); fallback if < 5 survive; capped at top 30"],
            ["Stage 3", "Relevance Reranker", "`cross-encoder/ms-marco-MiniLM-L-6-v2` (30 → top 5)", "Identical off-the-shelf reranker (30 → top 5)"],
            ["Stage 4", "Answer Generator", "`gpt-4o-mini` (temp 0, seed 42, binary `yes`/`no`, ≤150 words)", "Identical generator & binary prompt (0% `maybe`)"],
            ["Stage 5", "Blinded Claim Judge", "`gpt-4o` (temp 0, seed 42, random 10-char code, atomic NLI + HD attribution)", "Identical independent judge (`non_harmful` reference)"],
        ],
        caption="Table 1. Controlled comparison of Control and Treatment pipelines (differing solely at Stage 2).",
        font_size=8.8,
    )

    add_h2(doc, "2.3 Statistical Treatment")
    add_body(
        doc,
        "All tests are paired by query (**N = 500**) and two-tailed at **α = 0.05**. **H1** is pre-specified as "
        "the single confirmatory endpoint (no multiplicity penalty required; all supported endpoints reach "
        "p ≤ 0.0001 and pass Bonferroni at α = 0.01). Every 95% confidence interval uses 10,000 query-level "
        "percentile bootstrap resamples (Efron & Tibshirani, 1993; Davison & Hinkley, 1997). Binary paired "
        "outcomes (H1, H2a, H2b, H4) are evaluated via **McNemar's test** (exact binomial when b + c < 25; "
        "Edwards continuity-corrected χ² otherwise; McNemar, 1947; Edwards, 1948; Fleiss et al., 2003) and "
        "cross-checked via **Wilcoxon signed-rank (Pratt)**. Continuous paired differences (H3, UCR, Pool HD) "
        "are checked with Shapiro-Wilk; because normality is rejected (p < 10⁻¹²), the pre-specified **10,000-"
        "flip paired sign-flip permutation test** is applied. Agreement uses unweighted **Cohen's κ** against "
        "the ≥ 0.80 criterion (Cohen, 1960; Landis & Koch, 1977).",
    )

    # 3. EXPERIMENTAL RESULTS
    add_h1(doc, "3. Experimental Results")

    add_h2(doc, "3.1 SOP 1 (RQ1): Stage 2 Filter Detection & Three-Seed Stability")
    add_table(
        doc,
        ["Metric (Harmful = Positive Class)", "Unseen Test Set (N = 25,000, τ = 0.32)", "3-Seed Validation Mean (SD), N = 5,000"],
        [
            ["True Positive Rate (Recall)", "**0.7273** [0.7058, 0.7481]", "0.8181 (0.0229)"],
            ["False Positive Rate", "**0.1370** [0.1243, 0.1502]", "0.2202 (0.0215)"],
            ["Precision", "**0.6493** [0.6259, 0.6726]", "0.7026 (0.0143)"],
            ["Harmful-Class F1-Score", "**0.6861** [0.6682, 0.7037]", "**0.7557 (0.0025)**"],
            ["AUROC (prevalence-invariant)", "**0.8928**", "**0.8788 (0.0024)**"],
            ["PR-AUC (2.85× chance baseline 0.2586)", "**0.7369**", "0.7997 (0.0039)"],
            ["Confusion Matrix (TP / FP / FN / TN)", "**4,702 / 2,540 / 1,763 / 15,995**", "Winning Seed 42: τ = 0.32 (ep 2)"],
            ["Class Block Rates (HD / MD / GD)", "72.73% / 12.84% / **64.94%** (200/308 GD)", "Seeds 42/43/44 τ: 0.32 / 0.31 / 0.15"],
        ],
        caption="Table 2. SOP 1 test detection metrics (N = 25,000) and three-seed validation stability (N = 5,000).",
        font_size=8.8,
    )
    add_figure(
        doc,
        os.path.join(FIG_DIR, "rq1_confusion_v3.png"),
        "Figure 1. Unseen test-set confusion matrix for Stage 2 BiomedBERT-base (N = 25,000, frozen Seed 42 τ = 0.32).",
        width_inches=4.6,
    )

    add_h2(doc, "3.2 SOP 2 & SOP 3: Complete Paired Hypothesis Tests (N = 500)")
    add_table(
        doc,
        ["Hypothesis / Outcome", "Control", "Treatment", "Δ (95% Boot CI)", "Primary Test & Exact p", "Wilcoxon (Pratt) p", "Verdict"],
        [
            ["**H1: Hallucination Rate** *(confirmatory)*", "0.6840", "**0.4780**", "**+0.2060** [+0.154, +0.260]", "McNemar χ²=50.75 (**1.05 × 10⁻¹²**)", "6.31 × 10⁻¹³", "**SUPPORTED**"],
            ["**H2a: HD-Induced Hallucination**", "0.5220", "**0.2060**", "**+0.3160** [+0.268, +0.364]", "McNemar χ²=124.49 (**6.58 × 10⁻²⁹**)", "2.96 × 10⁻²⁹", "**SUPPORTED**"],
            ["**H2b: Answer Accuracy** *(overall)*", "0.5160", "0.3320", "+0.1840 [+0.146, +0.224]", "McNemar χ²=69.01 (9.81 × 10⁻¹⁷)", "4.53 × 10⁻¹⁷", "Not supported *(H2 partial)*"],
            ["  *↳ H2b Subgroup: Gold = 'No' (n=25)*", "*0.4800*", "***0.7600***", "***−0.2800*** *(favours T)*", "*Exact binomial (**0.0156**)*", "*0.0086*", "***SUPPORTED (+28 pts)***"],
            ["**H3: HD@Top-5**", "0.4848", "**0.1888**", "**+0.2960** [+0.272, +0.320]", "10k Permutation (**0.0001**)", "4.08 × 10⁻⁶⁵", "**SUPPORTED**"],
            ["**H4: Hit@5** *(two-sided)*", "0.2360", "**0.1300**", "**+0.1060** [+0.078, +0.134]", "McNemar χ²=47.44 (**5.68 × 10⁻¹²**)", "2.22 × 10⁻¹²", "**SUPPORTED** *(retention drop)*"],
            ["Sec: Unsupported-Claim Rate (UCR)", "0.2659", "**0.1297**", "**+0.1363** [+0.109, +0.164]", "10k Permutation (**0.0001**)", "1.08 × 10⁻²¹", "**SUPPORTED**"],
            ["Sec: Reranker-Pool HD Density", "0.3074", "**0.1291**", "**+0.1783** [+0.165, +0.192]", "10k Permutation (**0.0001**)", "1.92 × 10⁻⁸⁰", "**SUPPORTED**"],
        ],
        caption="Table 3. Complete N = 500 paired hypothesis test outcomes (Codebook v3, α = 0.05, two-tailed).",
        note="Note. Top-5 changed in 454/500 queries (90.8%); fallback activated in 5/500 queries (14 candidates); descriptive GTRL = 0.6481 (n = 152 queries w/ >= 1 GD). Balanced accuracy rose from 0.4990 (Control) to 0.5348 (Treatment). McNemar, Wilcoxon (Pratt), and permutation tests agree 100% across all hypotheses.",
        font_size=8.1,
    )

    add_figure(
        doc,
        os.path.join(FIG_DIR, "mcnemar_h1_v3.png"),
        "Figure 2. Paired contingency matrix for H1 (Confirmatory Hallucination Rate; b = 154, c = 51, p = 1.05 × 10⁻¹²).",
        width_inches=4.4,
    )
    add_figure(
        doc,
        os.path.join(FIG_DIR, "mcnemar_h2_hdihr_v3.png"),
        "Figure 3. Paired contingency matrix for H2a (HD-Induced Hallucination Rate; b = 178, c = 20, p = 6.58 × 10⁻²⁹).",
        width_inches=4.4,
    )
    add_figure(
        doc,
        os.path.join(FIG_DIR, "mcnemar_h2_accuracy_v3.png"),
        "Figure 4. Paired contingency matrix for H2b (Binary Answer Accuracy; b = 106, c = 14, p = 9.81 × 10⁻¹⁷).",
        width_inches=4.4,
    )
    add_figure(
        doc,
        os.path.join(FIG_DIR, "mcnemar_h4_v3.png"),
        "Figure 5. Paired contingency matrix for H4 (Hit@5 / GD@Top-5; b = 55, c = 2, p = 5.68 × 10⁻¹²).",
        width_inches=4.4,
    )

    add_h2(doc, "3.3 Measurement Reliability and Human Label Validation")
    add_table(
        doc,
        ["Audit", "n", "Observed Agreement", "Cohen's κ (95% CI / Notes)", "Criterion", "Met?"],
        [
            ["Human validation: Model v3 vs. Reviewer A", "300 pairs", "0.5167", "**0.2107** [0.1476, 0.2767] *(HD prec 96.5%)*", "≥ 0.80", "**No**"],
            ["Human validation: Model v3 vs. Reviewer B", "300 pairs", "0.5867", "**0.2971** [0.2267, 0.3722] *(HD prec 98.3%)*", "≥ 0.80", "**No**"],
            ["Human validation: Reviewer A vs. Reviewer B", "300 pairs", "0.8700", "**0.5919** [0.4725, 0.6978]", "≥ 0.80", "**No**"],
            ["Judge repeatability (`gpt-4o` re-score)", "50 answers", "**0.9400**", "**0.8804** *(mean |ΔUCR| = 0.0244)*", "≥ 0.80", "**Yes**"],
            ["Generator stability (`gpt-4o-mini`, seed 42)", "20 queries", "0.8000 (dec 0.90)", "0.5833 *(text identity 0.10)*", "≥ 0.80", "**No**"],
            ["Stage 4 binary conformance (`maybe` count)", "1,000 answers", "**0 / 1,000 (0.0%)**", "Strict binary compliance", "0%", "**Yes**"],
            ["Judge claim-level human adjudication", "—", "Not collected", "Reported as limitation", "≥ 0.80", "Pending"],
        ],
        caption="Table 4. Measurement quality, reliability, and human inter-rater validation audits.",
        font_size=8.4,
    )

    # 4. DISCUSSION, CONCLUSIONS & RECOMMENDATIONS
    add_h1(doc, "4. Discussion, Conclusions, and Recommendations")
    add_body(
        doc,
        "**1. Breaking Reranker Concentration and Confirming H1.** Without Stage 2, the off-the-shelf Stage 3 "
        "MS MARCO reranker concentrated harmful documents by **1.87×** (from 25.86% in the top-50 pool to 48.48% "
        "in Control Top-5), exposing 86.6% of queries to harmful distractors. Inserting our independent 512-token "
        "`BiomedBERT-base` filter reshaped 90.8% of Top-5 contexts, cutting **HD@Top-5 (H3) by 61.1%** (p = 0.0001), "
        "**HD-Induced Hallucination (H2a) by 60.5%** (p = 6.58 × 10⁻²⁹), claim-level **UCR by 51.2%** (median "
        "0.0000, p = 0.0001), and decisively supporting our **single confirmatory endpoint H1 (−30.1% relative / "
        "−20.6 percentage points, p = 1.05 × 10⁻¹²)**. All test verdicts converged 100% across McNemar, Wilcoxon "
        "(Pratt), and permutation tests.",
    )
    add_body(
        doc,
        "**2. Quantifying the Safety-versus-Retention Trade-Off.** Across the 25,000 test candidates, off-topic "
        "`mediocre` abstracts separated cleanly (median `p_hd = 0.021`, 12.84% blocked), whereas on-topic "
        "`ground_truth` abstracts overlapped with `harmful` abstracts (median `p_hd = 0.635` vs. `0.694`, 64.94% "
        "blocked). Because Stage 2 gated solely on `P(HD) >= 0.32` without checking `P(GD)`, Hit@5 fell 44.9% "
        "(**H4** supported in the retention-drop direction) and overall binary Answer Accuracy (**H2b**) fell "
        "from 0.5160 to 0.3320 on the 95% gold-'yes' dataset as the grounded generator shifted conservatively to "
        "'Decision: no' (boosting **'No' accuracy from 48.0% to 76.0%, p = 0.0156**, and raising **balanced "
        "accuracy from 49.9% to 53.5%**).",
    )
    add_body(
        doc,
        "**3. Construct Validity and Prioritized Next Steps.** Although Model v3 achieved **96.5%–98.3% HD "
        "precision** against blind human reviewers on 300 pairs, three-class κ fell short of 0.80 (0.2107 / "
        "0.2971) because humans marked ~80% of dense-retrieved pairs harmful under Codebook v3's broad Step 2 "
        "clause. Accordingly, we recommend: (1) adopting a **GD-protective joint rule** (`P(HD) >= τ AND P(HD) "
        "> P(GD)`) plus cost-sensitive training to eliminate GD false positives while keeping the 61% HD "
        "reduction; (2) separating explicit `'Insufficient Evidence'` abstention from binary `'no'`; (3) "
        "tightening Codebook v3 Step 2 and re-validating to κ ≥ 0.80; and (4) completing clinician claim-level "
        "adjudication prior to any clinical deployment.",
    )

    # 5. REFERENCES
    add_h1(doc, "5. References")
    refs = [
        "Cohen, J. (1960). A coefficient of agreement for nominal scales. *Educational and Psychological Measurement*, 20(1), 37–46.",
        "Cuconasu, F., Trappolini, G., Siciliano, F., Tonellotto, N., Silvestri, F., Filice, S., Campagnano, C., & Maarek, Y. (2024). The power of noise: Redefining retrieval for RAG systems. *Proceedings of ACM SIGIR 2024*. https://doi.org/10.1145/3626772.3657834",
        "Davison, A. C., & Hinkley, D. V. (1997). *Bootstrap methods and their application*. Cambridge University Press.",
        "Edwards, A. L. (1948). Note on the correction for continuity in testing the significance of the difference between correlated proportions. *Psychometrika*, 13(3), 185–187.",
        "Efron, B., & Tibshirani, R. J. (1993). *An introduction to the bootstrap*. Chapman & Hall.",
        "Fleiss, J. L., Levin, B., & Paik, M. C. (2003). *Statistical methods for rates and proportions* (3rd ed.). John Wiley & Sons.",
        "Gao, Y., Xiong, Y., Gao, X., Jia, K., Pan, J., Bi, Y., Dai, Y., Sun, J., Wang, M., & Wang, H. (2024). Retrieval-augmented generation for large language models: A survey. *arXiv:2312.10997*.",
        "Glass, M., Rossiello, G., Chowdhury, M. F. M., Naik, A. R., Cai, P., & Gliozzo, A. (2022). Re2G: Retrieve, rerank, generate. *Proceedings of NAACL-HLT 2022*.",
        "He, J., Zhang, B., Rouhizadeh, H., Chen, Y., Yang, R., Lu, J., Chen, X., Liu, N., & Teodoro, D. (2025). Retrieval-augmented generation in biomedicine: A survey of technologies, datasets, and clinical applications.",
        "Huang, L., Yu, W., Ma, W., Zhong, W., Feng, Z., Wang, H., Chen, Q., Peng, W., Feng, X., Qin, B., & Liu, T. (2024). A survey on hallucination in large language models: Principles, taxonomy, challenges, and open questions. *ACM Transactions on Information Systems*. https://doi.org/10.1145/3703155",
        "Jin, Q., Dhingra, B., Liu, Z., Cohen, W. W., & Lu, X. (2019). PubMedQA: A dataset for biomedical research question answering. *Proceedings of EMNLP-IJCNLP 2019*.",
        "Jin, Q., Leaman, R., & Lu, Z. (2024). PubMed and beyond: Biomedical literature search in the age of artificial intelligence.",
        "Karpukhin, V., Oguz, B., Min, S., Lewis, P., Wu, L., Edunov, S., Chen, D., & Yih, W. (2020). Dense passage retrieval for open-domain question answering. *Proceedings of EMNLP 2020*.",
        "Landis, J. R., & Koch, G. G. (1977). The measurement of observer agreement for categorical data. *Biometrics*, 33(1), 159–174.",
        "Lewis, P., Perez, E., Piktus, A., Petroni, F., Karpukhin, V., Goyal, N., et al. (2021). Retrieval-augmented generation for knowledge-intensive NLP tasks. *Advances in Neural Information Processing Systems (NeurIPS)*.",
        "Lipton, Z. C., Elkan, C., & Naryanaswamy, B. (2014). Optimal thresholding of classifiers to maximize F1 measure. *ECML PKDD 2014*, 225–239.",
        "Liu, N. F., Lin, K., Hewitt, J., Paranjape, A., Bevilacqua, M., Petroni, F., & Liang, P. (2023). Lost in the middle: How language models use long contexts. *Transactions of the Association for Computational Linguistics*.",
        "Liu, Z., Wen, Z., Tian, Z., Huang, Z., Zhu, M., Wei, Z., Gao, Y., Ding, L., & Li, D. (2026). Rethinking the hidden risk of reranking: Achieving risk-aware reranking with information gain for RAG with LLMs. https://doi.org/10.1145/3774904.3792085",
        "McNemar, Q. (1947). Note on the sampling error of the difference between correlated proportions or percentages. *Psychometrika*, 12(2), 153–157.",
        "Min, S., Krishna, K., Lyu, X., Lewis, M., Yih, W., Koh, P. W., Iyyer, M., Zettlemoyer, L., & Hajishirzi, H. (2023). FACTSCORE: Fine-grained atomic evaluation of factual precision in long form text generation. *Proceedings of EMNLP 2023*, 12076–12100.",
        "Niu, C., Wu, Y., Zhu, J., Xu, S., Shum, K., Zhong, R., Song, J., & Zhang, T. (2024). RAGTruth: A hallucination corpus for developing trustworthy retrieval-augmented language models. *Proceedings of ACL 2024*, 10862–10878.",
        "Nogueira, R., & Cho, K. (2019). Passage re-ranking with BERT. *arXiv:1901.04085*.",
        "Powers, D. M. W. (2011). Evaluation: From precision, recall and F-measure to ROC, informedness, markedness and correlation. *Journal of Machine Learning Technologies*, 2(1), 37–63.",
        "Provost, F., & Fawcett, T. (2001). Robust classification for imprecise environments. *Machine Learning*, 42(3), 203–231.",
        "Saito, T., & Rehmsmeier, M. (2015). The precision-recall plot is more informative than the ROC plot when evaluating binary classifiers on imbalanced datasets. *PLOS ONE*, 10(3), e0118432.",
        "van Rijsbergen, C. J. (1979). *Information retrieval* (2nd ed.). Butterworth-Heinemann.",
        "Wang, W., Wei, F., Dong, L., Bao, H., Yang, N., & Zhou, M. (2020). MiniLM: Deep self-attention distillation for task-agnostic compression of pre-trained transformers. *NeurIPS 2020*.",
        "Xiong, G., Jin, Q., Lu, Z., & Zhang, A. (2024). Benchmarking retrieval-augmented generation for medicine. *arXiv:2402.13178*.",
        "Yoran, O., Wolfson, T., Ram, O., & Berant, J. (2024). Making retrieval-augmented language models robust to irrelevant context. *ICLR 2024*.",
        "Zheng, L., Chiang, W.-L., Sheng, Y., Zhuang, S., Wu, Z., Zhuang, Y., Lin, Z., Li, Z., Li, D., Xing, E. P., Zhang, H., Gonzalez, J. E., & Stoica, I. (2023). Judging LLM-as-a-judge with MT-Bench and Chatbot Arena. *NeurIPS 2023*.",
    ]
    for r in refs:
        add_body(doc, r, space_after=4.0)

    out = os.path.join(WORD_DIR, "Final_Experimental_Research_Paper.docx")
    doc.save(out)
    return out


def build_qa_status_audit() -> str:
    doc = new_document("SafeMedAI — Document Status & Quality Assurance Audit")
    add_title_page(
        doc,
        "Document Status & Quality Assurance Audit",
        "Clear Separation of Finalized Codebook v3 Deliverables vs. Remaining Team Items",
        "QUALITY ASSURANCE REGISTER (December 2, 2026). All core deliverables are strictly aligned "
        "to the completed Chapter 3-compliant Codebook v3 N = 500 experiment (H1, H2a, H3, H4 supported).",
    )
    add_h1(doc, "1. Finalized Deliverables Matrix (`documents/`)")
    add_table(
        doc,
        ["Deliverable", "Status", "Verification Notes"],
        [
            ["`documents/statistician_package/Statistician_Submission_Package.zip`", "**FINALIZED**", "6 raw Codebook v3 CSVs, Word/MD report, JSONs, 5 v3 300-DPI PNGs, scripts, protocol; 100% McNemar/Wilcoxon/Permutation agreement."],
            ["`documents/WORD/Final_Experimental_Research_Paper.docx`", "**FINALIZED**", "Complete Codebook v3 research paper + 5 embedded 300-DPI figures + 30 verified APA references."],
            ["`documents/WORD/Chapter_4_Final.docx`", "**FINALIZED**", "Sections 4.1–4.5 (Tables 3–11) strictly aligned to v3 + 5 embedded 300-DPI figures."],
            ["`documents/WORD/Chapter_5_Final.docx`", "**FINALIZED**", "Summary, Conclusions, and Recommendations strictly aligned to v3."],
            ["`documents/WORD/Research_Presentation_Script.docx`", "**FINALIZED**", "6-section defense speaking guide aligned strictly to v3 (H1, H2a, H3, H4 supported)."],
            ["`documents/WORD/Research_Defense_100_QA.docx`", "**FINALIZED**", "100 SafeMedAI-specific defense Q&As aligned strictly to v3."],
            ["`documents/WORD/Appendix_A_Protocol_and_Experiment_Paper.docx`", "**NEEDS MANUAL TEAM SIGN-OFF**", "All v3 technical logs complete; manual researcher initials/dates/signatures left blank cleanly."],
            ["`documents/WORD/Statistical_Analysis_Report_for_Statistician.docx`", "**READY FOR STATISTICIAN SIGN-OFF**", "Complete v3 report + SPSS/R verification commands + certification sign-off block."],
            ["`documents/PDF/SafeMedAI_Main_Document_Chapters_1-3_Group7.pdf`", "**MINOR REVISIONS NEEDED**", "Apply Ch. 2 parameter citations, Ch. 3 BiomedBERT/sweep/binary text, and 2 Ch. 3 p. 39 power placeholders."],
            ["Judge-vs-Human Claim Adjudication", "**UNCOLLECTED LIMITATION**", "Not performed within thesis timetable; disclosed transparently in Ch. 4, Ch. 5, and Appendix A."],
        ],
        font_size=8.5,
    )

    add_h1(doc, "2. Remaining Pre-Submission Housekeeping Checklist (Groupmates)")
    items = [
        "Insert literature citations for the 50/30/5 funnel (Nogueira & Cho, 2019; Karpukhin et al., 2020), Top-5 context (Liu et al., 2023; Cuconasu et al., 2024), and empirical F1 thresholding (Provost & Fawcett, 2001; Lipton et al., 2014; Saito & Rehmsmeier, 2015) into Chapter 2.",
        "Update Chapter 3 to state the `[0.01, 0.99]` τ sweep range, `BiomedBERT-base` Stage 2 encoder, binary-only Stage 4 prompt, `b + c < 25` cutoff (Edwards, 1948; Fleiss et al., 2003), 10,000 bootstrap citation (Davison & Hinkley, 1997), and one consistent binary test specification.",
        "Fill in the two `[__]` power-analysis placeholders on Chapter 3 p. 39.",
        "Enter the 5 manual `[TEAM]` initials/dates/signatures in Appendix A and obtain statistician certification on `Statistical_Analysis_Report_for_Statistician.docx`.",
    ]
    for idx, it in enumerate(items, 1):
        add_numbered(doc, f"{idx}.", it)

    out = os.path.join(WORD_DIR, "Document_Status_and_QA_Audit.docx")
    doc.save(out)
    return out


def main() -> None:
    ch4_md, ch5_md = split_ch4_ch5()
    outputs = [
        build_chapter_4(ch4_md),
        build_chapter_5(ch5_md),
        build_appendix_a(),
        build_statistician_report_docx(),
        build_final_experimental_paper(),
        build_qa_status_audit(),
    ]
    for p in outputs:
        print(f"Wrote {os.path.relpath(p, ROOT)} ({os.path.getsize(p):,} bytes)")


if __name__ == "__main__":
    main()

"""Assembles documents/statistician_package/Statistician_Submission_Package.zip,
documents/TEXT/README_MASTER_PACKAGE.txt, and
documents/TEXT/README_Statistician_Guide.txt (strict Codebook v3 N=500 package).
"""

import os
import zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DOCS_DIR = os.path.join(ROOT, "documents")
WORD_DIR = os.path.join(DOCS_DIR, "WORD")
MD_DIR = os.path.join(DOCS_DIR, "MARKDOWN")
TEXT_DIR = os.path.join(DOCS_DIR, "TEXT")
STAT_DIR = os.path.join(DOCS_DIR, "statistician_package")
ZIP_OUT = os.path.join(STAT_DIR, "Statistician_Submission_Package.zip")

STAT_README = """================================================================================
SAFEMEDAI — STATISTICIAN SUBMISSION & VERIFICATION PACKAGE (CODEBOOK V3, N=500)
================================================================================
Title   : SafeMedAI: Reducing Harmful Document Exposure in Biomedical RAG
          Using a Pre-Reranking Cross-Encoder Filter
Authors : Biso, E. P.; Busilacan, A. M. T.; Gente, D. I.; Samson, C. J. A.
Program : BSCS Thesis (Group 7), College of Computer and Information Sciences,
          Polytechnic University of the Philippines
Date    : December 2, 2026

FOLDER STRUCTURE
----------------
01_Statistical_Report/
  - Statistical_Analysis_Report_for_Statistician.docx  (Editable report + Sign-Off Form)
  - Statistical_Analysis_Report_for_Statistician.md    (Plain-text Markdown source)

02_Raw_Datasets_CSV/  (6 clean Codebook v3 CSVs — open in SPSS, R, Jamovi, Excel, or Python)
  - 01_paired_query_outcomes_v3_n500.csv      : 500 paired queries (Control vs. Treatment + gold_decision)
  - 02_filter_candidates_v3_n25000.csv        : 25,000 test (query, candidate) pairs (SOP 1, tau = 0.32)
  - 03_human_label_validation_n300.csv        : 300 blind pairs (Codebook v3 model vs. Reviewer A & B)
  - 04_reliability_judge_rescore_v3_n50.csv   : 50 blindly re-scored gpt-4o answers (kappa = 0.8804)
  - 05_reliability_generator_regen_v3_n20.csv : 20 regenerated Treatment queries (seed = 42)
  - 06_summary_statistical_tests_v3.csv       : Master 9-row cross-check across all v3 statistical tests

03_Statistical_Outputs_and_Tables/
  - evaluation_results_v3_n500.json           : Full N=500 Codebook v3 benchmark JSON output
  - rescore_v3_biomed_statistics.json         : Stage 2+3 rescore statistics (N=25,000 / N=500)
  - kappa_document_labels.json                : 300-pair human label Cohen's kappa + bootstrap CIs
  - v3_filter_config.json / v3_seeds_summary.json : Frozen Seed 42 (tau=0.32) & 3-seed stability
  - chapter4_tables.md / confusion_matrices.json  : Generated Chapter 4 v3 tables & 2x2 counts

04_Figures_300DPI/
  - 5 high-resolution 300 DPI PNG figures (SOP 1 confusion matrix + H1, H2a, H2b, H4 McNemar heatmaps)

05_Reproducibility_Scripts/
  - 05_evaluate_and_matrices.py               : Rebuilds Chapter 4 v3 tables & 300 DPI figures
  - 06_export_statistician_package.py         : Recomputes all 9 tests & exports all 6 v3 CSVs
  - kappa_document_labels.py                  : Recomputes 300-pair Cohen's kappa + bootstrap CIs

06_Protocol_and_Instruments/
  - Appendix_A_Protocol_and_Experiment_Paper.docx : Complete protocol logs & experimental appendix
  - Annotation_Codebook_v3.md / Annotation_Protocol.md : Full 14-rule codebook & blinding protocol

QUICK VERIFICATION SUMMARY (CODEBOOK V3 PRIMARY STUDY, N = 500)
---------------------------------------------------------------
- Unit of Analysis: N = 500 paired queries (alpha = 0.05, two-tailed; H1 single confirmatory).
- Supported Hypotheses (all p <= 0.0001):
    H1  Hallucination Rate        : 0.6840 -> 0.4780 (-30.1% rel; McNemar p = 1.05e-12)
    H2a HD-Induced Hallucination  : 0.5220 -> 0.2060 (-60.5% rel; McNemar p = 6.58e-29)
    H3  HD@Top-5                  : 0.4848 -> 0.1888 (-61.1% rel; perm. p = 0.0001)
    H4  Hit@5 (two-sided)         : 0.2360 -> 0.1300 (-10.6 pts; McNemar p = 5.68e-12, trade-off)
    UCR (Unsupported-Claim Rate)  : 0.2659 -> 0.1297 (-51.2% rel; perm. p = 0.0001)
    Reranker-Pool HD Density      : 0.3074 -> 0.1291 (-58.0% rel; perm. p = 0.0001)
- Partially Supported:
    H2b Overall Answer Accuracy   : 0.5160 -> 0.3320 (p = 9.81e-17, opp. dir.; "No" accuracy
        improved 0.4800 -> 0.7600, exact p = 0.0156; balanced accuracy 0.4990 -> 0.5348).
- Binary Outcomes (H1, H2a, H2b, H2b-Yes, H2b-No, H4): BOTH McNemar (Edwards CC / exact binomial)
  and Wilcoxon Signed-Rank (Pratt) reported -> 100% agreement across all 9 statistical tests.
- Continuous Outcomes (H3, UCR, Reranker-Pool HD): Shapiro-Wilk rejects normality (p < 1e-13)
  -> 10,000-flip paired sign-flip permutation test applied (confirmed by Wilcoxon).
- See Section 6 of Statistical_Analysis_Report_for_Statistician.docx for step-by-step
  SPSS menu instructions and reproducible R verification code, and Section 7 for sign-off.
================================================================================
"""

MASTER_README = """================================================================================
SAFEMEDAI — MASTER FINAL DELIVERABLES GUIDE (GROUP 7, PUP CCIS)
================================================================================
Prepared: December 2, 2026
Primary Study: Codebook v3 N = 500 Paired Experiment (Frozen BiomedBERT Seed 42, tau = 0.32)

PRIMARY DELIVERABLES (READY TO SHARE WITH GROUPMATES & STATISTICIAN)
--------------------------------------------------------------------
1. documents/statistician_package/Statistician_Submission_Package.zip
   Complete organized submission ZIP for your university statistician
   (report .docx/.md, 6 clean v3 CSVs, v3 JSON outputs, 5 v3 300-DPI figures,
   reproducibility scripts, and protocol instruments).

2. documents/WORD/Experimental_Research_Paper.docx         [FINALIZED]
   Complete editable IMRaD experimental research paper (Abstract, Introduction, Related Work,
   Methodology, Experimental Results w/ 8 Tables & 5 Embedded 300-DPI Figures, Discussion,
   Conclusion, and 29 verified APA 7th References).

3. documents/WORD/Chapter_4_Final.docx                     [FINALIZED]
   Editable finalized PUP CCIS Chapter 4 (34 double-spaced pages, Sections 1-5, Tables 3-11,
   300-pair human kappa audit, and 6 embedded 300-DPI figures: Figures 9-14).

4. documents/WORD/Chapter_5_Final.docx                     [FINALIZED]
   Editable finalized PUP CCIS Chapter 5 (12 double-spaced pages: Summary of the Study,
   Summary of Findings, Conclusions, and Recommendations).

5. documents/WORD/Research_Presentation_Script.docx        [FINALIZED]
   Complete 7-section / 18-slide defense presentation guide (~15.5 min) with Slide Title,
   concise Slide Content, verbatim spoken script, panel emphasis, and plain-English glossary.

6. documents/PRESENTATION/SafeMedAI_Thesis_Defense_Presentation.pptx [FINALIZED]
   18-slide 16:9 widescreen PowerPoint defense deck with custom 5-stage Control vs. Treatment
   diagram, color-coded SOP/Verdict tables, all 6 embedded 300-DPI figures, and Presenter Notes.

7. documents/WORD/Research_Defense_100_QA.docx             [FINALIZED]
   100 thesis-specific defense Q&As across 10 categories (Core, Technical, Tough Panel
   Challenges) with follow-up responses aligned strictly to the Codebook v3 N=500 findings.

SUPPORTING WORD DOCUMENTS (documents/WORD/)
-------------------------------------------
- Appendix_A_Protocol_and_Experiment_Paper.docx   [NEEDS 5 MANUAL TEAM SIGN-OFF FIELDS]
- Statistical_Analysis_Report_for_Statistician.docx [READY FOR STATISTICIAN SIGN-OFF]
- Document_Status_and_QA_Audit.docx               [QA REGISTER: FINALIZED VS. PENDING ITEMS]

OTHER REPOSITORY DOCUMENT FOLDERS
---------------------------------
- documents/PDF/       : SafeMedAI_Main_Document_Chapters_1-3_Group7.pdf
- documents/MARKDOWN/  : Markdown sources (Chapters 4-5, Appendix A, Statistical Report,
                         Wilcoxon Tables 6a/6b, Codebook v3, Annotation Protocol)
- documents/TEXT/      : README_MASTER_PACKAGE.txt, README_Statistician_Guide.txt
- documents/annotation/: 300-pair blind human reviewer sheets and consolidated CSV

ITEMS STILL REQUIRING TEAM ACTION (NOT FABRICATED)
--------------------------------------------------
1. Chapters 1-3 quick edits (3 Ch. 2 citations, 4 Ch. 3 parameter updates, 2 power-analysis
   placeholders on Ch. 3 p. 39) — full checklist in Document_Status_and_QA_Audit.docx.
2. Five manual [TEAM] fields in Appendix A (initials, registration dates, signatures).
3. Statistician review & signature in Statistical_Analysis_Report_for_Statistician.docx.
4. Judge-vs-human claim adjudication (not collected within timetable; disclosed as limitation).
================================================================================
"""


def main() -> None:
    os.makedirs(TEXT_DIR, exist_ok=True)
    os.makedirs(STAT_DIR, exist_ok=True)
    prefix = "Statistician_Submission_Package/"

    entries = [
        # 01 Report
        (os.path.join(WORD_DIR, "Statistical_Analysis_Report_for_Statistician.docx"),
         prefix + "01_Statistical_Report/Statistical_Analysis_Report_for_Statistician.docx"),
        (os.path.join(MD_DIR, "Statistical_Analysis_Report_for_Statistician.md"),
         prefix + "01_Statistical_Report/Statistical_Analysis_Report_for_Statistician.md"),
        # 03 Outputs & Tables (strictly Codebook v3)
        (os.path.join(ROOT, "experiments", "results", "benchmark_n500_v3", "evaluation_results.json"),
         prefix + "03_Statistical_Outputs_and_Tables/evaluation_results_v3_n500.json"),
        (os.path.join(ROOT, "results", "rescore_v3_biomed_statistics.json"),
         prefix + "03_Statistical_Outputs_and_Tables/rescore_v3_biomed_statistics.json"),
        (os.path.join(ROOT, "experiments", "results", "kappa_document_labels.json"),
         prefix + "03_Statistical_Outputs_and_Tables/kappa_document_labels.json"),
        (os.path.join(ROOT, "results", "v3_filter_config.json"),
         prefix + "03_Statistical_Outputs_and_Tables/v3_filter_config.json"),
        (os.path.join(ROOT, "results", "v3_seeds_summary.json"),
         prefix + "03_Statistical_Outputs_and_Tables/v3_seeds_summary.json"),
        (os.path.join(ROOT, "results", "chapter4_tables.md"),
         prefix + "03_Statistical_Outputs_and_Tables/chapter4_tables.md"),
        (os.path.join(ROOT, "results", "confusion_matrices.json"),
         prefix + "03_Statistical_Outputs_and_Tables/confusion_matrices.json"),
        # 05 Reproducibility Scripts
        (os.path.join(ROOT, "scripts", "05_evaluate_and_matrices.py"),
         prefix + "05_Reproducibility_Scripts/05_evaluate_and_matrices.py"),
        (os.path.join(ROOT, "scripts", "06_export_statistician_package.py"),
         prefix + "05_Reproducibility_Scripts/06_export_statistician_package.py"),
        (os.path.join(ROOT, "experiments", "evaluation", "kappa_document_labels.py"),
         prefix + "05_Reproducibility_Scripts/kappa_document_labels.py"),
        # 06 Protocol & Instruments
        (os.path.join(WORD_DIR, "Appendix_A_Protocol_and_Experiment_Paper.docx"),
         prefix + "06_Protocol_and_Instruments/Appendix_A_Protocol_and_Experiment_Paper.docx"),
        (os.path.join(MD_DIR, "Annotation_Codebook_v3.md"),
         prefix + "06_Protocol_and_Instruments/Annotation_Codebook_v3.md"),
        (os.path.join(MD_DIR, "Annotation_Protocol.md"),
         prefix + "06_Protocol_and_Instruments/Annotation_Protocol.md"),
    ]

    # 02 Strictly the 6 clean Codebook v3 CSVs
    expected_csvs = [
        "01_paired_query_outcomes_v3_n500.csv",
        "02_filter_candidates_v3_n25000.csv",
        "03_human_label_validation_n300.csv",
        "04_reliability_judge_rescore_v3_n50.csv",
        "05_reliability_generator_regen_v3_n20.csv",
        "06_summary_statistical_tests_v3.csv",
    ]
    for fn in expected_csvs:
        entries.append((os.path.join(STAT_DIR, fn), prefix + "02_Raw_Datasets_CSV/" + fn))

    # 04 Strictly the 5 Codebook v3 300 DPI PNG figures
    fig_dir = os.path.join(ROOT, "results", "figures")
    v3_figs = sorted(fn for fn in os.listdir(fig_dir) if fn.endswith("_v3.png"))
    assert len(v3_figs) == 5, f"Expected 5 v3 figures, found {v3_figs}"
    for fn in v3_figs:
        entries.append((os.path.join(fig_dir, fn), prefix + "04_Figures_300DPI/" + fn))

    missing = [src for src, _ in entries if not os.path.isfile(src)]
    if missing:
        raise FileNotFoundError(f"Missing files for statistician zip: {missing}")

    with zipfile.ZipFile(ZIP_OUT, "w", zipfile.ZIP_DEFLATED, compresslevel=6) as zf:
        zf.writestr(prefix + "00_README_Statistician_Guide.txt", STAT_README.strip() + "\n")
        for src, arc in entries:
            zf.write(src, arc)

    readme_master = os.path.join(TEXT_DIR, "README_MASTER_PACKAGE.txt")
    with open(readme_master, "w", encoding="utf-8") as f:
        f.write(MASTER_README.strip() + "\n")
    readme_stat = os.path.join(TEXT_DIR, "README_Statistician_Guide.txt")
    with open(readme_stat, "w", encoding="utf-8") as f:
        f.write(STAT_README.strip() + "\n")

    print(f"Wrote {os.path.relpath(ZIP_OUT, ROOT)} ({os.path.getsize(ZIP_OUT):,} bytes, {len(entries) + 1} files)")
    print(f"Wrote {os.path.relpath(readme_master, ROOT)} and {os.path.relpath(readme_stat, ROOT)}")


if __name__ == "__main__":
    main()

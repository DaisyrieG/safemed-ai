"""Builds the complete, submission-ready PUP CCIS Thesis Chapter 5
(SUMMARY, CONCLUSIONS, AND RECOMMENDATIONS) as an editable Microsoft Word
(.docx) document modeled on Group13_FinalDefenseManuscript.pdf and fully
aligned with SafeMedAI Chapters 1-4.

Formatting conventions:
  - Letter size (8.5 x 11.0 in), PUP binding margins (Left 1.5 in,
    Top/Right/Bottom 1.0 in)
  - Arial 11 pt body font, double-spaced (2.0), justified alignment
  - Centered bold Arial 12 pt chapter banner (CHAPTER 5 / SUMMARY,
    CONCLUSIONS, AND RECOMMENDATIONS)
  - Left-aligned bold Arial 11 pt section headings (Summary of the Study,
    Summary of Findings, Conclusions, Recommendations)
  - Indented hanging-numbered academic paragraphs matching Group 13 Chapter 5
  - True Word superscripts for scientific p-values and centered bottom page numbers

Output:
  documents/WORD/Chapter_5_Final.docx
"""

import os
import re
import docx
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import parse_xml
from docx.oxml.ns import nsdecls
from docx.shared import Inches, Pt, RGBColor

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT_PATH = os.path.join(ROOT, "documents", "WORD", "Chapter_5_Final.docx")

FONT_NAME = "Arial"
BLACK = RGBColor(0x00, 0x00, 0x00)
_SUP_RE = re.compile(r"10\^(-\d+)")


def _add_centered_page_number(footer):
    p = footer.paragraphs[0]
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.line_spacing = 1.0
    p.paragraph_format.space_before = Pt(0)
    p.paragraph_format.space_after = Pt(0)
    run = p.add_run()
    run.font.name = FONT_NAME
    run.font.size = Pt(11)
    run.font.color.rgb = BLACK
    for xml in (
        r'<w:fldChar %s w:fldCharType="begin"/>' % nsdecls("w"),
        r'<w:instrText %s xml:space="preserve"> PAGE </w:instrText>' % nsdecls("w"),
        r'<w:fldChar %s w:fldCharType="separate"/>' % nsdecls("w"),
        r'<w:fldChar %s w:fldCharType="end"/>' % nsdecls("w"),
    ):
        run._r.append(parse_xml(xml))


def create_pup_document() -> docx.Document:
    doc = docx.Document()
    for sec in doc.sections:
        sec.page_width = Inches(8.5)
        sec.page_height = Inches(11.0)
        sec.left_margin = Inches(1.5)
        sec.right_margin = Inches(1.0)
        sec.top_margin = Inches(1.0)
        sec.bottom_margin = Inches(1.0)
        sec.different_first_page_header_footer = False
        _add_centered_page_number(sec.footer)

    normal = doc.styles["Normal"]
    normal.font.name = FONT_NAME
    normal.font.size = Pt(11)
    normal.font.color.rgb = BLACK
    normal.paragraph_format.line_spacing = 2.0
    normal.paragraph_format.space_before = Pt(0)
    normal.paragraph_format.space_after = Pt(0)
    normal.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    return doc


def _add_styled_runs(p, text: str, font_size: float = 11.0, bold: bool = False, italic: bool = False):
    pos = 0
    for m in _SUP_RE.finditer(text):
        if m.start() > pos:
            r = p.add_run(text[pos:m.start()])
            r.font.name = FONT_NAME
            r.font.size = Pt(font_size)
            r.bold = bold
            r.italic = italic
            r.font.color.rgb = BLACK
        r_base = p.add_run("10")
        r_base.font.name = FONT_NAME
        r_base.font.size = Pt(font_size)
        r_base.bold = bold
        r_base.italic = italic
        r_base.font.color.rgb = BLACK
        exp = m.group(1).replace("-", "\u2212")
        r_sup = p.add_run(exp)
        r_sup.font.name = FONT_NAME
        r_sup.font.size = Pt(font_size)
        r_sup.bold = bold
        r_sup.italic = italic
        r_sup.font.superscript = True
        r_sup.font.color.rgb = BLACK
        pos = m.end()
    if pos < len(text):
        r = p.add_run(text[pos:])
        r.font.name = FONT_NAME
        r.font.size = Pt(font_size)
        r.bold = bold
        r.italic = italic
        r.font.color.rgb = BLACK


def add_chapter_banner(doc: docx.Document):
    p1 = doc.add_paragraph()
    p1.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p1.paragraph_format.first_line_indent = Inches(0)
    p1.paragraph_format.line_spacing = 2.0
    p1.paragraph_format.space_before = Pt(0)
    p1.paragraph_format.space_after = Pt(0)
    r1 = p1.add_run("CHAPTER 5")
    r1.bold = True
    r1.font.name = FONT_NAME
    r1.font.size = Pt(12)
    r1.font.color.rgb = BLACK

    p2 = doc.add_paragraph()
    p2.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p2.paragraph_format.first_line_indent = Inches(0)
    p2.paragraph_format.line_spacing = 2.0
    p2.paragraph_format.space_before = Pt(0)
    p2.paragraph_format.space_after = Pt(12)
    p2.paragraph_format.keep_with_next = True
    r2 = p2.add_run("SUMMARY, CONCLUSIONS, AND RECOMMENDATIONS")
    r2.bold = True
    r2.font.name = FONT_NAME
    r2.font.size = Pt(12)
    r2.font.color.rgb = BLACK


def add_section_heading(doc: docx.Document, title: str):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.LEFT
    p.paragraph_format.first_line_indent = Inches(0)
    p.paragraph_format.line_spacing = 2.0
    p.paragraph_format.space_before = Pt(14)
    p.paragraph_format.space_after = Pt(4)
    p.paragraph_format.keep_with_next = True
    r = p.add_run(title)
    r.bold = True
    r.font.name = FONT_NAME
    r.font.size = Pt(11)
    r.font.color.rgb = BLACK
    return p


def add_body(doc: docx.Document, text: str):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    p.paragraph_format.first_line_indent = Inches(0.5)
    p.paragraph_format.line_spacing = 2.0
    p.paragraph_format.space_before = Pt(0)
    p.paragraph_format.space_after = Pt(0)
    _add_styled_runs(p, text, font_size=11.0)
    return p


def add_numbered_item(doc: docx.Document, num: int, lead_in: str, body: str):
    """Hanging-indented numbered academic paragraph matching Group 13 Chapter 5."""
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    p.paragraph_format.left_indent = Inches(0.5)
    p.paragraph_format.first_line_indent = Inches(-0.25)
    p.paragraph_format.line_spacing = 2.0
    p.paragraph_format.space_before = Pt(0)
    p.paragraph_format.space_after = Pt(0)

    r_num = p.add_run(f"{num}. ")
    r_num.font.name = FONT_NAME
    r_num.font.size = Pt(11)
    r_num.font.color.rgb = BLACK

    if lead_in:
        r_lead = p.add_run(lead_in + " ")
        r_lead.bold = True
        r_lead.font.name = FONT_NAME
        r_lead.font.size = Pt(11)
        r_lead.font.color.rgb = BLACK

    _add_styled_runs(p, body, font_size=11.0)
    return p


def build_chapter_5() -> docx.Document:
    doc = create_pup_document()
    add_chapter_banner(doc)

    # Opening chapter bridge
    add_body(
        doc,
        "This chapter summarizes the purpose, methodology, and empirical findings of the SafeMedAI "
        "investigation, formulates evidence-based conclusions directly aligned with the research objectives "
        "and Statements of the Problem, and presents practical, research-grounded recommendations for "
        "developers, biomedical natural language processing researchers, and future scholars."
    )

    # ------------------------------------------------------------------
    # 1. SUMMARY OF THE STUDY
    # ------------------------------------------------------------------
    add_section_heading(doc, "Summary of the Study")

    add_body(
        doc,
        "This study addressed a persistent vulnerability in biomedical Retrieval-Augmented Generation (RAG) "
        "systems: although grounding Large Language Models in retrieved medical literature reduces unsupported "
        "fabrication from memory, first-stage search tools and relevance rerankers frequently surface "
        "Harmful Documents—research abstracts that share medical terminology and topical overlap with a "
        "clinical query yet contradict the correct conclusion or describe incompatible patient populations, "
        "interventions, or outcomes. When such misleading passages enter the generator's evidence window, "
        "the language model can reproduce their erroneous claims as authoritative medical statements. To "
        "resolve this architectural limitation without modifying or retraining existing relevance rerankers, "
        "the study developed, implemented, and empirically evaluated SafeMedAI, a modular biomedical RAG "
        "pipeline incorporating a dedicated Pre-Reranking Cross-Encoder Filter (Stage 2) placed strictly "
        "between first-stage retrieval and cross-encoder reranking."
    )

    add_body(
        doc,
        "Guided by the three Statements of the Problem formulated in Chapter 1, the researchers combined a "
        "quantitative descriptive-evaluative design (Statement of the Problem 1, profiling isolated filter "
        "classification accuracy) with a matched-pairs post-test only control group experimental design "
        "(Statements of the Problem 2 and 3, testing causal system-level differences between unfiltered and "
        "filtered pipelines). All experiments used the publicly available PubMedQA artificial subset "
        "(pqa_artificial), pooling its approximately 211,000 biomedical abstracts into a unified retrieval "
        "corpus and randomly partitioning queries with a fixed seed (seed = 42) into non-overlapping training, "
        "validation, and held-out test sets. The final evaluation evaluated 500 held-out test queries (475 "
        "labeled 'yes' and 25 labeled 'no'), yielding 25,000 query–document candidate pairs (50 candidates "
        "retrieved per query) and 1,000 generated answers split evenly between two paired experimental arms."
    )

    add_body(
        doc,
        "Strict experimental parity was enforced across both conditions so that any observed difference could "
        "be attributed solely to Stage 2 screening. In the Control condition (Standard RAG without filtering), "
        "the off-the-shelf all-MiniLM-L6-v2 dense bi-encoder (Stage 1) retrieved the top 50 candidate "
        "abstracts, passed the top 30 directly to the off-the-shelf MS MARCO MiniLM cross-encoder reranker "
        "(Stage 3), and delivered the five highest-scoring passages to the GPT-4o-mini generator (Stage 4, "
        "operating at temperature = 0 with seed = 42 under a fixed evidence-only prompt constrained to binary "
        "'yes' or 'no' clinical decisions). In the Treatment condition (SafeMedAI), the exact same 50 initial "
        "candidates first passed through the Stage 2 Pre-Reranking Cross-Encoder Filter, which realized "
        "Chapter 3's three-class cross-encoder specification using BiomedBERT "
        "(microsoft/BiomedNLP-BiomedBERT-base-uncased-abstract, 512-token input capacity, newly initialized "
        "three-class linear head for Ground-Truth, Mediocre, and Harmful classes). Fine-tuned on 25,549 "
        "labeled training pairs with square-root class-weighted cross-entropy loss across three random seeds "
        "(Seeds 42, 43, and 44) and tuned strictly on 5,000 validation pairs, Seed 42 (Epoch 2, frozen "
        "harmful-probability cutoff τ = 0.32) removed high-risk passages before forwarding up to 30 surviving "
        "candidates to the identical Stage 3 reranker and Stage 4 generator, protected by a Safety Fallback "
        "Guard whenever fewer than five candidates remained."
    )

    add_body(
        doc,
        "To measure downstream outcomes objectively, all 1,000 generated answers were anonymized with random "
        "codes, randomized in presentation order, and scored blindly by an independent judge model (GPT-4o) "
        "in two separated passes covering atomic claim verification and harmful-document attribution. All "
        "paired binary outcomes (Hypotheses 1, 2a, 2b, and 4) were analyzed using two-sided McNemar tests "
        "with Edwards continuity correction (or exact binomial tests for small discordant counts), and all "
        "paired continuous outcomes (Hypothesis 3, Unsupported-Claim Rate, and Reranker-Pool Harmful Density) "
        "were evaluated via Shapiro–Wilk normality testing followed by 10,000-flip paired sign-flip "
        "permutation tests. Every inferential comparison was simultaneously cross-checked using the Paired "
        "Wilcoxon Signed-Rank Test with Pratt's zero-method at α = 0.05, achieving 100% inferential "
        "concordance across the entire benchmark. Internal reliability audits and a 300-pair blind human "
        "document-labeling validation study were conducted to quantify measurement consistency and document "
        "methodological limits transparently."
    )

    # ------------------------------------------------------------------
    # 2. SUMMARY OF FINDINGS
    # ------------------------------------------------------------------
    add_section_heading(doc, "Summary of Findings")

    add_body(
        doc,
        "Based on the controlled N = 500 paired experiment and the accompanying classification, context, and "
        "reliability analyses detailed in Chapter 4, the major findings of the study are summarized below in "
        "direct alignment with each Statement of the Problem."
    )

    add_numbered_item(
        doc,
        1,
        "Diagnostic Performance and Stability of the Stage 2 Pre-Reranking Cross-Encoder Filter (SOP 1).",
        "Across the 25,000 unseen test candidates (6,465 Harmful [25.86%], 18,227 Mediocre [72.91%], and "
        "308 Ground-Truth [1.23%]), the frozen Stage 2 BiomedBERT filter (Seed 42, τ = 0.32) achieved a True "
        "Positive Rate (Recall) of 0.7273 (95% CI [0.7058, 0.7481]), a False Positive Rate of 0.1370 (95% CI "
        "[0.1243, 0.1502]), a Precision of 0.6493 (95% CI [0.6259, 0.6726]), and a harmful-class F1-score of "
        "0.6861 (95% CI [0.6682, 0.7037]). Threshold-independent discrimination was strong, reaching an AUROC "
        "of 0.8928 (exceeding the 0.8808 validation AUROC) and a PR-AUC of 0.7369 (2.85 times the 0.2586 base "
        "prevalence). Operationally, the filter removed 7,242 candidates across 472 of 500 queries (4,702 True "
        "Positives and 2,540 False Positives) while retaining 15,995 non-harmful passages and triggering the "
        "Safety Fallback Guard in only 5 queries (14 reinstated passages). Disaggregating false positives "
        "showed strong selectivity against Mediocre passages (only 12.84% blocked; median harmful probability "
        "0.0214) alongside substantial over-blocking of rare Ground-Truth passages (64.94%, or 200 of 308 "
        "blocked; median harmful probability 0.6309 versus 0.6941 for Harmful Documents). Multi-seed "
        "validation across Seeds 42, 43, and 44 confirmed high training reproducibility (F1 = 0.7557 ± 0.0025; "
        "AUROC = 0.8788 ± 0.0024; PR-AUC = 0.7997 ± 0.0039)."
    )

    add_numbered_item(
        doc,
        2,
        "Reduction in Overall and Harmful-Document-Induced Hallucinations (SOP 2; Hypotheses 1 and 2a).",
        "Adding the Stage 2 filter produced statistically decisive reductions in answer-level hallucinations. "
        "For the single confirmatory primary endpoint (Hypothesis 1), the Overall Hallucination Rate fell "
        "from 68.40% (342 of 500 queries) under Standard RAG to 47.80% (239 of 500 queries) under SafeMedAI—"
        "an absolute reduction of 20.60 percentage points (95% CI [+0.1540, +0.2600]) and a 30.12% relative "
        "reduction. Paired transitions favored Treatment by more than three to one (154 queries rendered "
        "hallucination-free versus 51 worsened; McNemar χ² = 50.7512, p = 1.05 × 10^-12; Wilcoxon Pratt "
        "Z = 7.1937, p = 6.31 × 10^-13), strongly supporting Hypothesis 1. For Harmful-Document-Induced "
        "Hallucination Rate (Hypothesis 2a), contamination-driven errors dropped from 52.20% (261 of 500) in "
        "Control to 20.60% (103 of 500) in Treatment—an absolute reduction of 31.60 percentage points (95% CI "
        "[+0.2680, +0.3640]) and a 60.54% relative reduction (178 eliminated versus 20 introduced; McNemar "
        "χ² = 124.4899, p = 6.58 × 10^-29; Wilcoxon Z = 11.2284, p = 2.96 × 10^-29), strongly supporting "
        "Hypothesis 2a. Corroborating these answer-level gains, the claim-level Unsupported-Claim Rate (UCR) "
        "declined by 51.24% relative from 0.2659 (median 0.2111) to 0.1297 (median 0.0000; 10,000-flip "
        "permutation p = 0.0001; Wilcoxon Z = 9.5687, p = 1.08 × 10^-21)."
    )

    add_numbered_item(
        doc,
        3,
        "Overall and Stratified Answer Accuracy Under Class Imbalance (SOP 2; Hypothesis 2b).",
        "Overall binary Answer Accuracy declined from 51.60% (258 of 500 queries) under Standard RAG to "
        "33.20% (166 of 500 queries) under SafeMedAI (Δp = +0.1840 in the opposite direction of prediction, "
        "95% CI [+0.1460, +0.2240]; 106 Control-only correct versus 14 Treatment-only correct; McNemar "
        "χ² = 69.0083, p = 9.81 × 10^-17; Wilcoxon p = 4.53 × 10^-17). Because Hypothesis 2 required both "
        "lower harmful-document-induced hallucinations and higher accuracy, Hypothesis 2b was not supported "
        "and composite Hypothesis 2 was partially supported. Stratified analysis across the heavily skewed "
        "test reference labels (475 'yes' [95.00%] versus 25 'no' [5.00%]) clarified the underlying cause: "
        "lacking explicit affirmative evidence after filtering, the strictly grounded binary generator issued "
        "more conservative 'no' decisions (347 'no' and 153 'yes' in Treatment versus 241 'no' and 259 'yes' "
        "in Control, with zero 'maybe' outputs). Consequently, accuracy on Gold 'Yes' queries dropped from "
        "51.79% (246/475) to 30.95% (147/475; p = 3.00 × 10^-20), whereas accuracy on Gold 'No' queries rose "
        "significantly by 28.00 percentage points from 48.00% (12/25) to 76.00% (19/25), achieving 7 gains "
        "with zero regressions (exact binomial p = 0.0156; Wilcoxon p = 0.0086). Neutralizing the 95:5 class "
        "skew, Balanced Accuracy increased from 49.89% under Standard RAG to 53.47% under SafeMedAI."
    )

    add_numbered_item(
        doc,
        4,
        "Transformation of Final Context Composition and the Safety-Versus-Retention Trade-Off (SOP 3; Hypotheses 3 and 4).",
        "Inserting Stage 2 altered the final five-document generator context in 454 of 500 queries (90.80%). "
        "Under Standard RAG, the relevance-only MS MARCO reranker nearly doubled harmful contamination from "
        "25.86% in the initial retrieval pool to 48.48% in the Top-5 context (1,212 of 2,500 document slots; "
        "433 of 500 queries [86.60%] exposed to at least one harmful document). SafeMedAI cut upstream harmful "
        "density in the 30-document reranker pool by 58.00% (0.3074 to 0.1291; permutation p = 0.0001; "
        "Wilcoxon p = 1.92 × 10^-80) and slashed final HD@Top-5 by 61.06% relative from 0.4848 (SD = 0.3083, "
        "median = 0.4000) to 0.1888 (SD = 0.2135, median = 0.2000; 472 harmful slots), with 351 queries "
        "improving versus 17 worsening and 156 of 433 contaminated queries completely cleared of harmful "
        "passages (permutation p = 0.0001; Wilcoxon Z = 17.0410, p = 4.08 × 10^-65), decisively supporting "
        "Hypothesis 3. Simultaneously, Ground-Truth Retention (Hit@5) dropped significantly from 23.60% "
        "(118 of 500 queries; 173 GD slots [6.92%]) under Control to 13.00% (65 of 500 queries; 94 GD slots "
        "[3.76%]) under Treatment (55 losses versus 2 gains; McNemar χ² = 47.4386, p = 5.68 × 10^-12; "
        "Wilcoxon p = 2.22 × 10^-12), supporting two-sided Hypothesis 4 as a retention decline. Among the 152 "
        "queries containing at least one Ground-Truth candidate in Stage 1, mean Ground-Truth Retention Loss "
        "(GTRL) reached 0.6481, with all 55 lost Hit@5 queries traced directly to single-threshold P(HD) > "
        "0.32 removal and replaced predominantly by Mediocre background passages (expanding from 44.60% to "
        "77.36% of Top-5 slots)."
    )

    add_numbered_item(
        doc,
        5,
        "Measurement Reliability and Inter-Rater Validation Audits.",
        "Internal automated reliability checks demonstrated high consistency: blinded GPT-4o judge "
        "re-scoring across 50 random answers achieved 94.00% exact binary agreement and Cohen's κ = 0.8804 "
        "(exceeding the 0.80 near-perfect criterion) with a minimal mean absolute UCR shift of 0.0244, while "
        "regeneration of 20 Treatment queries by GPT-4o-mini (temperature = 0, seed = 42) achieved 90.00% "
        "decision agreement and 80.00% hallucination-flag agreement (κ = 0.5833) despite minor surface "
        "wording variation (10.00% verbatim text match). However, in the 300-pair blind human document-"
        "labeling validation audit, three-class Cohen's κ between the automated labeler and independent human "
        "reviewers did not meet the pre-specified 0.80 acceptance threshold (κ = 0.2107 [95% CI 0.1476, "
        "0.2767] against Reviewer A; κ = 0.2971 [95% CI 0.2267, 0.3722] against Reviewer B; inter-human "
        "κ = 0.5919 with 87.00% raw agreement compressed by 68.14% chance agreement). Disagreement was "
        "strongly asymmetric: human reviewers judged more borderline Mediocre abstracts as harmful (252 and "
        "235 HD versus 115 by the automated labeler), whereas positive harmful calls made by the automated "
        "labeler exhibited 96.52% (111/115) precision against Reviewer A and 98.26% (113/115) precision "
        "against Reviewer B. Finally, independent human claim-level adjudication of 200 generated answers "
        "(100 per condition) was not completed within the study timetable and remains an explicitly disclosed "
        "methodological limitation."
    )

    # ------------------------------------------------------------------
    # 3. CONCLUSIONS
    # ------------------------------------------------------------------
    add_section_heading(doc, "Conclusions")

    add_body(
        doc,
        "Drawing strictly from the empirical evidence, statistical analyses, and quality-assurance audits "
        "presented in Chapter 4, the researchers arrived at the following conclusions:"
    )

    add_numbered_item(
        doc,
        1,
        "Dedicated pre-reranking cross-encoder filtering effectively isolates harmful biomedical abstracts.",
        "Instantiating Chapter 3's Stage 2 filter architecture with a 512-token fine-tuned BiomedBERT "
        "cross-encoder successfully intercepted nearly three-quarters (72.73%) of unseen harmful retrieved "
        "passages while retaining 86.30% of non-harmful candidates and achieving an unseen test AUROC of "
        "0.8928 with narrow multi-seed variance. This confirms that separating harmfulness detection into a "
        "modular pre-reranking stage is technically viable without redesigning or retraining off-the-shelf "
        "first-stage retrievers or relevance rerankers."
    )

    add_numbered_item(
        doc,
        2,
        "Unprotected relevance reranking amplifies harmful context exposure, and pre-reranking filtering breaks this vulnerability.",
        "Standard RAG's off-the-shelf relevance reranker concentrated harmful documents by a factor of 1.87 "
        "(from 25.86% in initial retrieval to 48.48% in the final five documents), contaminating 86.60% of "
        "queries. Inserting the Stage 2 filter reduced final Top-5 harmful exposure by 61.06% (supporting "
        "Hypothesis 3), reduced reranker-pool harmful density by 58.00%, cut harmful-document-induced "
        "hallucinations by 60.54% (supporting Hypothesis 2a), lowered claim-level unsupported statements by "
        "51.24% (UCR), and reduced the primary confirmatory Overall Hallucination Rate by 30.12% (supporting "
        "Hypothesis 1). These tightly linked upstream and downstream reductions establish a statistically "
        "robust causal chain confirming that filtering harmful candidates before reranking significantly "
        "mitigates retrieval-induced hallucination in biomedical RAG."
    )

    add_numbered_item(
        doc,
        3,
        "Single-threshold harmfulness filtering induces a clear safety-versus-retention trade-off.",
        "Because both supportive Ground-Truth abstracts and misleading Harmful abstracts present specific, "
        "on-topic clinical claims—unlike peripheral Mediocre background articles—gating solely on P(HD) > "
        "0.32 without accounting for P(GD) inadvertently removed 64.94% of retrieved Ground-Truth candidates. "
        "This produced a significant 10.60-percentage-point decline in Hit@5 (supporting two-sided Hypothesis "
        "4 as a retention loss; GTRL = 0.6481) and prompted the strictly grounded binary generator to issue "
        "conservative 'no' responses when supportive evidence was absent. Under the 95:5 'yes'-skewed test "
        "distribution, this conservatism lowered raw overall accuracy (Hypothesis 2b not supported; Hypothesis "
        "2 partially supported) while significantly improving accuracy on Gold 'No' queries (48.00% to 76.00%, "
        "exact p = 0.0156) and lifting Balanced Accuracy (49.89% to 53.47%). Thus, SafeMedAI improved factual "
        "faithfulness and resistance to false affirmation at the measurable expense of affirmative recall."
    )

    add_numbered_item(
        doc,
        4,
        "The experimental comparisons exhibit strong internal statistical validity.",
        "Holding Stage 1 retrieval, Stage 3 reranking, and Stage 4 generation strictly identical across all "
        "500 matched queries, blinding and randomizing all 1,000 judge evaluations, verifying near-perfect "
        "judge self-consistency (κ = 0.8804), and observing 100% inferential concordance between McNemar's "
        "test, 10,000-flip sign-flip permutation testing, and the Paired Wilcoxon Signed-Rank Test with "
        "Pratt's zero-method confirm that the measured differences between Control and Treatment reflect "
        "genuine pipeline behavior rather than statistical artifacts or scoring noise."
    )

    add_numbered_item(
        doc,
        5,
        "External validity and clinical applicability remain bounded by labeling agreement and scope constraints.",
        "Because three-class agreement between the automated document labeler and independent human reviewers "
        "(κ = 0.2107 and 0.2971) fell below the 0.80 acceptance criterion despite high positive harmful-call "
        "precision (96.52% and 98.26%), because independent human adjudication of 200 generated answers was "
        "not completed within the thesis timeframe, and because evaluation was scoped to one heuristic "
        "biomedical benchmark (PubMedQA pqa_artificial) and one generator (GPT-4o-mini), SafeMedAI must be "
        "regarded strictly as an empirical research prototype rather than a clinically validated medical "
        "decision-support system."
    )

    # ------------------------------------------------------------------
    # 4. RECOMMENDATIONS
    # ------------------------------------------------------------------
    add_section_heading(doc, "Recommendations")

    add_body(
        doc,
        "Grounded directly in the empirical strengths, trade-offs, and methodological boundaries identified "
        "in this study, the researchers recommend the following concrete actions for system developers, "
        "biomedical artificial intelligence researchers, and future studies:"
    )

    add_numbered_item(
        doc,
        1,
        "Adopt Retention-Aware Multi-Class Gating to Protect Supportive Ground-Truth Evidence.",
        "To resolve the 64.94% Ground-Truth blocking rate and 0.6481 Ground-Truth Retention Loss identified "
        "under single-probability filtering, future developers should leverage all three output probabilities "
        "already produced by the Stage 2 classifier rather than thresholding P(HD) alone. Specifically, "
        "implementing a joint decision rule—such as blocking a document only when P(HD) > τ and P(GD) < τ_gd, "
        "or gating on the log-odds margin between P(HD) and P(GD)—combined with asymmetric class-loss weights "
        "that penalize Ground-Truth false positives more heavily than Mediocre false positives can preserve "
        "Hit@5 and affirmative Answer Accuracy while maintaining strong harmful-document suppression."
    )

    add_numbered_item(
        doc,
        2,
        "Incorporate Explicit Evidence-Insufficiency Abstention in the Stage 4 Generator.",
        "Rather than forcing a strictly grounded biomedical generator into a binary 'yes' or 'no' decision "
        "when pre-reranking filtering removes misleading passages and leaves only neutral Mediocre background "
        "abstracts, clinical RAG implementations should support an explicit 'insufficient evidence' abstention "
        "state paired with calibrated uncertainty reporting. Allowing principled abstention directly addresses "
        "the conservative 'no'-default distortion observed under Hypothesis 2b and aligns system behavior with "
        "safe evidence-based clinical communication."
    )

    add_numbered_item(
        doc,
        3,
        "Complete External Human Claim Adjudication and Multi-Rater Annotation Calibration.",
        "Future research extending SafeMedAI should complete the blinded 200-answer human claim-level "
        "adjudication audit (100 Control and 100 Treatment responses) using qualified biomedical annotators "
        "to independently verify GPT-4o ClaimJudge verdicts. Additionally, structured reviewer calibration "
        "sessions should refine boundary rules separating Mediocre from Harmful abstracts so that human-"
        "versus-model labeling agreement satisfies the κ ≥ 0.80 benchmark prior to large-scale training."
    )

    add_numbered_item(
        doc,
        4,
        "Pair Pre-Reranking Filtering With Generation-Stage Verification Mechanisms.",
        "Because 27.20 percentage points of residual hallucinations in the Treatment condition were not "
        "attributable to harmful documents in the Top-5 context (stemming instead from unsupported inferences "
        "drawn over sparse or neutral background text), developers should investigate hybrid defense-in-depth "
        "pipelines that combine SafeMedAI's Stage 2 pre-reranking filter with post-generation factual "
        "verification (such as atomic claim-to-citation checking or Chain-of-Verification) to suppress both "
        "retrieval-induced and generator-induced hallucinations."
    )

    add_numbered_item(
        doc,
        5,
        "Validate Generalization Across Balanced Benchmarks, Domain Retrievers, and Alternative Generators.",
        "Future studies should evaluate the modular Stage 2 architecture on expert-annotated, class-balanced "
        "biomedical question-answering benchmarks (such as PubMedQA pqa_labeled, BioASQ, and clinical trial "
        "QA suites) to remove heuristic label skew from accuracy assessments. Researchers should also test "
        "whether pre-reranking filtering retains its gains when paired with specialized biomedical dense "
        "retrievers (such as MedCPT), alternative open-weight or proprietary generators, and direct baselines "
        "including risk-aware rerankers."
    )

    add_numbered_item(
        doc,
        6,
        "Evaluate Computational Latency and Adversarial Robustness Before Any Clinical Pilot.",
        "Before adapting SafeMedAI for interactive research assistants or supervised clinical decision-support "
        "environments, engineering teams should benchmark end-to-end query latency and hardware cost of "
        "scoring 50 full-length 512-token abstracts per query with BiomedBERT, explore model distillation or "
        "quantization if real-time speed constraints arise, and test filter resilience against adversarially "
        "crafted or subtly fabricated biomedical passages outside the natural topical-similarity scope of "
        "the present study."
    )

    return doc


def main():
    os.makedirs(os.path.dirname(OUT_PATH), exist_ok=True)
    doc = build_chapter_5()
    doc.save(OUT_PATH)
    size = os.path.getsize(OUT_PATH)
    words = sum(len(p.text.split()) for p in doc.paragraphs)
    print(f"Wrote {os.path.relpath(OUT_PATH, ROOT)} ({size:,} bytes)")
    print(f"Summary: {len(doc.paragraphs)} paragraphs, ~{words:,} words")


if __name__ == "__main__":
    main()

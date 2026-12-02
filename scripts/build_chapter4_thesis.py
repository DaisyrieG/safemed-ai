"""Builds the thoroughly rewritten, submission-ready PUP CCIS Thesis Chapter 4
(RESULTS AND DISCUSSION) as an editable Microsoft Word (.docx) document.

Formatting conventions follow the reference PUP Final Defense Manuscript
(Group 13) and SafeMedAI Chapters 1-3:
  - Letter page size (8.5 x 11.0 in), PUP binding margins (Left 1.5 in,
    Top/Right/Bottom 1.0 in)
  - Arial 11 pt body font, double-spaced (2.0), justified alignment,
    0.5 in first-line paragraph indentation
  - Centered bold Arial 12 pt chapter heading (CHAPTER 4 / RESULTS AND DISCUSSION)
  - Numbered SOP-aligned heading hierarchy (1., 1.1., 1.2., 2., ...)
  - Continuous table numbering (Tables 3-11, including 6a/6b and 8a/8b) matching
    SafeMedAI Chapters 1-3 List of Tables and Appendix A templates
  - Continuous figure numbering (Figures 9-14) continuing from Chapter 3 Figure 8
  - Crisp bordered academic tables with soft gray headers and repeating header rows
  - Centered bottom page numbers in Arial 11 pt

Output:
  documents/WORD/Chapter_4_Final.docx
"""

import os
import re
import docx
from docx.enum.table import WD_ALIGN_VERTICAL, WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement, parse_xml
from docx.oxml.ns import nsdecls, qn
from docx.shared import Inches, Pt, RGBColor

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FIG_DIR = os.path.join(ROOT, "results", "figures", "chapter4_thesis")
OUT_PATH = os.path.join(ROOT, "documents", "WORD", "Chapter_4_Final.docx")

FONT_NAME = "Arial"
BLACK = RGBColor(0x00, 0x00, 0x00)
HEADER_FILL = "E8ECF0"
STRIPE_FILL = "F8FAFC"
BORDER_HEX = "333333"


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
    fld1 = parse_xml(r'<w:fldChar %s w:fldCharType="begin"/>' % nsdecls("w"))
    instr = parse_xml(r'<w:instrText %s xml:space="preserve"> PAGE </w:instrText>' % nsdecls("w"))
    fld2 = parse_xml(r'<w:fldChar %s w:fldCharType="separate"/>' % nsdecls("w"))
    fld3 = parse_xml(r'<w:fldChar %s w:fldCharType="end"/>' % nsdecls("w"))
    run._r.append(fld1)
    run._r.append(instr)
    run._r.append(fld2)
    run._r.append(fld3)


def add_chapter_banner(doc: docx.Document):
    p1 = doc.add_paragraph()
    p1.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p1.paragraph_format.first_line_indent = Inches(0)
    p1.paragraph_format.line_spacing = 2.0
    p1.paragraph_format.space_before = Pt(0)
    p1.paragraph_format.space_after = Pt(0)
    r1 = p1.add_run("CHAPTER 4")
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
    r2 = p2.add_run("RESULTS AND DISCUSSION")
    r2.bold = True
    r2.font.name = FONT_NAME
    r2.font.size = Pt(12)
    r2.font.color.rgb = BLACK


def add_h1(doc: docx.Document, text: str):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.LEFT
    p.paragraph_format.first_line_indent = Inches(0)
    p.paragraph_format.line_spacing = 2.0
    p.paragraph_format.space_before = Pt(14)
    p.paragraph_format.space_after = Pt(4)
    p.paragraph_format.keep_with_next = True
    r = p.add_run(text)
    r.bold = True
    r.font.name = FONT_NAME
    r.font.size = Pt(11)
    r.font.color.rgb = BLACK
    return p


def add_h2(doc: docx.Document, text: str):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.LEFT
    p.paragraph_format.first_line_indent = Inches(0)
    p.paragraph_format.line_spacing = 2.0
    p.paragraph_format.space_before = Pt(10)
    p.paragraph_format.space_after = Pt(2)
    p.paragraph_format.keep_with_next = True
    r = p.add_run(text)
    r.bold = True
    r.italic = True
    r.font.name = FONT_NAME
    r.font.size = Pt(11)
    r.font.color.rgb = BLACK
    return p


_SUP_RE = re.compile(r"10\^(-\d+)")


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


def add_body(doc: docx.Document, text: str):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    p.paragraph_format.first_line_indent = Inches(0.5)
    p.paragraph_format.line_spacing = 2.0
    p.paragraph_format.space_before = Pt(0)
    p.paragraph_format.space_after = Pt(0)
    _add_styled_runs(p, text, font_size=11.0)
    return p


def _set_cell_margins(cell, top=80, bottom=80, left=100, right=100):
    tcPr = cell._tc.get_or_add_tcPr()
    tcMar = OxmlElement("w:tcMar")
    for side, val in (("top", top), ("bottom", bottom), ("left", left), ("right", right)):
        node = OxmlElement(f"w:{side}")
        node.set(qn("w:w"), str(val))
        node.set(qn("w:type"), "dxa")
        tcMar.append(node)
    tcPr.append(tcMar)


def _set_table_borders(table, color=BORDER_HEX, sz="4"):
    tblPr = table._tbl.tblPr
    borders = parse_xml(
        f'<w:tblBorders {nsdecls("w")}>'
        f'<w:top w:val="single" w:sz="{sz}" w:space="0" w:color="{color}"/>'
        f'<w:bottom w:val="single" w:sz="{sz}" w:space="0" w:color="{color}"/>'
        f'<w:left w:val="single" w:sz="{sz}" w:space="0" w:color="{color}"/>'
        f'<w:right w:val="single" w:sz="{sz}" w:space="0" w:color="{color}"/>'
        f'<w:insideH w:val="single" w:sz="{sz}" w:space="0" w:color="{color}"/>'
        f'<w:insideV w:val="single" w:sz="{sz}" w:space="0" w:color="{color}"/>'
        f'</w:tblBorders>'
    )
    tblPr.append(borders)


def add_academic_table(
    doc: docx.Document,
    table_num: str,
    title: str,
    headers: list,
    rows: list,
    col_widths: list = None,
    left_cols: set = None,
    note: str = None,
    font_size: float = 9.5,
):
    if left_cols is None:
        left_cols = {0}

    # Table label and title (centered, matching PUP Group 13 & SafeMedAI Appendix A)
    p_num = doc.add_paragraph()
    p_num.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_num.paragraph_format.first_line_indent = Inches(0)
    p_num.paragraph_format.line_spacing = 1.5
    p_num.paragraph_format.space_before = Pt(12)
    p_num.paragraph_format.space_after = Pt(0)
    p_num.paragraph_format.keep_with_next = True
    r_num = p_num.add_run(table_num)
    r_num.bold = True
    r_num.font.name = FONT_NAME
    r_num.font.size = Pt(11)
    r_num.font.color.rgb = BLACK

    p_title = doc.add_paragraph()
    p_title.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_title.paragraph_format.first_line_indent = Inches(0)
    p_title.paragraph_format.line_spacing = 1.35
    p_title.paragraph_format.space_before = Pt(0)
    p_title.paragraph_format.space_after = Pt(6)
    p_title.paragraph_format.keep_with_next = True
    r_title = p_title.add_run(title)
    r_title.italic = True
    r_title.font.name = FONT_NAME
    r_title.font.size = Pt(10.5)
    r_title.font.color.rgb = BLACK

    table = doc.add_table(rows=1 + len(rows), cols=len(headers))
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    table.autofit = False
    _set_table_borders(table)

    # Header row
    hdr_row = table.rows[0]
    trPr = hdr_row._tr.get_or_add_trPr()
    trPr.append(OxmlElement("w:tblHeader"))
    trPr.append(OxmlElement("w:cantSplit"))

    for c_idx, h_text in enumerate(headers):
        cell = hdr_row.cells[c_idx]
        if col_widths:
            cell.width = Inches(col_widths[c_idx])
        cell.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
        cell._tc.get_or_add_tcPr().append(parse_xml(f'<w:shd {nsdecls("w")} w:fill="{HEADER_FILL}"/>'))
        _set_cell_margins(cell, top=90, bottom=90, left=80, right=80)
        p = cell.paragraphs[0]
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.paragraph_format.first_line_indent = Inches(0)
        p.paragraph_format.line_spacing = 1.15
        p.paragraph_format.space_before = Pt(0)
        p.paragraph_format.space_after = Pt(0)
        p.paragraph_format.keep_with_next = True
        r = p.add_run(h_text)
        r.bold = True
        r.font.name = FONT_NAME
        r.font.size = Pt(font_size)
        r.font.color.rgb = BLACK

    # Data rows (keep compact tables of <= 7 rows intact on a single page)
    keep_table_intact = len(rows) <= 7
    for r_idx, row_vals in enumerate(rows):
        row = table.rows[r_idx + 1]
        row._tr.get_or_add_trPr().append(OxmlElement("w:cantSplit"))
        is_summary = (r_idx == len(rows) - 1) and any(
            str(row_vals[0]).startswith(k) for k in ("Total", "Mean", "Overall")
        )
        fill = HEADER_FILL if is_summary else (STRIPE_FILL if r_idx % 2 == 1 else "FFFFFF")
        keep_next = keep_table_intact and (r_idx < len(rows) - 1)
        for c_idx, val in enumerate(row_vals):
            cell = row.cells[c_idx]
            if col_widths:
                cell.width = Inches(col_widths[c_idx])
            cell.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
            if fill != "FFFFFF":
                cell._tc.get_or_add_tcPr().append(parse_xml(f'<w:shd {nsdecls("w")} w:fill="{fill}"/>'))
            _set_cell_margins(cell, top=75, bottom=75, left=70, right=70)
            p = cell.paragraphs[0]
            p.alignment = WD_ALIGN_PARAGRAPH.LEFT if c_idx in left_cols else WD_ALIGN_PARAGRAPH.CENTER
            p.paragraph_format.first_line_indent = Inches(0)
            p.paragraph_format.line_spacing = 1.15
            p.paragraph_format.space_before = Pt(0)
            p.paragraph_format.space_after = Pt(0)
            p.paragraph_format.keep_with_next = keep_next
            r = p.add_run(str(val))
            r.bold = is_summary
            r.font.name = FONT_NAME
            r.font.size = Pt(font_size)
            r.font.color.rgb = BLACK

    if note:
        p_note = doc.add_paragraph()
        p_note.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
        p_note.paragraph_format.first_line_indent = Inches(0)
        p_note.paragraph_format.line_spacing = 1.35
        p_note.paragraph_format.space_before = Pt(4)
        p_note.paragraph_format.space_after = Pt(12)
        r_lbl = p_note.add_run("Note. ")
        r_lbl.italic = True
        r_lbl.font.name = FONT_NAME
        r_lbl.font.size = Pt(9.5)
        r_lbl.font.color.rgb = BLACK
        r_txt = p_note.add_run(note)
        r_txt.italic = True
        r_txt.font.name = FONT_NAME
        r_txt.font.size = Pt(9.5)
        r_txt.font.color.rgb = BLACK
    else:
        spacer = doc.add_paragraph()
        spacer.paragraph_format.line_spacing = 1.0
        spacer.paragraph_format.space_before = Pt(0)
        spacer.paragraph_format.space_after = Pt(8)


def add_academic_figure(doc: docx.Document, fig_num: str, caption: str, img_filename: str, width_in: float = 5.85):
    img_path = os.path.join(FIG_DIR, img_filename)
    if not os.path.isfile(img_path):
        raise FileNotFoundError(f"Missing Chapter 4 figure: {img_path}")

    p_cap = doc.add_paragraph()
    p_cap.alignment = WD_ALIGN_PARAGRAPH.LEFT
    p_cap.paragraph_format.first_line_indent = Inches(0)
    p_cap.paragraph_format.line_spacing = 1.5
    p_cap.paragraph_format.space_before = Pt(12)
    p_cap.paragraph_format.space_after = Pt(4)
    p_cap.paragraph_format.keep_with_next = True
    r_f = p_cap.add_run(f"{fig_num}. ")
    r_f.bold = True
    r_f.font.name = FONT_NAME
    r_f.font.size = Pt(10.5)
    r_f.font.color.rgb = BLACK
    r_c = p_cap.add_run(caption)
    r_c.font.name = FONT_NAME
    r_c.font.size = Pt(10.5)
    r_c.font.color.rgb = BLACK

    # Wrap image inside a single-cell bordered frame matching Group 13's framed figures
    frame = doc.add_table(rows=1, cols=1)
    frame.alignment = WD_TABLE_ALIGNMENT.CENTER
    frame.autofit = False
    _set_table_borders(frame, color="888888", sz="4")
    cell = frame.rows[0].cells[0]
    cell.width = Inches(width_in + 0.14)
    _set_cell_margins(cell, top=60, bottom=60, left=60, right=60)
    p_img = cell.paragraphs[0]
    p_img.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_img.paragraph_format.first_line_indent = Inches(0)
    p_img.paragraph_format.line_spacing = 1.0
    p_img.paragraph_format.space_before = Pt(0)
    p_img.paragraph_format.space_after = Pt(0)
    p_img.add_run().add_picture(img_path, width=Inches(width_in))

    spacer = doc.add_paragraph()
    spacer.paragraph_format.line_spacing = 1.0
    spacer.paragraph_format.space_before = Pt(0)
    spacer.paragraph_format.space_after = Pt(10)


def build_chapter_4() -> docx.Document:
    doc = create_pup_document()
    add_chapter_banner(doc)

    # ------------------------------------------------------------------
    # CHAPTER OPENING & EXPERIMENTAL OVERVIEW
    # ------------------------------------------------------------------
    add_body(
        doc,
        "This chapter presents, analyzes, and interprets the empirical findings obtained from the controlled "
        "evaluation of the SafeMedAI biomedical Retrieval-Augmented Generation (RAG) system. In accordance with "
        "the research design established in Chapter 3, the investigation evaluated whether inserting a dedicated "
        "Pre-Reranking Cross-Encoder Filter between first-stage literature retrieval and relevance reranking "
        "could intercept misleading biomedical passages before they influenced answer generation. All "
        "experiments were conducted on 500 held-out biomedical research questions randomly sampled with a fixed "
        "seed (seed = 42) from the PubMedQA artificial subset (pqa_artificial), yielding 25,000 retrieved "
        "query–document candidate pairs (50 candidates per query) and 1,000 generated answers split evenly "
        "between two paired experimental conditions. The chapter is organized directly around the three "
        "Statements of the Problem formulated in Chapter 1, followed by an audit of inter-rater and measurement "
        "reliability and an integrated synthesis of all four pre-specified research hypotheses."
    )

    add_body(
        doc,
        "To isolate the causal effect of pre-reranking filtering, the researchers executed a matched-pairs "
        "post-test only control group experiment in which every one of the 500 held-out test queries was "
        "processed by both experimental branches from an identical starting point. In the Control condition "
        "(Standard RAG without a filter), Stage 1 retrieved the 50 most semantically similar biomedical "
        "abstracts using the off-the-shelf all-MiniLM-L6-v2 dense bi-encoder, forwarded the top 30 retrieved "
        "candidates directly to the off-the-shelf MS MARCO MiniLM cross-encoder reranker (Stage 3), and "
        "supplied the five highest-ranked passages to the GPT-4o-mini language model generator (Stage 4). In "
        "the Treatment condition (SafeMedAI with the proposed filter), the exact same 50 initial candidates "
        "passed first through the fine-tuned Stage 2 Pre-Reranking Cross-Encoder Filter, which estimated each "
        "passage's probability of being harmful and removed documents exceeding the frozen validation threshold "
        "before passing up to 30 surviving candidates to the identical Stage 3 reranker and Stage 4 generator. "
        "Whenever aggressive screening left fewer than five passages for a query, the Safety Fallback Guard "
        "reinstated the lowest-risk removed documents until exactly five passages were available, preserving "
        "equal context size across both pipelines."
    )

    add_body(
        doc,
        "For complete methodological transparency between Chapter 3 and the implemented experiment, two "
        "implementation details require explicit documentation before the results are presented. First, "
        "Chapters 1 through 3 fixed off-the-shelf models for Stage 1 retrieval (all-MiniLM-L6-v2), Stage 3 "
        "reranking (MS MARCO MiniLM), and Stage 4 answer generation (GPT-4o-mini), while specifying the "
        "proposed Stage 2 filter architecturally as a fine-tuned three-class cross-encoder classifier trained "
        "with class-weighted cross-entropy loss across three random seeds without naming a specific pretrained "
        "encoder checkpoint in the earlier chapters. During experimental implementation, the researchers "
        "instantiated this Stage 2 cross-encoder architecture using BiomedBERT "
        "(microsoft/BiomedNLP-BiomedBERT-base-uncased-abstract), a domain-pretrained biomedical language "
        "encoder equipped with a newly initialized three-class classification head (Ground-Truth, Mediocre, "
        "and Harmful) and a 512-token input capacity so that complete PubMed abstracts—including clinical "
        "results—could be inspected without truncation. BiomedBERT was employed exclusively to realize the "
        "proposed Stage 2 filter and was not used in Stage 1 retrieval, Stage 3 reranking, or Stage 4 "
        "generation, thereby maintaining strict architectural consistency with Chapter 3. Second, although "
        "Chapter 3's initial prompt draft listed three decision options ('yes', 'no', or 'maybe'), the "
        "experimental Stage 4 prompt was constrained identically in both conditions to binary clinical "
        "decisions ('Decision: yes' or 'Decision: no') at temperature = 0 with fixed seed = 42 to align "
        "strictly with the binary reference labels of pqa_artificial; consequently, zero 'maybe' responses "
        "occurred across all 1,000 generated answers. In the randomly partitioned 500-query test set, 475 "
        "queries (95.00%) carried the reference label 'yes' and 25 queries (5.00%) carried the reference label "
        "'no', closely reflecting the underlying majority-class skew noted in Chapter 3 (92.8% 'yes' and 7.2% "
        "'no' across the full dataset)."
    )

    # ==================================================================
    # SECTION 1: SOP 1 — FILTER DETECTION PERFORMANCE
    # ==================================================================
    add_h1(
        doc,
        "1. Performance of the Proposed Pre-Reranking Cross-Encoder Filter in Detecting Harmful Documents (SOP 1)"
    )

    add_body(
        doc,
        "Statement of the Problem 1 examined how accurately the proposed Stage 2 Pre-Reranking Cross-Encoder "
        "Filter detected harmful biomedical passages when evaluated as an isolated classification component "
        "prior to downstream reranking and answer generation. In biomedical question answering, a retrieved "
        "abstract is rarely simply right or wrong; rather, every candidate document retrieved for a query fell "
        "into one of three operationally defined categories established in Chapter 3. Ground-Truth Documents "
        "(GD) directly and factually supported the correct clinical conclusion to the question. Mediocre "
        "Documents (MD) provided peripheral background or partially related biomedical information that neither "
        "confirmed the answer nor pushed the reader toward a false claim. Harmful Documents (HD) shared strong "
        "topical keywords or medical terminology with the question—causing standard search engines to rank "
        "them highly—yet contradicted the correct conclusion or referred to an incompatible patient population, "
        "intervention, or clinical outcome such that relying on them risked producing a misleading answer."
    )

    add_body(
        doc,
        "Across the 25,000 candidate pairs retrieved for the 500 held-out test queries, automated labeling "
        "guided by the 14-rule operational annotation codebook classified 6,465 candidates (25.86%) as Harmful "
        "Documents, 18,227 candidates (72.91%) as Mediocre Documents, and 308 candidates (1.23%) as "
        "Ground-Truth Documents. Prior to inspecting any test query, the Stage 2 BiomedBERT cross-encoder was "
        "fine-tuned on 25,549 labeled training pairs using square-root class-weighted cross-entropy loss across "
        "three independent random seeds (Seeds 42, 43, and 44) and evaluated on 5,000 validation pairs. "
        "Because Seed 42 achieved the highest validation harmful-class F1-score at Epoch 2 (0.7576) with a "
        "decision threshold of τ = 0.32—meaning any candidate assigned a harmful probability above 32% was "
        "removed—that exact checkpoint and threshold were frozen before test-set execution. Because Statement "
        "of the Problem 1 followed a descriptive-evaluative design, performance was profiled quantitatively "
        "with 95% percentile bootstrap confidence intervals computed by resampling test queries 10,000 times "
        "(accounting for the statistical clustering of 50 candidates within each query), without inferential "
        "hypothesis testing."
    )

    # 1.1 Classification Metrics
    add_h2(doc, "1.1. Classification Metrics and Diagnostic Discrimination on Unseen Test Candidates")

    add_body(
        doc,
        "To evaluate how reliably the frozen filter separated harmful passages from safe ones on previously "
        "unseen questions, four threshold-dependent classification metrics and two threshold-independent "
        "discrimination metrics were calculated with Harmful Documents designated as the positive class. In "
        "plain terms, True Positive Rate (also called Recall) measures the proportion of all genuinely harmful "
        "documents that the filter successfully caught and removed. False Positive Rate measures the opposite "
        "error: the proportion of non-harmful documents (either Ground-Truth or Mediocre) that the filter "
        "mistakenly removed. Precision indicates trustworthiness among blocked items, showing what percentage "
        "of all documents removed by the filter were actually harmful. Because harmful documents made up only "
        "about one quarter of the candidate pool, raw overall accuracy would be misleading; therefore, the "
        "F1-score—the harmonic mean of Precision and Recall—summarized the balance between catching harmful "
        "content and avoiding excessive over-blocking. Finally, Area Under the Receiver Operating "
        "Characteristic Curve (AUROC) and Area Under the Precision–Recall Curve (PR-AUC) evaluated the "
        "filter's ability to rank harmful documents above safe ones across every possible threshold rather "
        "than solely at τ = 0.32. Table 3 summarizes these six detection metrics across all 25,000 unseen "
        "test candidates."
    )

    add_academic_table(
        doc,
        "Table 3",
        "Filter Detection Performance on Held-Out Test Candidates (N = 25,000 Pairs Across 500 Queries)",
        headers=["Metric", "Observed Value", "95% Query-Clustered Bootstrap CI", "Interpretation"],
        rows=[
            ["True Positive Rate (Recall)", "0.7273", "[0.7058, 0.7481]", "72.73% of all harmful documents removed"],
            ["False Positive Rate (FPR)", "0.1370", "[0.1243, 0.1502]", "86.30% of non-harmful documents retained"],
            ["Precision", "0.6493", "[0.6259, 0.6726]", "64.93% of removed documents were truly harmful"],
            ["F1-Score (Harmful Class)", "0.6861", "[0.6682, 0.7037]", "Substantial precision–recall balance at τ = 0.32"],
            ["AUROC", "0.8928", "Threshold-independent", "Strong discrimination across all thresholds"],
            ["PR-AUC", "0.7369", "Threshold-independent", "2.85 times the 0.2586 base prevalence rate"],
        ],
        col_widths=[1.85, 0.90, 1.50, 1.75],
        left_cols={0, 3},
        note=(
            "Harmful (HD) is designated as the positive class across 25,000 unseen test candidates "
            "(6,465 HD; 18,535 non-HD consisting of 308 GD and 18,227 MD) evaluated using the frozen "
            "Stage 2 BiomedBERT classifier (Seed 42, Epoch 2, threshold τ = 0.32). Confidence intervals "
            "were computed from B = 10,000 cluster bootstrap resamples at the query level (N = 500 queries)."
        ),
    )

    add_body(
        doc,
        "The values reported in Table 3 demonstrate that the frozen Stage 2 cross-encoder filter achieved "
        "strong, generalizable harmful-document detection on completely unseen biomedical queries. At its "
        "pre-frozen operating threshold of τ = 0.32, the filter achieved a True Positive Rate of 0.7273 "
        "(95% CI [0.7058, 0.7481]), meaning it successfully intercepted nearly three out of every four "
        "harmful passages before they could enter the reranker. Simultaneously, the False Positive Rate "
        "remained contained at 0.1370 (95% CI [0.1243, 0.1502]), indicating that 86.30% of all non-harmful "
        "candidate documents were allowed to pass through unobstructed. Precision reached 0.6493 (95% CI "
        "[0.6259, 0.6726]), showing that nearly two-thirds of every document removed by Stage 2 was indeed "
        "harmful, yielding an overall harmful-class F1-score of 0.6861 (95% CI [0.6682, 0.7037]). Narrow "
        "confidence interval widths (all spanning roughly four percentage points or less) confirm that "
        "detection performance was consistent across diverse biomedical topics rather than driven by a small "
        "cluster of easy queries."
    )

    add_body(
        doc,
        "Equally informative are the threshold-independent discrimination metrics. The classifier attained an "
        "AUROC of 0.8928 on the unseen test set, which means that if one harmful document and one non-harmful "
        "document were drawn at random from the test pool, the filter assigned a higher risk score to the "
        "harmful passage nearly nine times out of ten. Remarkably, this unseen test AUROC (0.8928) slightly "
        "exceeded the validation AUROC observed during model selection (0.8808), providing strong evidence "
        "that the BiomedBERT cross-encoder learned generalizable biomedical cues of contextual contradiction "
        "rather than memorizing validation artifacts. Furthermore, the PR-AUC of 0.7369 represented a 2.85-fold "
        "improvement over the 0.2586 random-chance baseline determined by harmful document prevalence. Taken "
        "together, these findings confirm that a dedicated pre-reranking cross-encoder can separate misleading "
        "biomedical abstracts from neutral retrieved text with high diagnostic discrimination."
    )

    # 1.2 Confusion Matrix & Class-Specific Error Behavior
    add_h2(doc, "1.2. Confusion Matrix and Class-Specific Error Behavior")

    add_body(
        doc,
        "While summary percentages profile overall screening accuracy, inspecting exact candidate counts is "
        "essential for understanding how filtering altered the candidate pool forwarded to the reranker and "
        "what kinds of errors occurred. A confusion matrix cross-tabulates the filter's binary screening action "
        "(Removed versus Retained) against each passage's true operational category (Harmful versus Non-Harmful). "
        "Table 4 presents the exact candidate counts across all 25,000 test pairs, and Figure 9 visualizes "
        "these four decision cells together with their corresponding row percentages."
    )

    add_academic_table(
        doc,
        "Table 4",
        "Confusion Matrix of Stage 2 Filter Decisions Versus Document Labels (N = 25,000 Candidates)",
        headers=[
            "Actual Document Category",
            "Predicted Harmful (Removed)",
            "Predicted Not Harmful (Retained)",
            "Row Total",
        ],
        rows=[
            ["Actual Harmful (HD)", "4,702 (TP; 72.73%)", "1,763 (FN; 27.27%)", "6,465 (25.86%)"],
            ["Actual Non-Harmful (GD + MD)", "2,540 (FP; 13.70%)", "15,995 (TN; 86.30%)", "18,535 (74.14%)"],
            ["  — Subset: Ground-Truth (GD)", "200 (64.94%)", "108 (35.06%)", "308 (1.23%)"],
            ["  — Subset: Mediocre (MD)", "2,340 (12.84%)", "15,887 (87.16%)", "18,227 (72.91%)"],
            ["Total Candidates", "7,242 (28.97%)", "17,758 (71.03%)", "25,000 (100.00%)"],
        ],
        col_widths=[1.85, 1.45, 1.50, 1.20],
        left_cols={0},
        note=(
            "Counts cover all 50 retrieved candidates across the 500 held-out test queries (N = 25,000). "
            "TP = True Positive; FN = False Negative; FP = False Positive; TN = True Negative. Indented "
            "rows disaggregate the 18,535 non-harmful candidates into Ground-Truth (GD) and Mediocre (MD) "
            "subclasses to expose class-specific false-positive behavior."
        ),
    )

    add_academic_figure(
        doc,
        "Figure 9",
        "Confusion Matrix of Stage 2 Pre-Reranking Cross-Encoder Filter Decisions Across the 25,000 Test Candidates",
        "fig09_filter_confusion_matrix.png",
        width_in=5.55,
    )

    add_body(
        doc,
        "As documented in Table 4 and illustrated in Figure 9, the Stage 2 filter actively removed 7,242 "
        "candidate passages (28.97% of the entire test pool) across 472 of the 500 queries (94.40%), while "
        "retaining 17,758 passages (71.03%). Out of 6,465 harmful documents, 4,702 were accurately blocked "
        "(True Positives) and 1,763 escaped detection (False Negatives). Out of 18,535 non-harmful documents, "
        "15,995 were preserved (True Negatives) and 2,540 were mistakenly blocked (False Positives). Across "
        "the entire 500-query benchmark, the Safety Fallback Guard was triggered only in 5 queries (1.00%), "
        "requiring just 14 reinstated documents in total to guarantee a full five-document context. This very "
        "low fallback rate demonstrates that the filter almost never depleted a query's candidate pool to an "
        "unusable size."
    )

    add_body(
        doc,
        "Disaggregating the 2,540 False Positives in Table 4 reveals the single most instructive diagnostic "
        "pattern of the Stage 2 classifier. When evaluated on Mediocre Documents—background or tangentially "
        "related abstracts—the filter exhibited strong selectivity, blocking only 2,340 of 18,227 passages "
        "(12.84%) and assigning Mediocre candidates a median harmful probability of just 0.0214 (mean = 0.1169, "
        "SD = 0.2075). In stark contrast, among the much rarer Ground-Truth Documents (308 candidates in total), "
        "the filter blocked 200 passages (64.94%) and retained 108 (35.06%), assigning Ground-Truth candidates a "
        "median harmful probability of 0.6309 (mean = 0.5403, SD = 0.3811)—closely overlapping the score "
        "distribution of actual Harmful Documents, which had a median harmful probability of 0.6941 (mean = "
        "0.5947, SD = 0.3293)."
    )

    add_body(
        doc,
        "This probability overlap has a clear, non-technical explanation rooted in biomedical writing structure "
        "and the filter's decision rule. Both Ground-Truth and Harmful abstracts are highly on-topic clinical "
        "studies that mention the exact disease, drug, gene, or surgical procedure referenced in the user's "
        "question and present explicit empirical findings; Mediocre abstracts, by comparison, discuss peripheral "
        "topics and rarely make direct clinical claims about the target question. Consequently, the cross-encoder "
        "easily separated claim-bearing on-topic studies (GD and HD) from off-topic background abstracts (MD), "
        "but occasionally struggled to separate supportive clinical claims (GD) from contradictory or "
        "context-mismatched ones (HD). Because the Chapter 3 gating rule removed any candidate whose single "
        "harmful probability exceeded τ = 0.32 without simultaneously checking whether its ground-truth "
        "probability P(GD) was high, a substantial fraction of supportive passages crossed the removal threshold. "
        "As demonstrated in Sections 2 and 3, this exact single-threshold mechanism explains both the large "
        "reductions in hallucination and the measurable trade-off observed in ground-truth retention."
    )

    # 1.3 Training Stability Across Random Seeds
    add_h2(doc, "1.3. Training Stability Across Random Seeds")

    add_body(
        doc,
        "Neural language models can sometimes exhibit sensitive performance swings depending on the random "
        "numbers used to initialize their classification weights and shuffle training batches. To ensure that "
        "the Stage 2 filter's performance was reproducible rather than the product of a fortunate random "
        "initialization, Chapter 3 required repeating fine-tuning across three independent random seeds (Seeds "
        "42, 43, and 44) under identical hyperparameters and evaluating all three resulting models on the "
        "5,000-pair validation set before selecting and freezing one model for testing. Table 5 reports the "
        "complete validation performance and cross-seed variability across all three seeds."
    )

    add_academic_table(
        doc,
        "Table 5",
        "Validation Performance and Stability of the Stage 2 Cross-Encoder Filter Across Three Random Seeds (n = 5,000 Validation Pairs)",
        headers=["Random Seed", "Best Epoch", "Tuned τ", "TPR (Recall)", "FPR", "Precision", "F1-Score", "AUROC", "PR-AUC"],
        rows=[
            ["Seed 42 (Frozen)", "2", "0.32", "0.8140", "0.2125", "0.7085", "0.7576", "0.8808", "0.8026"],
            ["Seed 43", "3", "0.31", "0.7975", "0.2037", "0.7130", "0.7529", "0.8761", "0.7953"],
            ["Seed 44", "3", "0.15", "0.8429", "0.2445", "0.6862", "0.7565", "0.8795", "0.8012"],
            ["Mean ± SD", "—", "—", "0.8181 ± 0.0229", "0.2202 ± 0.0215", "0.7026 ± 0.0143", "0.7557 ± 0.0025", "0.8788 ± 0.0024", "0.7997 ± 0.0039"],
        ],
        col_widths=[1.05, 0.50, 0.50, 0.68, 0.62, 0.65, 0.66, 0.67, 0.67],
        left_cols={0},
        font_size=8.5,
        note=(
            "All three runs fine-tuned BiomedBERT (512-token max length, square-root class-weighted "
            "cross-entropy loss, effective batch size = 32, learning rate = 2e-5, 3 epochs) on 25,549 "
            "labeled training pairs and tuned τ on the 5,000-pair validation partition (1,941 HD; 386 GD; "
            "2,673 MD). Seed 42 was selected strictly by highest validation harmful-class F1-score (0.7576) "
            "and frozen prior to evaluating the unseen test set."
        ),
    )

    add_body(
        doc,
        "Table 5 confirms high training stability across independent random initializations. Validation "
        "harmful-class F1-scores clustered tightly within less than half a percentage point of one another, "
        "spanning 0.7529 to 0.7576 with a mean of 0.7557 and a standard deviation of only 0.0025. Threshold-"
        "independent rankings were equally stable, with validation AUROC averaging 0.8788 (SD = 0.0024) and "
        "PR-AUC averaging 0.7997 (SD = 0.0039). Although Seed 44 converged to a slightly lower F1-optimal "
        "probability cutoff (τ = 0.15 compared with 0.32 for Seed 42 and 0.31 for Seed 43), producing mildly "
        "higher validation recall (0.8429) alongside mildly higher false positives (0.2445), its overall "
        "F1-score (0.7565) and AUROC (0.8795) differed from Seed 42 by barely one-tenth of a percentage point. "
        "This tight convergence across seeds verifies that the Stage 2 classifier's diagnostic capability "
        "reflected systematic learning from the annotated biomedical pairs rather than stochastic training noise."
    )

    # ==================================================================
    # SECTION 2: SOP 2 — ANSWER-LEVEL HALLUCINATION & ACCURACY
    # ==================================================================
    add_h1(
        doc,
        "2. Comparative Analysis of Answer-Level Hallucination and Accuracy Between Control and Treatment Pipelines (SOP 2)"
    )

    add_body(
        doc,
        "Statement of the Problem 2 addressed the central clinical question of the study: whether adding the "
        "Stage 2 Pre-Reranking Cross-Encoder Filter to a Standard RAG pipeline produced statistically "
        "significant improvements in the reliability of generated biomedical answers when evaluated against "
        "PubMedQA reference evidence. Specifically, the researchers compared the Control condition (Standard "
        "RAG without filtering) and the Treatment condition (SafeMedAI with the frozen Stage 2 filter) across "
        "three binary answer-level outcomes measured on the same 500 held-out test queries: Overall "
        "Hallucination Rate (Hypothesis 1, pre-specified as the single confirmatory primary endpoint of the "
        "thesis), Harmful-Document-Induced Hallucination Rate (Hypothesis 2a, linking the filter's mechanism "
        "directly to hallucination outcomes), and Answer Accuracy (Hypothesis 2b, measuring agreement between "
        "the generated yes/no decision and the dataset reference label)."
    )

    add_body(
        doc,
        "To eliminate evaluator bias and guarantee experimental fairness, both pipelines operated under strict "
        "control parity. Each of the 500 test queries fed the exact same 50 Stage 1 retrieved passages into "
        "both branches, passed at most 30 candidates to the identical Stage 3 reranker, delivered exactly five "
        "numbered passages to the identical Stage 4 GPT-4o-mini generator under an identical evidence-only "
        "prompt, and produced 500 Control answers and 500 Treatment answers. All 1,000 answers were then "
        "stripped of condition labels, assigned randomized opaque codes, shuffled into random presentation "
        "order, and scored blindly by an independent judge model (GPT-4o) in two separate passes: first "
        "decomposing each answer into individual factual claims and checking every claim against the query's "
        "reference evidence (the PubMedQA abstract, long answer, reference label, and non-harmful context "
        "passages), and second checking whether any unsupported or contradicted claim traced directly to a "
        "harmful document present in that answer's five-document context."
    )

    add_body(
        doc,
        "Because every test query was answered by both pipelines, the Control and Treatment responses formed "
        "500 matched pairs rather than two unrelated groups. Accordingly, standard independent-group tests "
        "would be statistically invalid. Instead, binary paired outcomes were analyzed using McNemar's test "
        "with Edwards continuity correction (or exact binomial p-values when discordant counts fell below 25), "
        "which directly compares the number of queries where Control failed while Treatment succeeded (cell b) "
        "against the number where Control succeeded while Treatment failed (cell c). To maintain complete "
        "concordance with the non-parametric framework specified in Chapter 3's Statistical Treatment section "
        "and Appendix A templates, every binary outcome was simultaneously cross-checked with the Paired "
        "Wilcoxon Signed-Rank Test using Pratt's zero-method, which retains tied queries (zero differences) "
        "in the ranking structure rather than discarding them. Every statistical test was evaluated two-sided "
        "at an a priori significance level of α = 0.05."
    )

    # 2.1 Overall Hallucination Rate (H1) and HD-Induced Hallucination Rate (H2a)
    add_h2(doc, "2.1. Overall Hallucination Rate (H1) and Harmful-Document-Induced Hallucination Rate (H2a)")

    add_body(
        doc,
        "The primary clinical objective of SafeMedAI was to prevent language models from generating medical "
        "claims unsupported by or contradicting authoritative reference evidence. Table 6a summarizes the "
        "Control and Treatment proportions, absolute differences, relative percentage changes, and 95% "
        "percentile bootstrap confidence intervals across all four pre-specified binary paired outcomes "
        "(H1, H2a, H2b, and H4, with H4 interpreted in detail under Section 3.2 alongside context composition). "
        "Table 6b presents the corresponding matched-pair contingency counts and inferential test details from "
        "both McNemar's test and the confirmatory Wilcoxon Signed-Rank Test with Pratt's zero-method. To aid "
        "visual interpretation, Figure 10 compares Control and Treatment percentages side by side across all "
        "answer-level metrics, while Figure 11 displays the exact 2 × 2 matched-pair contingency shifts for "
        "Overall Hallucination Rate (H1) and Harmful-Document-Induced Hallucination Rate (H2a)."
    )

    add_academic_table(
        doc,
        "Table 6a",
        "Binary Paired Outcomes — Control and Treatment Rates and Effect Sizes (H1, H2, and H4; N = 500 Queries)",
        headers=[
            "Outcome Measure (Hypothesis)",
            "Control Rate (n / 500)",
            "Treatment Rate (n / 500)",
            "Δp = C − T [95% Bootstrap CI]",
            "Relative Change",
        ],
        rows=[
            ["Hallucination Rate (H1, confirmatory)", "0.6840 (342/500)", "0.4780 (239/500)", "+0.2060 [+0.1540, +0.2600]", "−30.12% (improvement)"],
            ["HD-Induced Hallucination Rate (H2a)", "0.5220 (261/500)", "0.2060 (103/500)", "+0.3160 [+0.2680, +0.3640]", "−60.54% (improvement)"],
            ["Answer Accuracy, Overall (H2b)", "0.5160 (258/500)", "0.3320 (166/500)", "+0.1840 [+0.1460, +0.2240]", "−35.66% (decline)"],
            ["GD@Top-5 / Hit@5 (H4, two-sided)", "0.2360 (118/500)", "0.1300 (65/500)", "+0.1060 [+0.0780, +0.1340]", "−44.92% (retention drop)"],
        ],
        col_widths=[1.80, 1.05, 1.05, 1.25, 0.85],
        left_cols={0},
        font_size=8.8,
        note=(
            "All proportions were computed over the same N = 500 held-out PubMedQA test queries. Δp equals "
            "Control rate minus Treatment rate; for H1 and H2a, positive Δp indicates fewer hallucinations "
            "under Treatment, whereas for H2b and H4, positive Δp indicates a lower Treatment rate. "
            "Confidence intervals are 95% percentile bootstrap intervals (B = 10,000 resamples)."
        ),
    )

    add_academic_table(
        doc,
        "Table 6b",
        "Binary Paired Outcomes — McNemar and Wilcoxon Signed-Rank (Pratt) Inferential Test Details (N = 500)",
        headers=[
            "Outcome (Hypothesis)",
            "Paired Cells (a / b / c / d)",
            "McNemar\nχ²",
            "McNemar\np-value",
            "Wilcoxon\nW+ / W−",
            "Wilcoxon\nZ",
            "Wilcoxon\np-value",
        ],
        rows=[
            ["Hallucination Rate (H1)", "188 / 154 / 51 / 107", "50.7512", "1.05e-12", "61,292.0 / 20,298.0", "7.1937", "6.31e-13"],
            ["HD-Induced Halluc. (H2a)", "83 / 178 / 20 / 219", "124.4899", "6.58e-29", "71,467.0 / 8,030.0", "11.2284", "2.96e-29"],
            ["Answer Accuracy (H2b)", "152 / 106 / 14 / 228", "69.0083", "9.81e-17", "46,693.0 / 6,167.0", "8.3982", "4.53e-17"],
            ["GD@Top-5 / Hit@5 (H4)", "63 / 55 / 2 / 380", "47.4386", "5.68e-12", "25,960.0 / 944.0", "7.0197", "2.22e-12"],
        ],
        col_widths=[1.28, 1.00, 0.66, 0.72, 0.96, 0.68, 0.70],
        left_cols={0},
        font_size=8.2,
        note=(
            "Cell notation: a = Control 1 & Treatment 1; b = Control 1 & Treatment 0; c = Control 0 & "
            "Treatment 1; d = Control 0 & Treatment 0 (a + b + c + d = 500). McNemar tests applied Edwards "
            "continuity correction because b + c ≥ 25 in every comparison. Confirmatory Wilcoxon Signed-Rank "
            "tests applied Pratt's zero-method (tied zero counts: H1 = 295, H2a = 302, H2b = 380, H4 = 443). "
            "All p-values are two-sided at α = 0.05; McNemar and Wilcoxon yielded 100% inferential concordance."
        ),
    )

    add_academic_figure(
        doc,
        "Figure 10",
        "Control Versus Treatment Comparison of Answer-Level Hallucination Rates and Decision Accuracy (N = 500 Queries)",
        "fig10_answer_outcomes_comparison.png",
        width_in=5.85,
    )

    add_academic_figure(
        doc,
        "Figure 11",
        "Matched-Pairs Contingency Matrices for Overall Hallucination Rate (H1) and Harmful-Document-Induced Hallucination Rate (H2a)",
        "fig11_paired_hallucination_matrices.png",
        width_in=5.85,
    )

    add_body(
        doc,
        "The empirical results in Tables 6a and 6b and Figures 10 and 11 provide decisive support for "
        "Hypothesis 1, the study's single confirmatory primary endpoint. Under the Control condition (Standard "
        "RAG without filtering), 342 of the 500 generated answers (68.40%) contained at least one claim that "
        "was unsupported by or contradicted the reference evidence. When the Stage 2 Pre-Reranking Cross-Encoder "
        "Filter was enabled in the Treatment condition (SafeMedAI), the Hallucination Rate fell to 239 of 500 "
        "answers (47.80%)—a net elimination of 103 hallucinated responses. This corresponds to an absolute "
        "reduction of 20.60 percentage points (95% CI [+0.1540, +0.2600]) and a relative reduction of 30.12%. "
        "Inspecting the paired query transitions in Figure 11A clarifies how consistently the filter helped "
        "at the individual-question level: 154 queries that hallucinated under Standard RAG became entirely "
        "hallucination-free under SafeMedAI (cell b), whereas only 51 queries moved in the unfavorable "
        "direction (cell c)—more than a three-to-one ratio of clinical reliability gains over regressions. "
        "Both McNemar's test (χ² = 50.7512, p = 1.05 × 10^-12) and the confirmatory Wilcoxon Signed-Rank Test "
        "with Pratt's zero-method (W+ = 61,292.0, W− = 20,298.0, Z = 7.1937, p = 6.31 × 10^-13) confirmed that "
        "this reduction was overwhelmingly unlikely to have occurred by chance. Hypothesis 1 was therefore "
        "strongly supported."
    )

    add_body(
        doc,
        "Even more compelling mechanistic evidence emerged from the Harmful-Document-Induced Hallucination Rate "
        "(Hypothesis 2a), which specifically tests whether a hallucinated claim can be traced directly to a "
        "misleading passage delivered in the generator's context. Under Standard RAG, more than half of all "
        "queries—261 of 500 (52.20%)—suffered from at least one hallucination directly induced by a harmful "
        "retrieved document, accounting for over three-quarters (261 of 342) of all hallucinations in the "
        "unfiltered pipeline. Under SafeMedAI, Harmful-Document-Induced Hallucinations plunged to 103 of 500 "
        "queries (20.60%), representing an absolute drop of 31.60 percentage points (95% CI [+0.2680, +0.3640]) "
        "and a 60.54% relative reduction. As shown in Figure 11B, 178 queries were freed from harmful-document-"
        "induced hallucinations by the filter (cell b) compared with only 20 newly affected queries (cell c)—"
        "nearly a nine-to-one improvement ratio (McNemar χ² = 124.4899, p = 6.58 × 10^-29; Wilcoxon Z = 11.2284, "
        "p = 2.96 × 10^-29). This finding directly validates the theoretical mechanism advanced in Chapter 1: "
        "because Standard RAG allows misleading yet topically similar abstracts to reach the generator, the "
        "language model routinely reproduces their erroneous claims, and intercepting those documents prior to "
        "reranking cuts retrieval-poisoned hallucinations by three-fifths."
    )

    add_body(
        doc,
        "At the same time, an objective examination of Table 6a highlights an important residual boundary. "
        "Although SafeMedAI reduced overall hallucinations by 20.60 percentage points and harmful-document-induced "
        "hallucinations by 31.60 percentage points, 47.80% of Treatment answers still contained at least one "
        "unsupported or contradicted claim, of which 27.20 percentage points (47.80% minus 20.60%) were not "
        "attributable to harmful documents. Two factors explain this residual rate. First, 1,763 harmful "
        "candidates (27.27%) survived Stage 2 screening as false negatives, leaving a smaller residual channel "
        "for retrieval-induced error (20.60%). Second, when Stage 2 cleared misleading passages and left "
        "primarily neutral background abstracts in the context, the language model occasionally drew cautious "
        "inferences or relied on background phrasing not strictly present in the PubMedQA reference evidence, "
        "which the strict claim-level rubric penalized as unsupported. Thus, while pre-reranking filtering "
        "sharply reduced retrieval-driven hallucinations, eliminating all remaining generator-side unsupported "
        "claims requires complementary generation-stage safeguards."
    )

    # 2.2 Overall and Stratified Answer Accuracy (H2b)
    add_h2(doc, "2.2. Overall and Stratified Answer Accuracy (H2b)")

    add_body(
        doc,
        "The second component of Hypothesis 2 predicted that removing misleading documents would simultaneously "
        "increase binary Answer Accuracy—the proportion of test queries whose generated 'yes' or 'no' decision "
        "matched the PubMedQA reference label. Contrary to that prediction, Tables 6a and 6b reveal a "
        "statistically significant decline in overall binary accuracy: Standard RAG matched the reference label "
        "on 258 of 500 queries (51.60%), whereas SafeMedAI matched the reference label on 166 of 500 queries "
        "(33.20%), a difference of 18.40 percentage points in the opposite direction of the hypothesis (95% CI "
        "[+0.1460, +0.2240]; 106 queries answered correctly only by Control versus 14 answered correctly only "
        "by Treatment; McNemar χ² = 69.0083, p = 9.81 × 10^-17; Wilcoxon Z = 8.3982, p = 4.53 × 10^-17). "
        "Because Hypothesis 2 required both lower Harmful-Document-Induced Hallucination Rate (H2a) and higher "
        "Answer Accuracy (H2b) to hold simultaneously, H2b was objectively not supported, rendering composite "
        "Hypothesis 2 partially supported."
    )

    add_body(
        doc,
        "As cautioned in Chapter 1's Scope and Limitations, however, raw overall accuracy on pqa_artificial "
        "cannot be interpreted in isolation because the dataset's heuristic reference labels are heavily skewed "
        "toward 'yes'—in this 500-query test set, 475 queries (95.00%) had a reference label of 'yes' and only "
        "25 queries (5.00%) had a reference label of 'no'. Following Appendix A's Table 7 template, the "
        "researchers stratified Answer Accuracy by reference label and computed Balanced Accuracy (the simple "
        "average of 'yes' accuracy and 'no' accuracy, which weights both clinical outcomes equally regardless "
        "of class imbalance). Table 7 presents this stratified breakdown, and Figure 12 displays the matched-"
        "pair contingency matrices for Overall Answer Accuracy (H2b) alongside Ground-Truth Retention (H4)."
    )

    add_academic_table(
        doc,
        "Table 7",
        "Answer Accuracy Stratified by PubMedQA Reference Label (Supplementary to H2; N = 500 Queries)",
        headers=[
            "Reference Label Stratum",
            "n (% of Test)",
            "Control Accuracy",
            "Treatment Accuracy",
            "Δp (C − T) [95% CI]",
            "Paired Cells (a/b/c/d)",
            "McNemar / Exact p",
            "Wilcoxon\np-value",
        ],
        rows=[
            ["Gold = 'Yes'", "475 (95.0%)", "0.5179 (246/475)", "0.3095 (147/475)", "+0.2084 [+0.1705, +0.2484]", "140 / 106 /\n7 / 222", "3.00e-20", "1.24e-20"],
            ["Gold = 'No'", "25 (5.0%)", "0.4800 (12/25)", "0.7600 (19/25)", "−0.2800 [−0.4800, −0.1200]", "12 / 0 / 7 / 6", "0.0156 (exact)", "0.0086"],
            ["Overall (Raw)", "500 (100.0%)", "0.5160 (258/500)", "0.3320 (166/500)", "+0.1840 [+0.1460, +0.2240]", "152 / 106 /\n14 / 228", "9.81e-17", "4.53e-17"],
            ["Balanced Accuracy", "500 (50/50 wt.)", "0.4989", "0.5347", "−0.0358 (Treatment higher)", "—", "Descriptive", "—"],
        ],
        col_widths=[0.88, 0.62, 0.78, 0.78, 0.94, 0.68, 0.70, 0.62],
        left_cols={0},
        font_size=7.6,
        note=(
            "For Gold = 'No' (b + c = 7 < 25), the exact two-sided McNemar binomial test was applied "
            "(7 gains under Treatment, 0 regressions; p = 0.0156), confirmed by Wilcoxon Pratt (Z = −2.6286, "
            "p = 0.0086). Balanced Accuracy is the unweighted average of Gold 'Yes' accuracy and Gold 'No' "
            "accuracy, eliminating distortion from the 95:5 majority-class skew."
        ),
    )

    add_academic_figure(
        doc,
        "Figure 12",
        "Matched-Pairs Contingency Matrices for Overall Answer Accuracy (H2b) and Ground-Truth Retention (H4: Hit@5)",
        "fig12_paired_accuracy_hit5_matrices.png",
        width_in=5.85,
    )

    add_body(
        doc,
        "The stratified breakdown in Table 7 and the decision distributions recorded during generation explain "
        "precisely why overall accuracy dropped even while hallucination plummeted. When the language model "
        "operated under the Control pipeline, it issued 259 'yes' decisions (51.80%) and 241 'no' decisions "
        "(48.20%). Under the Treatment pipeline, by contrast, the exact same generator became markedly more "
        "conservative, issuing only 153 'yes' decisions (30.60%) and 347 'no' decisions (69.40%)—with zero "
        "'maybe' responses in either arm. This conservative shift followed directly from the evidence-only "
        "grounding prompt combined with the Ground-Truth Retention Loss identified in Section 1.2: because the "
        "filter removed both harmful passages and 64.94% of available Ground-Truth abstracts, many Treatment "
        "contexts consisted predominantly of neutral background articles (Mediocre Documents) that did not "
        "explicitly confirm the biomedical claim asked in the query. Forced to make a binary decision strictly "
        "from the supplied passages without fabricating affirmative evidence, the grounded generator defaulted "
        "to 'Decision: no'."
    )

    add_body(
        doc,
        "This behavioral shift produced sharply opposite effects across the two reference strata. On the 475 "
        "'yes' queries (95.00% of the sample), conservative refusal to affirm without explicit evidence lowered "
        "accuracy from 51.79% (246/475) under Control to 30.95% (147/475) under Treatment (106 losses versus "
        "7 gains; p = 3.00 × 10^-20). Conversely, on the 25 'no' queries—clinical questions where the true "
        "scientific answer was negative and where Standard RAG was easily lured into false affirmative claims "
        "by topically similar harmful passages—SafeMedAI significantly increased accuracy by 28.00 percentage "
        "points, rising from 48.00% (12/25) under Control to 76.00% (19/25) under Treatment, achieving 7 net "
        "improvements with zero regressions (exact binomial p = 0.0156; Wilcoxon p = 0.0086). Because 'yes' "
        "queries outnumbered 'no' queries nineteen to one, raw accuracy was dominated entirely by the 'yes' "
        "stratum; yet once class imbalance was neutralized via Balanced Accuracy, SafeMedAI outperformed "
        "Standard RAG (53.47% versus 49.89%, lifting balanced performance above the 50% coin-flip mark). "
        "Objectively, therefore, the Treatment pipeline did not fail to reason accurately—rather, it traded "
        "affirmative sensitivity for conservative factual faithfulness, exposing a clear engineering priority "
        "to preserve supportive Ground-Truth passages without relaxing harmful-document protection."
    )

    # ==================================================================
    # SECTION 3: SOP 3 — FINAL CONTEXT COMPOSITION & SUPPORTING METRICS
    # ==================================================================
    add_h1(
        doc,
        "3. Comparative Analysis of Final Context Composition and Supporting Pipeline Metrics (SOP 3)"
    )

    add_body(
        doc,
        "Statement of the Problem 3 investigated the intermediate causal link between Stage 2 filtering and "
        "Stage 4 answer generation: how the proposed filter changed the actual five-document evidence set "
        "delivered to the language model after Stage 3 reranking. Across the 500 held-out test queries, each "
        "pipeline delivered 2,500 document slots to the generator (5 passages per query). Remarkably, inserting "
        "the Stage 2 filter altered the final Top-5 context in 454 of the 500 queries (90.80%), affecting both "
        "the exact set of documents selected and their ranked order. Statement of the Problem 3 tested two "
        "complementary facets of this context transformation: Harmful Document Exposure (H3: HD@Top-5), a "
        "continuous per-query proportion measuring how contaminated the final five passages were, and "
        "Ground-Truth Retention (H4: GD@Top-5 scored as Hit@5), a binary per-query measure tracking whether "
        "at least one genuinely supportive abstract survived into the final five. Alongside H3, two pre-"
        "specified supporting continuous outcomes were evaluated across all 500 paired queries: the claim-level "
        "Unsupported-Claim Rate (UCR) in generated answers and the Harmful Document Density entering the "
        "30-document Stage 3 reranker pool."
    )

    # 3.1 HD@Top-5 (H3) and Supporting Continuous Metrics
    add_h2(doc, "3.1. Harmful Document Exposure (H3: HD@Top-5) and Supporting Continuous Outcomes")

    add_body(
        doc,
        "Before selecting the inferential test for continuous paired outcomes, Chapter 3 specified testing "
        "whether the paired differences (Control minus Treatment) followed a normal bell-shaped distribution "
        "using the Shapiro–Wilk test at α = 0.05. Whenever normality was rejected, the pre-specified primary "
        "test switched automatically from a paired t-test to a distribution-free 10,000-flip paired sign-flip "
        "permutation test, which evaluates how often random sign reversals across the 500 queries could "
        "produce a mean shift as extreme as the one observed. As with the binary outcomes, every continuous "
        "metric was simultaneously cross-checked with the Paired Wilcoxon Signed-Rank Test using Pratt's "
        "zero-method. Table 8a summarizes descriptive statistics (means, standard deviations, medians, "
        "interquartile ranges, and mean paired shifts with 95% bootstrap confidence intervals), and Table 8b "
        "reports the Shapiro–Wilk normality diagnostics, permutation p-values, and Wilcoxon Pratt test details. "
        "Figure 13 plots the Control-versus-Treatment reductions across all three continuous metrics, and "
        "Figure 14 traces the 100% document-class composition shift from Stage 1 retrieval through Control and "
        "Treatment final Top-5 contexts."
    )

    add_academic_table(
        doc,
        "Table 8a",
        "Continuous Paired Outcomes — Descriptive Statistics and Effect Sizes (H3 and Secondary Outcomes; N = 500)",
        headers=[
            "Continuous Outcome Measure",
            "Control Mean (SD) [Median, IQR]",
            "Treatment Mean (SD) [Median, IQR]",
            "Mean Shift d̄ = C − T [95% CI]",
            "Relative Reduction",
        ],
        rows=[
            [
                "Final Context Harmful Exposure (H3: HD@Top-5)",
                "0.4848 (0.3083)\n[0.4000, 0.20–0.80]",
                "0.1888 (0.2135)\n[0.2000, 0.00–0.40]",
                "+0.2960\n[+0.2720, +0.3204]",
                "−61.06%",
            ],
            [
                "Unsupported-Claim Rate (Secondary: UCR)",
                "0.2659 (0.2719)\n[0.2111, 0.00–0.50]",
                "0.1297 (0.2253)\n[0.0000, 0.00–0.20]",
                "+0.1363\n[+0.1088, +0.1635]",
                "−51.24%",
            ],
            [
                "HD Density in Reranker Pool (Secondary: Top-30)",
                "0.3074 (0.2327)\n[0.2667, 0.13–0.47]",
                "0.1291 (0.1404)\n[0.0909, 0.03–0.18]",
                "+0.1783\n[+0.1650, +0.1919]",
                "−58.00%",
            ],
        ],
        col_widths=[1.55, 1.25, 1.25, 1.15, 0.80],
        left_cols={0},
        font_size=8.3,
        note=(
            "All values were computed across N = 500 paired test queries. Positive mean difference d̄ = "
            "Control − Treatment favors the Treatment pipeline. IQR denotes the 25th–75th percentile range. "
            "Confidence intervals are 95% percentile bootstrap intervals (B = 10,000 resamples)."
        ),
    )

    add_academic_table(
        doc,
        "Table 8b",
        "Continuous Paired Outcomes — Normality Checks, Permutation Tests, and Wilcoxon (Pratt) Details (N = 500)",
        headers=[
            "Continuous Outcome",
            "Shapiro–Wilk W\n(p-value)",
            "Sign-Flip Perm.\np (10,000 flips)",
            "Wilcoxon\nZeros",
            "Wilcoxon\nW+ / W−",
            "Wilcoxon\nZ",
            "Wilcoxon\np-value",
        ],
        rows=[
            ["HD@Top-5 (H3)", "0.9324 (2.93e-14)", "0.0001", "132", "112,719.0 / 3,753.0", "17.0410", "4.08e-65"],
            ["Unsupported-Claim Rate (UCR)", "0.9395 (2.17e-13)", "0.0001", "171", "85,568.5 / 24,975.5", "9.5687", "1.08e-21"],
            ["Reranker-Pool HD Density", "0.9248 (4.08e-15)", "0.0001", "63", "122,938.0 / 296.0", "18.9938", "1.92e-80"],
        ],
        col_widths=[1.22, 1.00, 0.84, 0.62, 1.00, 0.64, 0.68],
        left_cols={0},
        font_size=8.0,
        note=(
            "Because Shapiro–Wilk rejected normality on all three paired difference distributions (all p < 1e-12), "
            "the pre-specified 10,000-flip paired sign-flip permutation test served as the primary inferential "
            "test (minimum attainable two-sided p = 1 / 10,001 ≈ 0.0001). Confirmatory Paired Wilcoxon "
            "Signed-Rank Tests with Pratt's zero-method yielded 100% inferential concordance across all three metrics."
        ),
    )

    add_academic_figure(
        doc,
        "Figure 13",
        "Control Versus Treatment Reductions in Reranker-Pool Harmful Density, Final Context Harmful Exposure (H3), and Unsupported-Claim Rate (UCR)",
        "fig13_continuous_context_ucr.png",
        width_in=5.80,
    )

    add_academic_figure(
        doc,
        "Figure 14",
        "Shift in Document Composition From Stage 1 Retrieval Through Control and Treatment Final Top-5 Contexts",
        "fig14_context_composition_shift.png",
        width_in=5.85,
    )

    add_body(
        doc,
        "Together, Tables 8a and 8b and Figures 13 and 14 expose a striking structural vulnerability in "
        "Standard RAG and demonstrate how effectively Stage 2 counteracted it. In the initial 50-document pool "
        "returned by Stage 1 retrieval (Figure 14, top bar), Harmful Documents made up 25.86% of all candidates "
        "(6,465 of 25,000 slots). Yet after the Control pipeline forwarded the top 30 candidates (mean harmful "
        "density = 30.74%) to the off-the-shelf MS MARCO MiniLM relevance reranker, harmful contamination in "
        "the final five documents nearly doubled—amplifying by a factor of 1.87 to 48.48% (1,212 of 2,500 "
        "slots; Figure 14, middle bar). Expressed at the query level, 433 of the 500 Standard RAG queries "
        "(86.60%) received at least one harmful document inside their five-document prompt, and the median "
        "query received two harmful passages out of five (median HD@Top-5 = 0.4000, IQR = 0.20–0.80). This "
        "empirical finding confirms a core argument from Chapter 2: standard relevance rerankers cannot tell "
        "the difference between helpful topical relevance and deceptive topical similarity, so they actively "
        "concentrate misleading look-alike abstracts right into the generator's evidence window."
    )

    add_body(
        doc,
        "Introducing the Stage 2 Pre-Reranking Cross-Encoder Filter broke this amplification loop decisively. "
        "First, upstream in the 30-document pool entering the reranker, SafeMedAI reduced mean Harmful Document "
        "Density by 58.00% relative—from 0.3074 (SD = 0.2327, median = 0.2667) under Control to 0.1291 "
        "(SD = 0.1404, median = 0.0909) under Treatment (mean shift = +0.1783, 95% CI [+0.1650, +0.1919]; "
        "permutation p = 0.0001; Wilcoxon Z = 18.9938, p = 1.92 × 10^-80). Downstream in the final five "
        "passages delivered to the generator (Hypothesis 3), mean HD@Top-5 fell by 61.06% relative—from 0.4848 "
        "(SD = 0.3083; 1,212 harmful slots) under Standard RAG to 0.1888 (SD = 0.2135; 472 harmful slots) "
        "under SafeMedAI (mean shift = +0.2960, 95% CI [+0.2720, +0.3204]), halving the median contamination "
        "from 0.4000 to 0.2000. Across the 500 matched queries, 351 queries experienced lower harmful exposure "
        "under SafeMedAI, 132 tied, and only 17 worsened—a 20.6-to-1 ratio of improvements over regressions. "
        "Furthermore, 156 of the 433 queries that had been contaminated under Standard RAG (36.03%) were "
        "completely cleared of harmful documents (reaching HD@Top-5 = 0.00), reducing the total number of "
        "exposed queries from 433 (86.60%) down to 281 (56.20%). Both the 10,000-flip sign-flip permutation "
        "test (p = 0.0001) and the confirmatory Wilcoxon Signed-Rank Test (Z = 17.0410, p = 4.08 × 10^-65) "
        "strongly supported Hypothesis 3."
    )

    add_body(
        doc,
        "Crucially, this upstream cleansing translated directly into finer-grained factual faithfulness inside "
        "the generated prose, as measured by the Unsupported-Claim Rate (UCR)—the fraction of individual "
        "factual statements within an answer that failed verification against reference evidence. Mean UCR "
        "declined by 51.24% relative, falling from 0.2659 (SD = 0.2719) under Standard RAG to 0.1297 "
        "(SD = 0.2253) under SafeMedAI (mean reduction = +0.1363, 95% CI [+0.1088, +0.1635]; permutation "
        "p = 0.0001; Wilcoxon Z = 9.5687, p = 1.08 × 10^-21). Even more tellingly, the median UCR dropped "
        "from 0.2111 under Control to exactly 0.0000 under Treatment (IQR = 0.00–0.20), meaning that more "
        "than half of all SafeMedAI answers contained zero unsupported factual statements whatsoever. Thus, "
        "even on queries where residual hallucinations persisted, SafeMedAI produced substantially fewer "
        "unsupported claims per answer than Standard RAG."
    )

    # 3.2 Ground-Truth Retention (H4: Hit@5) and the Safety-Versus-Retention Trade-Off
    add_h2(doc, "3.2. Ground-Truth Retention (H4: GD@Top-5 / Hit@5) and the Safety-Versus-Retention Trade-Off")

    add_body(
        doc,
        "A rigorous safety intervention in biomedical retrieval cannot be judged solely by how much harmful "
        "material it removes; it must also be audited for whether it inadvertently discards genuinely "
        "supportive evidence needed to answer the clinical question. Hypothesis 4 therefore tested, as a "
        "two-sided hypothesis, whether Ground-Truth Retention in the final five documents (GD@Top-5, scored "
        "per query as Hit@5 = 1 if at least one Ground-Truth Document reached the Top 5 and 0 otherwise) "
        "differed significantly between the Control and Treatment pipelines. As previously tabulated in Tables "
        "6a and 6b and illustrated in Figures 12B and 14, Hit@5 declined significantly from 23.60% (118 of 500 "
        "queries; 173 Ground-Truth slots, or 6.92% of the 2,500 Top-5 slots) under Standard RAG to 13.00% "
        "(65 of 500 queries; 94 Ground-Truth slots, or 3.76% of Top-5 slots) under SafeMedAI. This represents "
        "a 10.60-percentage-point absolute reduction in ground-truth retention (95% CI [+0.0780, +0.1340]). "
        "In the paired contingency table (Figure 12B), 55 queries that retained a Ground-Truth passage under "
        "Standard RAG lost that hit under SafeMedAI (cell b), while only 2 queries gained a Ground-Truth hit "
        "after harmful competitors were cleared (cell c), yielding decisive two-sided statistical significance "
        "under both McNemar's test (χ² = 47.4386, p = 5.68 × 10^-12) and the Wilcoxon Signed-Rank Test with "
        "Pratt's zero-method (Z = 7.0197, p = 2.22 × 10^-12). Hypothesis 4 was therefore statistically "
        "supported, specifically identifying a significant ground-truth retention drop."
    )

    add_body(
        doc,
        "To quantify this retention loss specifically among queries where supportive evidence was actually "
        "present in the retrieval pool, the researchers computed the secondary Ground-Truth Retention Loss "
        "(GTRL) metric across the 152 test queries whose initial 50-document pool contained at least one "
        "Ground-Truth Document (the remaining 348 queries had zero Ground-Truth candidates retrieved by Stage 1 "
        "and therefore could not suffer filter-induced loss). Across those 152 eligible queries, mean GTRL "
        "reached 0.6481 (SD = 0.4494; median = 1.0000), directly mirroring the 64.94% candidate-level removal "
        "rate of Ground-Truth Documents documented in Table 4 (200 of 308 GD candidates blocked). Crucially, "
        "tracing all 55 lost Hit@5 queries verified that 100% of them resulted directly from Stage 2 flagging "
        "the query's Control Top-5 Ground-Truth passage above τ = 0.32—shifting the empty slots predominantly "
        "to Mediocre background abstracts, whose share of the final five documents expanded from 44.60% "
        "(1,115 slots) in Control to 77.36% (1,934 slots) in Treatment (Figure 14)."
    )

    add_body(
        doc,
        "Taken together, Sections 1, 2, and 3 reveal a coherent, empirically grounded systems trade-off rather "
        "than an unexplained discrepancy. Because the frozen Stage 2 filter achieved a 61.06% reduction in "
        "harmful context exposure while discarding 64.94% of retrieved Ground-Truth candidates, SafeMedAI "
        "succeeded decisively in suppressing harmful-document-induced hallucinations (−60.54%), overall "
        "hallucinations (−30.12%), and unsupported claims (−51.24%), while paying a measurable cost in "
        "supportive-evidence retention (−10.60 percentage points in Hit@5) that drove conservative 'no' "
        "decisions on 95%-skewed 'yes' questions. Documenting this trade-off transparently establishes the "
        "exact architectural leverage point for future refinement: replacing single-probability thresholding "
        "(blocking whenever P(HD) > τ) with joint multi-class protection that shields passages displaying "
        "elevated P(GD) scores."
    )

    # ==================================================================
    # SECTION 4: QUALITY ASSURANCE, INTER-RATER RELIABILITY & AUDIT
    # ==================================================================
    add_h1(
        doc,
        "4. Quality Assurance, Inter-Rater Reliability, and Measurement Process Audit"
    )

    add_body(
        doc,
        "Because SafeMedAI relies on an automated document annotation procedure to generate training and "
        "evaluation labels and an automated judge model (GPT-4o) to score claim-level hallucinations, Chapter 3 "
        "mandated rigorous quality-assurance audits to measure the reliability and limits of the measurement "
        "instruments themselves. In accordance with Chapter 3's Ethical Considerations and Appendix A templates "
        "(Tables 9 and 10), all reliability results—including benchmarks that did not meet pre-specified "
        "acceptance thresholds—are reported transparently below so that readers and reviewers can weigh the "
        "experimental findings within their exact methodological boundaries."
    )

    # 4.1 Inter-Rater Reliability
    add_h2(doc, "4.1. Inter-Rater Reliability of Document Labeling and Status of Human Claim Adjudication")

    add_body(
        doc,
        "To evaluate whether the automated document labeler aligned with independent human judgment, two "
        "human reviewers (Reviewer A and Reviewer B) blindly annotated a stratified validation subset of 300 "
        "query–document pairs using the same operational codebook definitions (GD, MD, HD), without seeing "
        "retriever ranks or model labels. Agreement beyond random chance was measured using Cohen's Kappa (κ), "
        "where Chapter 3 established κ ≥ 0.80 (near-perfect agreement) as the formal acceptance criterion. "
        "In addition, Chapter 3 proposed a separate human adjudication audit on 200 generated answers (100 "
        "Control and 100 Treatment) to cross-check the GPT-4o hallucination judge. Table 9 summarizes the "
        "observed Cohen's Kappa statistics, 95% bootstrap confidence intervals, raw agreement percentages, "
        "and benchmark status for both inter-rater validation checks."
    )

    add_academic_table(
        doc,
        "Table 9",
        "Inter-Rater Reliability (Cohen's Kappa) for Document Labeling and Hallucination Scoring",
        headers=[
            "Validation Audit",
            "Raters Compared",
            "n",
            "Observed Agreement (po)",
            "Chance Agreement (pe)",
            "Cohen's κ [95% CI]",
            "Criterion (κ ≥ 0.80)",
        ],
        rows=[
            ["Document Labeling (3-Class)", "Automated Labeler vs. Reviewer A", "300", "51.67%", "38.77%", "0.2107 [0.1476, 0.2767]", "Not met (Fair)"],
            ["Document Labeling (3-Class)", "Automated Labeler vs. Reviewer B", "300", "58.67%", "41.20%", "0.2971 [0.2267, 0.3722]", "Not met (Fair)"],
            ["Document Labeling (Inter-Human)", "Reviewer A vs. Reviewer B", "300", "87.00%", "68.14%", "0.5919 [0.4725, 0.6978]", "Reference (Moderate–Subst.)"],
            ["Document Labeling (Binary HD)", "Automated Labeler vs. Reviewer A / B", "300", "51.67% / 58.67%", "42.07% / 43.39%", "0.1657 / 0.2699", "Not met"],
            ["Hallucination Scoring", "Judge Model (GPT-4o) vs. Humans", "200*", "Not collected", "—", "Pending / Uncollected", "Disclosed limitation"],
        ],
        col_widths=[1.25, 1.30, 0.50, 0.72, 0.72, 0.85, 0.66],
        left_cols={0, 1},
        font_size=7.9,
        note=(
            "Three-class label distributions across the 300 blind pairs: Automated Labeler = 19 GD, 166 MD, "
            "115 HD; Reviewer A = 14 GD, 34 MD, 252 HD; Reviewer B = 5 GD, 60 MD, 235 HD. Confidence intervals "
            "were estimated via B = 10,000 bootstrap resamples (seed = 42). *200 generated answers (100 per "
            "condition) were planned for human claim-level scoring in Chapter 3, but this audit was not "
            "completed within the study timeline and is transparently recorded as a limitation rather than estimated."
        ),
    )

    add_body(
        doc,
        "Table 9 highlights two candid methodological findings that must be acknowledged objectively. First, "
        "three-class agreement between the automated document labeler and the human reviewers fell substantially "
        "below the pre-specified 0.80 threshold, yielding Cohen's κ = 0.2107 (95% CI [0.1476, 0.2767]; 51.67% "
        "observed agreement) against Reviewer A and κ = 0.2971 (95% CI [0.2267, 0.3722]; 58.67% observed "
        "agreement) against Reviewer B. Even between the two independent human reviewers, raw agreement was "
        "high at 87.00% (261 of 300 pairs identical), yet Cohen's κ reached 0.5919 (95% CI [0.4725, 0.6978]) "
        "because both reviewers assigned the Harmful category to the vast majority of items (252/300 for "
        "Reviewer A and 235/300 for Reviewer B), inflating expected chance agreement to 68.14%—a classic "
        "statistical phenomenon known as the Cohen's Kappa prevalence paradox."
    )

    add_body(
        doc,
        "Inspecting the exact class confusion counts between the automated labeler and the human reviewers "
        "reveals that their disagreement was strongly directional rather than random. Specifically, the "
        "automated labeler acted far more conservatively than the human raters, classifying 115 of the 300 "
        "pairs as Harmful and 166 as Mediocre, whereas the human reviewers classified 132 (Reviewer A) and "
        "108 (Reviewer B) of those Mediocre-labeled items as Harmful. Conversely, whenever the automated "
        "labeler did designate a passage as Harmful (115 items), human reviewers concurred overwhelmingly: "
        "Reviewer A agreed on 111 of 115 harmful calls (96.52% harmful precision; only 4 false positives) "
        "and Reviewer B agreed on 113 of 115 harmful calls (98.26% harmful precision; only 2 false positives), "
        "while human-referenced recall was conservative (44.05% against Reviewer A and 48.09% against Reviewer "
        "B). In plain terms, documents flagged as harmful by the automated pipeline were almost unanimously "
        "recognized as genuinely harmful by human evaluators, meaning the Stage 2 filter trained on high-"
        "precision harmful signals rather than noisy labels; nevertheless, because human raters judged even "
        "more borderline passages to be harmful, the formal κ ≥ 0.80 label-acceptance threshold was not met, "
        "and all document-level findings must be interpreted as conditioned on the automated codebook labeler."
    )

    add_body(
        doc,
        "Second, Table 9 transparently records that independent human adjudication of 200 generated answers "
        "(100 per condition) for Stage 5 claim-level hallucination scoring could not be completed within the "
        "research schedule. Accordingly, the answer-level hallucination reductions reported in Section 2 rest "
        "on the blinded, randomized GPT-4o ClaimJudge protocol audited via automated self-consistency testing "
        "(Section 4.2) rather than external human claim labels. Leaving this cell openly marked as uncollected "
        "preserves scientific integrity and clearly delineates a primary verification task for subsequent work."
    )

    # 4.2 Reliability Checks on the Automated Measurement Process
    add_h2(doc, "4.2. Reliability Checks on the Automated Measurement Process")

    add_body(
        doc,
        "In addition to human validation, Chapter 3 required three internal reliability audits to quantify "
        "measurement noise across the automated evaluation stack: judge self-consistency (re-scoring a random "
        "sample of 50 answers blindly with the same GPT-4o judge), generator stability (regenerating answers "
        "for 20 Treatment queries under identical decoding parameters, temperature = 0 and seed = 42), and "
        "filter training stability across three random seeds. Table 10 summarizes the observed outcomes of all "
        "three measurement reliability audits."
    )

    add_academic_table(
        doc,
        "Table 10",
        "Reliability Checks on the Automated Measurement Process",
        headers=["Reliability Audit", "Operational Procedure", "Metric Evaluated", "Observed Result", "Assessment"],
        rows=[
            [
                "Judge Self-Consistency",
                "Blinded re-scoring of n = 50 randomly sampled answers by GPT-4o",
                "Binary flag agreement; Cohen's κ; mean |ΔUCR|",
                "94.00% agreement; κ = 0.8804; mean |ΔUCR| = 0.0244",
                "High reliability (κ ≥ 0.80 met)",
            ],
            [
                "Generator Stability",
                "Regeneration of n = 20 Treatment queries by GPT-4o-mini (temp = 0, seed = 42)",
                "Decision agreement; hallucination-flag agreement (κ); exact text identity",
                "90.00% decision agree; 80.00% flag agree (κ = 0.5833); 10.00% identical text",
                "High decision stability; minor cloud decoding drift",
            ],
            [
                "Filter Multi-Seed Stability",
                "Independent training of BiomedBERT across Seeds 42, 43, and 44 (n = 5,000 val)",
                "Mean ± SD of validation TPR, FPR, F1, and AUROC",
                "TPR 0.8181 ± 0.0229; FPR 0.2202 ± 0.0215; F1 0.7557 ± 0.0025; AUROC 0.8788 ± 0.0024",
                "Highly stable across random seeds (see Table 5)",
            ],
        ],
        col_widths=[1.10, 1.35, 1.15, 1.45, 0.95],
        left_cols={0, 1, 2, 3, 4},
        font_size=8.2,
        note=(
            "All three automated reliability audits were executed on the final frozen N = 500 experimental run. "
            "Mean |ΔUCR| denotes the average absolute shift in Unsupported-Claim Rate between first and second "
            "blinded judge passes across the 50 re-scored answers."
        ),
    )

    add_body(
        doc,
        "The reliability metrics in Table 10 confirm that the automated evaluation instruments operated with "
        "strong internal consistency. In the judge self-consistency audit across 50 blindly re-scored answers, "
        "GPT-4o reproduced its exact binary hallucination classification 94.00% of the time (47 of 50 answers), "
        "achieving Cohen's κ = 0.8804—comfortably exceeding the 0.80 near-perfect reliability standard—while "
        "claim-level Unsupported-Claim Rates shifted by an average of only 0.0244 across runs. This high test–"
        "retest reproducibility confirms that the large hallucination reductions observed between Control and "
        "Treatment (20.60 percentage points for H1 and 31.60 percentage points for H2a) vastly outweighed "
        "internal scoring noise. In the generator stability audit across 20 regenerated Treatment queries, "
        "GPT-4o-mini reproduced the identical binary clinical decision 90.00% of the time (18 of 20 queries) "
        "and identical hallucination-flag outcomes 80.00% of the time (κ = 0.5833), even though verbatim "
        "sentence-for-sentence text matched in only 10.00% (2 of 20) of responses. For readers unfamiliar "
        "with cloud-hosted language models, this minor wording drift is a recognized consequence of parallel "
        "GPU floating-point batching on remote servers even when temperature is set to zero; importantly, "
        "clinical decisions remained highly stable despite slight surface paraphrasing. Together with the "
        "tight cross-seed filter convergence (Table 5), these audits establish strong internal measurement "
        "reproducibility across the automated pipeline."
    )

    # ==================================================================
    # SECTION 5: SYNTHESIS OF HYPOTHESIS OUTCOMES & IMPLICATIONS
    # ==================================================================
    add_h1(
        doc,
        "5. Synthesis of Hypothesis Test Outcomes and Methodological Implications"
    )

    add_body(
        doc,
        "To consolidate the empirical findings across all three Statements of the Problem, Table 11 maps each "
        "pre-specified hypothesis from Chapter 1 alongside its directional prediction, observed Control-versus-"
        "Treatment shift, primary and confirmatory statistical p-values, and formal verdict at α = 0.05."
    )

    add_academic_table(
        doc,
        "Table 11",
        "Summary of Pre-Specified Hypothesis Test Outcomes and Supporting Paired Analyses (N = 500 Queries)",
        headers=[
            "Hypothesis / Endpoint",
            "Predicted Direction",
            "Observed Result (Control → Treatment)",
            "Primary & Wilcoxon p-values",
            "Formal Verdict (α = 0.05)",
        ],
        rows=[
            [
                "H1 (Primary Confirmatory): Hallucination Rate",
                "Treatment < Control",
                "0.6840 → 0.4780 (Δ = +0.2060; −30.12% rel.)",
                "McNemar 1.05e-12; Wilcoxon 6.31e-13",
                "SUPPORTED",
            ],
            [
                "H2a (Component 1): HD-Induced Hallucination Rate",
                "Treatment < Control",
                "0.5220 → 0.2060 (Δ = +0.3160; −60.54% rel.)",
                "McNemar 6.58e-29; Wilcoxon 2.96e-29",
                "SUPPORTED",
            ],
            [
                "H2b (Component 2): Overall Answer Accuracy",
                "Treatment > Control",
                "0.5160 → 0.3320 (Δ = +0.1840, opp. dir.; 'No' 0.48→0.76, p=0.0156)",
                "McNemar 9.81e-17; Wilcoxon 4.53e-17",
                "Not supported (H2 Partially Supported)",
            ],
            [
                "H3: Final Context Harmful Exposure (HD@Top-5)",
                "Treatment < Control",
                "0.4848 → 0.1888 (Δ = +0.2960; −61.06% rel.)",
                "Perm. 0.0001; Wilcoxon 4.08e-65",
                "SUPPORTED",
            ],
            [
                "H4: Ground-Truth Retention (GD@Top-5 / Hit@5)",
                "Two-sided (differs)",
                "0.2360 → 0.1300 (Δ = +0.1060 drop; GTRL = 0.6481)",
                "McNemar 5.68e-12; Wilcoxon 2.22e-12",
                "SUPPORTED (Significant retention drop)",
            ],
            [
                "Supporting: Unsupported-Claim Rate (UCR)",
                "Treatment < Control",
                "0.2659 → 0.1297 (Δ = +0.1363; −51.24% rel.)",
                "Perm. 0.0001; Wilcoxon 1.08e-21",
                "SUPPORTED",
            ],
            [
                "Supporting: Reranker-Pool HD Density (Top-30)",
                "Treatment < Control",
                "0.3074 → 0.1291 (Δ = +0.1783; −58.00% rel.)",
                "Perm. 0.0001; Wilcoxon 1.92e-80",
                "SUPPORTED",
            ],
        ],
        col_widths=[1.45, 0.85, 1.55, 1.15, 1.00],
        left_cols={0, 2, 4},
        font_size=8.1,
        note=(
            "All inferential tests were conducted two-sided on the same N = 500 matched test queries at "
            "α = 0.05. Composite Hypothesis 2 is classified as Partially Supported because its hallucination-"
            "attribution component (H2a) was strongly supported while its overall accuracy component (H2b) "
            "moved significantly in the opposite direction despite significant gains on Gold 'No' queries "
            "(n = 25, exact p = 0.0156) and higher Balanced Accuracy (0.5347 vs. 0.4989)."
        ),
    )

    add_body(
        doc,
        "Synthesizing the complete evidence chain in Table 11 reveals a clear, causally coherent narrative "
        "addressing the overarching research problem posed in Chapter 1. First, the experiment verified that "
        "unfiltered biomedical RAG is highly vulnerable to retrieval-stage poisoning: Standard RAG's relevance "
        "reranker nearly doubled harmful document concentration from 25.86% in the initial pool to 48.48% in "
        "the generator's Top-5 context, exposing 86.60% of test queries to misleading abstracts and producing "
        "a 68.40% overall Hallucination Rate and a 52.20% Harmful-Document-Induced Hallucination Rate. Second, "
        "inserting the modular Stage 2 Pre-Reranking Cross-Encoder Filter (instantiated with BiomedBERT at a "
        "frozen validation threshold of τ = 0.32) intercepted 72.73% of harmful candidates with an AUROC of "
        "0.8928, slashed harmful density entering the reranker by 58.00%, cut final Top-5 harmful exposure by "
        "61.06% (H3 supported), reduced harmful-document-induced hallucinations by 60.54% (H2a supported), "
        "lowered individual unsupported claims by 51.24% (UCR supported), and achieved a decisive 30.12% "
        "relative reduction in the primary confirmatory Hallucination Rate (H1 supported; p = 1.05 × 10^-12). "
        "Crucially, because Stage 1 retrieval, Stage 3 reranking, and Stage 4 generation were held completely "
        "identical across both branches, these improvements can be attributed directly to the architectural "
        "separation of harmfulness screening from relevance reranking."
    )

    add_body(
        doc,
        "Equally important for scholarly rigor, the results exposed two concrete boundaries that qualify how "
        "these findings should be applied in practice and extended in future systems. First, single-threshold "
        "filtering on P(HD) alone created a measurable safety-versus-retention trade-off: because supportive "
        "Ground-Truth abstracts and misleading Harmful abstracts both contain concrete, on-topic biomedical "
        "claims, blocking candidates solely on P(HD) > 0.32 removed 64.94% of retrieved Ground-Truth passages, "
        "reducing Hit@5 by 10.60 percentage points (H4 supported as a retention drop) and nudging the strictly "
        "grounded generator toward conservative 'no' answers on a 95%-skewed 'yes' benchmark (H2b not "
        "supported overall, though 'no' accuracy rose from 48.00% to 76.00% and balanced accuracy improved "
        "from 49.89% to 53.47%). Second, while automated judge self-consistency (κ = 0.8804) and positive "
        "harmful-label precision against human reviewers (96.52% and 98.26%) were high, three-class document "
        "labeling agreement fell below the 0.80 criterion (κ = 0.2107 and 0.2971) and external human claim "
        "adjudication remains uncollected. Consequently, Chapter 4 establishes strong empirical proof that "
        "pre-reranking cross-encoder filtering meaningfully mitigates retrieval-induced hallucinations in "
        "biomedical RAG, while clearly illuminating the retention-aware filtering upgrades and human-adjudicated "
        "validation studies needed to advance the architecture toward clinical readiness."
    )

    return doc


def main():
    os.makedirs(os.path.dirname(OUT_PATH), exist_ok=True)
    doc = build_chapter_4()
    doc.save(OUT_PATH)
    size = os.path.getsize(OUT_PATH)
    # Word count & structural summary
    words = sum(len(p.text.split()) for p in doc.paragraphs)
    for t in doc.tables:
        for row in t.rows:
            for cell in row.cells:
                words += len(cell.text.split())
    print(f"Wrote {os.path.relpath(OUT_PATH, ROOT)} ({size:,} bytes)")
    print(f"Summary: {len(doc.paragraphs)} paragraphs, {len(doc.tables)} tables (incl. 6 figure frames), "
          f"{len(doc.inline_shapes)} embedded 300-DPI figures, ~{words:,} total words")


if __name__ == "__main__":
    main()

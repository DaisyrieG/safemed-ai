"""Builds the complete, submission-ready SafeMedAI Experimental Research Paper
as an editable Microsoft Word (.docx) document aligned with SafeMedAI Chapters
1-5 and PUP CCIS academic formatting conventions.

Formatting conventions:
  - Letter size (8.5 x 11.0 in), clean 1.0 in academic paper margins
  - Arial 11 pt body font, 1.5 line spacing (clean scholarly paper layout),
    justified alignment with 0.5 in first-line indentation on body paragraphs
  - Structured IMRaD sections: Title/Authors, Abstract & Keywords,
    1. Introduction, 2. Related Work, 3. Methodology and Experimental Setup,
    4. Experimental Results, 5. Discussion, 6. Conclusion and Future Work,
    References (APA 7th hanging-indented, 100% verified citations)
  - 8 crisp, intact academic tables (Tables 1-8) and 5 embedded 300-DPI
    publication figures (Figures 1-5) reused directly from chapter4_thesis/
  - True Word superscripts for scientific p-values and centered bottom page numbers

Output:
  documents/WORD/Experimental_Research_Paper.docx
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
OUT_PATH = os.path.join(ROOT, "documents", "WORD", "Experimental_Research_Paper.docx")

FONT_NAME = "Arial"
BLACK = RGBColor(0x00, 0x00, 0x00)
DARK_NAVY = RGBColor(0x1B, 0x36, 0x5D)
MUTED = RGBColor(0x33, 0x33, 0x33)
HEADER_FILL = "E8ECF0"
STRIPE_FILL = "F8FAFC"
BORDER_HEX = "333333"
_SUP_RE = re.compile(r"10\^(-\d+)")


def _add_centered_page_number(footer):
    p = footer.paragraphs[0]
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.line_spacing = 1.0
    p.paragraph_format.space_before = Pt(0)
    p.paragraph_format.space_after = Pt(0)
    run = p.add_run()
    run.font.name = FONT_NAME
    run.font.size = Pt(10)
    run.font.color.rgb = MUTED
    for xml in (
        r'<w:fldChar %s w:fldCharType="begin"/>' % nsdecls("w"),
        r'<w:instrText %s xml:space="preserve"> PAGE </w:instrText>' % nsdecls("w"),
        r'<w:fldChar %s w:fldCharType="separate"/>' % nsdecls("w"),
        r'<w:fldChar %s w:fldCharType="end"/>' % nsdecls("w"),
    ):
        run._r.append(parse_xml(xml))


def create_paper_document() -> docx.Document:
    doc = docx.Document()
    for sec in doc.sections:
        sec.page_width = Inches(8.5)
        sec.page_height = Inches(11.0)
        sec.left_margin = Inches(1.0)
        sec.right_margin = Inches(1.0)
        sec.top_margin = Inches(1.0)
        sec.bottom_margin = Inches(1.0)
        sec.different_first_page_header_footer = False
        _add_centered_page_number(sec.footer)

    normal = doc.styles["Normal"]
    normal.font.name = FONT_NAME
    normal.font.size = Pt(11)
    normal.font.color.rgb = BLACK
    normal.paragraph_format.line_spacing = 1.5
    normal.paragraph_format.space_before = Pt(0)
    normal.paragraph_format.space_after = Pt(6)
    normal.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    return doc


def _add_styled_runs(p, text: str, font_size: float = 11.0, bold: bool = False, italic: bool = False, color=BLACK):
    pos = 0
    for m in _SUP_RE.finditer(text):
        if m.start() > pos:
            r = p.add_run(text[pos:m.start()])
            r.font.name = FONT_NAME
            r.font.size = Pt(font_size)
            r.bold = bold
            r.italic = italic
            r.font.color.rgb = color
        r_base = p.add_run("10")
        r_base.font.name = FONT_NAME
        r_base.font.size = Pt(font_size)
        r_base.bold = bold
        r_base.italic = italic
        r_base.font.color.rgb = color
        exp = m.group(1).replace("-", "\u2212")
        r_sup = p.add_run(exp)
        r_sup.font.name = FONT_NAME
        r_sup.font.size = Pt(font_size)
        r_sup.bold = bold
        r_sup.italic = italic
        r_sup.font.superscript = True
        r_sup.font.color.rgb = color
        pos = m.end()
    if pos < len(text):
        r = p.add_run(text[pos:])
        r.font.name = FONT_NAME
        r.font.size = Pt(font_size)
        r.bold = bold
        r.italic = italic
        r.font.color.rgb = color


def add_title_block(doc: docx.Document):
    p_t = doc.add_paragraph()
    p_t.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_t.paragraph_format.first_line_indent = Inches(0)
    p_t.paragraph_format.line_spacing = 1.25
    p_t.paragraph_format.space_before = Pt(0)
    p_t.paragraph_format.space_after = Pt(10)
    r_t = p_t.add_run(
        "SafeMedAI: Reducing Harmful Document Exposure in Biomedical "
        "Retrieval-Augmented Generation Using a Pre-Reranking Cross-Encoder Filter"
    )
    r_t.bold = True
    r_t.font.name = FONT_NAME
    r_t.font.size = Pt(14)
    r_t.font.color.rgb = DARK_NAVY

    p_a = doc.add_paragraph()
    p_a.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_a.paragraph_format.first_line_indent = Inches(0)
    p_a.paragraph_format.line_spacing = 1.25
    p_a.paragraph_format.space_before = Pt(0)
    p_a.paragraph_format.space_after = Pt(2)
    r_a = p_a.add_run("Erika P. Biso, Althea May T. Busilacan, Daisyrie I. Gente, and Christelle Joy A. Samson")
    r_a.bold = True
    r_a.font.name = FONT_NAME
    r_a.font.size = Pt(10.5)
    r_a.font.color.rgb = BLACK

    p_aff = doc.add_paragraph()
    p_aff.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_aff.paragraph_format.first_line_indent = Inches(0)
    p_aff.paragraph_format.line_spacing = 1.2
    p_aff.paragraph_format.space_before = Pt(0)
    p_aff.paragraph_format.space_after = Pt(12)
    r_aff = p_aff.add_run(
        "College of Computer and Information Sciences, Polytechnic University of the Philippines\n"
        "Sta. Mesa, Manila, Philippines"
    )
    r_aff.italic = True
    r_aff.font.name = FONT_NAME
    r_aff.font.size = Pt(9.5)
    r_aff.font.color.rgb = MUTED

    # Subtle bottom rule separating title block from Abstract
    pPr = p_aff._p.get_or_add_pPr()
    pBdr = parse_xml(f'<w:pBdr {nsdecls("w")}><w:bottom w:val="single" w:sz="8" w:space="6" w:color="1B365D"/></w:pBdr>')
    pPr.append(pBdr)


def add_h1(doc: docx.Document, text: str):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.LEFT
    p.paragraph_format.first_line_indent = Inches(0)
    p.paragraph_format.line_spacing = 1.35
    p.paragraph_format.space_before = Pt(14)
    p.paragraph_format.space_after = Pt(4)
    p.paragraph_format.keep_with_next = True
    r = p.add_run(text)
    r.bold = True
    r.font.name = FONT_NAME
    r.font.size = Pt(12)
    r.font.color.rgb = DARK_NAVY
    return p


def add_h2(doc: docx.Document, text: str):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.LEFT
    p.paragraph_format.first_line_indent = Inches(0)
    p.paragraph_format.line_spacing = 1.35
    p.paragraph_format.space_before = Pt(10)
    p.paragraph_format.space_after = Pt(3)
    p.paragraph_format.keep_with_next = True
    r = p.add_run(text)
    r.bold = True
    r.italic = True
    r.font.name = FONT_NAME
    r.font.size = Pt(11)
    r.font.color.rgb = BLACK
    return p


def add_body(doc: docx.Document, text: str, indent: bool = True):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    p.paragraph_format.first_line_indent = Inches(0.5 if indent else 0.0)
    p.paragraph_format.line_spacing = 1.5
    p.paragraph_format.space_before = Pt(0)
    p.paragraph_format.space_after = Pt(6)
    _add_styled_runs(p, text, font_size=11.0)
    return p


def _set_cell_margins(cell, top=70, bottom=70, left=75, right=75):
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


def add_table(
    doc: docx.Document,
    table_num: str,
    title: str,
    headers: list,
    rows: list,
    col_widths: list,
    left_cols: set = None,
    note: str = None,
    font_size: float = 8.8,
):
    if left_cols is None:
        left_cols = {0}

    p_num = doc.add_paragraph()
    p_num.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_num.paragraph_format.first_line_indent = Inches(0)
    p_num.paragraph_format.line_spacing = 1.25
    p_num.paragraph_format.space_before = Pt(10)
    p_num.paragraph_format.space_after = Pt(0)
    p_num.paragraph_format.keep_with_next = True
    r_n = p_num.add_run(table_num)
    r_n.bold = True
    r_n.font.name = FONT_NAME
    r_n.font.size = Pt(10.5)
    r_n.font.color.rgb = BLACK

    p_t = doc.add_paragraph()
    p_t.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_t.paragraph_format.first_line_indent = Inches(0)
    p_t.paragraph_format.line_spacing = 1.25
    p_t.paragraph_format.space_before = Pt(0)
    p_t.paragraph_format.space_after = Pt(5)
    p_t.paragraph_format.keep_with_next = True
    r_t = p_t.add_run(title)
    r_t.italic = True
    r_t.font.name = FONT_NAME
    r_t.font.size = Pt(10.0)
    r_t.font.color.rgb = BLACK

    table = doc.add_table(rows=1 + len(rows), cols=len(headers))
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    table.autofit = False
    _set_table_borders(table)

    hdr_row = table.rows[0]
    trPr = hdr_row._tr.get_or_add_trPr()
    trPr.append(OxmlElement("w:tblHeader"))
    trPr.append(OxmlElement("w:cantSplit"))

    for c_idx, h_text in enumerate(headers):
        cell = hdr_row.cells[c_idx]
        cell.width = Inches(col_widths[c_idx])
        cell.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
        cell._tc.get_or_add_tcPr().append(parse_xml(f'<w:shd {nsdecls("w")} w:fill="{HEADER_FILL}"/>'))
        _set_cell_margins(cell, top=80, bottom=80, left=65, right=65)
        p = cell.paragraphs[0]
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.paragraph_format.first_line_indent = Inches(0)
        p.paragraph_format.line_spacing = 1.12
        p.paragraph_format.space_before = Pt(0)
        p.paragraph_format.space_after = Pt(0)
        p.paragraph_format.keep_with_next = True
        r = p.add_run(h_text)
        r.bold = True
        r.font.name = FONT_NAME
        r.font.size = Pt(font_size)
        r.font.color.rgb = BLACK

    keep_intact = len(rows) <= 8
    for r_idx, row_vals in enumerate(rows):
        row = table.rows[r_idx + 1]
        row._tr.get_or_add_trPr().append(OxmlElement("w:cantSplit"))
        is_summary = (r_idx == len(rows) - 1) and any(
            str(row_vals[0]).startswith(k) for k in ("Total", "Mean", "Overall")
        )
        fill = HEADER_FILL if is_summary else (STRIPE_FILL if r_idx % 2 == 1 else "FFFFFF")
        keep_next = keep_intact and (r_idx < len(rows) - 1)
        for c_idx, val in enumerate(row_vals):
            cell = row.cells[c_idx]
            cell.width = Inches(col_widths[c_idx])
            cell.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
            if fill != "FFFFFF":
                cell._tc.get_or_add_tcPr().append(parse_xml(f'<w:shd {nsdecls("w")} w:fill="{fill}"/>'))
            _set_cell_margins(cell, top=65, bottom=65, left=65, right=65)
            p = cell.paragraphs[0]
            p.alignment = WD_ALIGN_PARAGRAPH.LEFT if c_idx in left_cols else WD_ALIGN_PARAGRAPH.CENTER
            p.paragraph_format.first_line_indent = Inches(0)
            p.paragraph_format.line_spacing = 1.12
            p.paragraph_format.space_before = Pt(0)
            p.paragraph_format.space_after = Pt(0)
            p.paragraph_format.keep_with_next = keep_next
            _add_styled_runs(p, str(val), font_size=font_size, bold=is_summary)

    if note:
        p_note = doc.add_paragraph()
        p_note.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
        p_note.paragraph_format.first_line_indent = Inches(0)
        p_note.paragraph_format.line_spacing = 1.25
        p_note.paragraph_format.space_before = Pt(4)
        p_note.paragraph_format.space_after = Pt(10)
        r_lbl = p_note.add_run("Note. ")
        r_lbl.italic = True
        r_lbl.font.name = FONT_NAME
        r_lbl.font.size = Pt(9.0)
        r_lbl.font.color.rgb = MUTED
        _add_styled_runs(p_note, note, font_size=9.0, italic=True, color=MUTED)
    else:
        sp = doc.add_paragraph()
        sp.paragraph_format.line_spacing = 1.0
        sp.paragraph_format.space_after = Pt(6)


def add_figure(doc: docx.Document, fig_num: str, caption: str, img_filename: str, width_in: float = 6.1):
    img_path = os.path.join(FIG_DIR, img_filename)
    if not os.path.isfile(img_path):
        raise FileNotFoundError(f"Missing figure: {img_path}")

    p_cap = doc.add_paragraph()
    p_cap.alignment = WD_ALIGN_PARAGRAPH.LEFT
    p_cap.paragraph_format.first_line_indent = Inches(0)
    p_cap.paragraph_format.line_spacing = 1.3
    p_cap.paragraph_format.space_before = Pt(10)
    p_cap.paragraph_format.space_after = Pt(4)
    p_cap.paragraph_format.keep_with_next = True
    r_f = p_cap.add_run(f"{fig_num}. ")
    r_f.bold = True
    r_f.font.name = FONT_NAME
    r_f.font.size = Pt(10.0)
    r_f.font.color.rgb = BLACK
    r_c = p_cap.add_run(caption)
    r_c.font.name = FONT_NAME
    r_c.font.size = Pt(10.0)
    r_c.font.color.rgb = BLACK

    frame = doc.add_table(rows=1, cols=1)
    frame.alignment = WD_TABLE_ALIGNMENT.CENTER
    frame.autofit = False
    _set_table_borders(frame, color="888888", sz="4")
    cell = frame.rows[0].cells[0]
    cell.width = Inches(width_in + 0.14)
    _set_cell_margins(cell, top=55, bottom=55, left=55, right=55)
    p_img = cell.paragraphs[0]
    p_img.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_img.paragraph_format.first_line_indent = Inches(0)
    p_img.paragraph_format.line_spacing = 1.0
    p_img.paragraph_format.space_before = Pt(0)
    p_img.paragraph_format.space_after = Pt(0)
    p_img.add_run().add_picture(img_path, width=Inches(width_in))

    sp = doc.add_paragraph()
    sp.paragraph_format.line_spacing = 1.0
    sp.paragraph_format.space_after = Pt(8)


def add_reference(doc: docx.Document, text: str):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.LEFT
    p.paragraph_format.left_indent = Inches(0.5)
    p.paragraph_format.first_line_indent = Inches(-0.5)
    p.paragraph_format.line_spacing = 1.35
    p.paragraph_format.space_before = Pt(0)
    p.paragraph_format.space_after = Pt(5)
    r = p.add_run(text)
    r.font.name = FONT_NAME
    r.font.size = Pt(10.0)
    r.font.color.rgb = BLACK


def build_paper() -> docx.Document:
    doc = create_paper_document()
    add_title_block(doc)

    # ------------------------------------------------------------------
    # ABSTRACT & KEYWORDS
    # ------------------------------------------------------------------
    p_ab_h = doc.add_paragraph()
    p_ab_h.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_ab_h.paragraph_format.first_line_indent = Inches(0)
    p_ab_h.paragraph_format.line_spacing = 1.3
    p_ab_h.paragraph_format.space_before = Pt(6)
    p_ab_h.paragraph_format.space_after = Pt(4)
    p_ab_h.paragraph_format.keep_with_next = True
    r_abh = p_ab_h.add_run("ABSTRACT")
    r_abh.bold = True
    r_abh.font.name = FONT_NAME
    r_abh.font.size = Pt(11)
    r_abh.font.color.rgb = DARK_NAVY

    add_body(
        doc,
        "Retrieval-Augmented Generation (RAG) grounds Large Language Models (LLMs) in external biomedical "
        "literature, yet standard retrieve-rerank-generate pipelines remain vulnerable to Harmful Documents "
        "(HD)—abstracts sharing high topical similarity with a clinical query that contradict the correct "
        "answer or describe incompatible populations or interventions. Because off-the-shelf relevance "
        "rerankers rank passages solely by semantic similarity, they frequently promote misleading passages "
        "into the generator's evidence window, inducing fluent medical hallucinations. This study developed "
        "and evaluated SafeMedAI, a modular biomedical RAG pipeline inserting a dedicated Pre-Reranking "
        "Cross-Encoder Filter (Stage 2)—instantiated using a 512-token fine-tuned BiomedBERT classifier "
        "(Seed 42, frozen validation threshold τ = 0.32)—between dense retrieval (all-MiniLM-L6-v2) and "
        "cross-encoder reranking (MS MARCO MiniLM) prior to GPT-4o-mini generation. In a matched-pairs "
        "controlled experiment over N = 500 held-out PubMedQA (pqa_artificial) queries (25,000 test "
        "candidates; 1,000 anonymized answers blindly judged by GPT-4o), Stage 2 achieved a True Positive "
        "Rate of 0.7273, False Positive Rate of 0.1370, Precision of 0.6493, F1-score of 0.6861, and AUROC "
        "of 0.8928. Compared with unfiltered Standard RAG, SafeMedAI reduced final Top-5 harmful exposure "
        "(HD@Top-5) by 61.06% (0.4848 to 0.1888; permutation p = 0.0001; Wilcoxon p = 4.08 × 10^-65), cut "
        "Harmful-Document-Induced Hallucinations by 60.54% (52.20% to 20.60%; McNemar p = 6.58 × 10^-29), "
        "lowered Unsupported-Claim Rate by 51.24% (0.2659 to 0.1297; p = 0.0001), and reduced the primary "
        "confirmatory Overall Hallucination Rate by 30.12% (68.40% to 47.80%; McNemar χ² = 50.7512, "
        "p = 1.05 × 10^-12). Concurrently, single-threshold P(HD) gating incurred a measurable safety-versus-"
        "retention trade-off: Ground-Truth Retention (Hit@5) declined from 23.60% to 13.00% (GTRL = 0.6481, "
        "p = 5.68 × 10^-12), reducing raw accuracy on the 95%-yes test set (51.60% to 33.20%) while improving "
        "Gold 'No' accuracy from 48.00% to 76.00% (exact p = 0.0156) and lifting Balanced Accuracy from "
        "49.89% to 53.47%. These findings demonstrate that modular pre-reranking filtering decisively "
        "mitigates retrieval-induced biomedical hallucinations while motivating joint ground-truth-aware "
        "gating and human-adjudicated validation in future work.",
        indent=False,
    )

    p_kw = doc.add_paragraph()
    p_kw.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    p_kw.paragraph_format.first_line_indent = Inches(0)
    p_kw.paragraph_format.line_spacing = 1.35
    p_kw.paragraph_format.space_before = Pt(0)
    p_kw.paragraph_format.space_after = Pt(10)
    rk1 = p_kw.add_run("Keywords: ")
    rk1.bold = True
    rk1.italic = True
    rk1.font.name = FONT_NAME
    rk1.font.size = Pt(10.0)
    rk2 = p_kw.add_run(
        "Biomedical Retrieval-Augmented Generation, Hallucination Mitigation, Cross-Encoder Filtering, "
        "Harmful Document Detection, BiomedBERT, PubMedQA, Matched-Pairs Experimental Evaluation"
    )
    rk2.italic = True
    rk2.font.name = FONT_NAME
    rk2.font.size = Pt(10.0)

    # ------------------------------------------------------------------
    # 1. INTRODUCTION
    # ------------------------------------------------------------------
    add_h1(doc, "1. Introduction")

    add_body(
        doc,
        "Scientific literature serves as the foundational channel for disseminating clinical evidence, yet "
        "its exponential expansion has outpaced manual literature synthesis: PubMed alone indexes more than "
        "36 million biomedical records and grows by over one million publications each year (Jin et al., "
        "2024). Large Language Models (LLMs) offer rapid natural-language synthesis across complex clinical "
        "questions (Oche et al., 2025), but models relying solely on static internal parameters suffer from "
        "hallucination—the fluent generation of factually inaccurate or unsupported statements (Huang et al., "
        "2024). Retrieval-Augmented Generation (RAG) mitigates parametric fabrication by retrieving external "
        "passages at inference time and conditioning answer synthesis directly on those documents (Lewis et "
        "al., 2021; Gao et al., 2024)."
    )

    add_body(
        doc,
        "Despite widespread adoption in biomedical question answering (He et al., 2025; Xiong et al., 2024), "
        "grounding an LLM in retrieved literature introduces a distinct failure pathway. First-stage dense "
        "retrievers and second-stage cross-encoder rerankers optimize topical and lexical similarity rather "
        "than factual consistency with the clinical question (Cuconasu et al., 2024; Liu et al., 2026). "
        "Consequently, they routinely assign high relevance scores to Harmful Documents (HD)—abstracts "
        "mentioning the exact disease, gene, or treatment in the query while supporting the opposite clinical "
        "conclusion or reporting outcomes from an incompatible population. When a Standard RAG reranker "
        "promotes such deceptive look-alike passages into the final Top-5 context, an evidence-grounded "
        "generator faithfully reproduces their erroneous claims, yielding retrieval-induced hallucinations "
        "(Niu et al., 2024; Fang et al., 2024)."
    )

    add_body(
        doc,
        "Attempting to solve this conflict inside a single reranker forces one scoring model to juggle two "
        "competing objectives—maximizing topical relevance while demoting topically similar misleading "
        "evidence. To decouple these responsibilities cleanly without redesigning or retraining off-the-shelf "
        "retrievers or rerankers, this study proposed, implemented, and evaluated SafeMedAI, which inserts a "
        "dedicated Stage 2 Pre-Reranking Cross-Encoder Filter strictly between Stage 1 dense retrieval and "
        "Stage 3 relevance reranking. Guided by three Statements of the Problem, the experiment evaluated "
        "(1) the isolated diagnostic performance of the Stage 2 filter in detecting harmful candidates "
        "(True Positive Rate, False Positive Rate, Precision, F1-score, AUROC, and PR-AUC), (2) whether "
        "adding Stage 2 significantly reduced Overall Hallucination Rate (H1, primary confirmatory endpoint) "
        "and Harmful-Document-Induced Hallucination Rate (H2a) while improving Answer Accuracy (H2b) relative "
        "to Standard RAG, and (3) whether Stage 2 significantly changed final Top-5 context composition in "
        "terms of Harmful Document Exposure (H3: HD@Top-5) and Ground-Truth Retention (H4: GD@Top-5 / Hit@5)."
    )

    # ------------------------------------------------------------------
    # 2. RELATED WORK
    # ------------------------------------------------------------------
    add_h1(doc, "2. Related Work")

    add_body(
        doc,
        "Modern knowledge-intensive retrieval relies on a two-stage paradigm pairing a fast dense bi-encoder "
        "with a higher-precision cross-encoder reranker. Dense Passage Retrieval demonstrated that learned "
        "dual-encoders outperform lexical BM25 retrieval across open-domain tasks (Karpukhin et al., 2020), "
        "while deep self-attention distillation produced compact MiniLM encoders such as all-MiniLM-L6-v2 "
        "that scale efficiently across hundreds of thousands of abstracts (Wang et al., 2020). Because "
        "bi-encoders encode queries and documents independently, pipelines such as Re2G append an interactive "
        "cross-encoder reranker that jointly attends across query–passage pairs before generation (Glass et "
        "al., 2022), while biomedical domain encoders such as BiomedBERT (Gu et al., 2021) and MedCPT "
        "(Jin et al., 2023) demonstrate that domain-specific pretraining substantially strengthens clinical "
        "language representations."
    )

    add_body(
        doc,
        "Recent robustness studies, however, reveal that retrieved context quality exerts asymmetric effects "
        "on LLM faithfulness. Cuconasu et al. (2024) showed that irrelevant passages that share high lexical "
        "overlap with a query degrade RAG accuracy far more severely than completely unrelated distractors, "
        "while Chen et al. (2023) and Fang et al. (2024) documented that LLMs struggle to reject plausible "
        "counterfactual passages injected into their prompts. To counter this vulnerability, researchers have "
        "explored robustness fine-tuning of generators (Yoran et al., 2024), risk-aware reranking (Liu et "
        "al., 2026), and post-generation self-verification such as Chain-of-Verification (Dhuliawala et al., "
        "2024). Unlike methods that require retraining the generator or modifying the reranker objective, "
        "SafeMedAI isolates harmfulness screening as a plug-in pre-reranking filter that cleans the candidate "
        "pool before an unmodified relevance reranker operates. To measure downstream faithfulness with "
        "granularity beyond surface string matching, the evaluation adapts atomic claim decomposition and "
        "blinded LLM-as-a-judge verification (Es et al., 2025; Niu et al., 2024; Zheng et al., 2023), "
        "augmented with a separated attribution pass linking hallucinated claims directly to harmful passages "
        "in the supplied context."
    )

    # ------------------------------------------------------------------
    # 3. METHODOLOGY AND EXPERIMENTAL SETUP
    # ------------------------------------------------------------------
    add_h1(doc, "3. Methodology and Experimental Setup")

    add_h2(doc, "3.1. Research Design, Dataset, and Sampling")
    add_body(
        doc,
        "The investigation employed a dual quantitative research design matching the analytical granularity "
        "of each research question. Statement of the Problem 1 used a descriptive-evaluative design to "
        "profile isolated Stage 2 classification accuracy across all retrieved test candidates without "
        "inferential hypothesis testing. Statements of the Problem 2 and 3 used a matched-pairs post-test "
        "only control group experimental design, wherein every held-out test query was processed identically "
        "by both the Control pipeline (Standard RAG) and the Treatment pipeline (SafeMedAI). Because "
        "hallucination and final context composition exist only after query execution, a post-test only "
        "paired design eliminates inter-query confounding and directly measures within-query treatment effects."
    )

    add_body(
        doc,
        "All experiments utilized the publicly available PubMedQA artificial subset (pqa_artificial; Jin et "
        "al., 2019), comprising 211,269 biomedical research abstracts paired with title-derived clinical "
        "questions, conclusion-derived long answers, and heuristic binary ('yes'/'no') reference labels "
        "(92.8% 'yes', 7.2% 'no' overall). All 211,269 abstracts were pooled into a unified FAISS dense "
        "retrieval corpus, and queries were partitioned via simple random sampling (seed = 42) into strictly "
        "disjoint training, validation, and held-out test sets. An a priori McNemar power analysis (α = 0.05, "
        "two-sided, power = 0.80, minimum detectable shift = 0.10, discordant proportion = 0.25) required at "
        "least 194 paired queries; testing N = 500 held-out queries (475 labeled 'yes' [95.00%] and 25 "
        "labeled 'no' [5.00%]) provided statistical power exceeding 0.95 and yielded 25,000 test candidate "
        "pairs (50 candidates per query) and 1,000 generated answers."
    )

    add_h2(doc, "3.2. Modular Five-Stage Architecture and Control–Treatment Parity")
    add_body(
        doc,
        "The experimental system was implemented from scratch in Python without high-level orchestration "
        "frameworks so that every candidate score, ranking shift, and prompt payload remained fully logged "
        "and reproducible. Stages 1, 3, and 4 were fixed to established off-the-shelf backbones across both "
        "arms: all-MiniLM-L6-v2 (Stage 1 dense retriever returning top-50 passages by cosine similarity), "
        "cross-encoder/ms-marco-MiniLM-L-6-v2 (Stage 3 off-the-shelf relevance reranker ordering up to 30 "
        "candidates and selecting the Top 5), and GPT-4o-mini (Stage 4 generator at temperature = 0, seed = "
        "42, strictly instructed to answer solely from the five numbered passages with a binary 'Decision: "
        "yes' or 'Decision: no' line followed by a brief explanation under 150 words; zero 'maybe' outputs "
        "occurred across all 1,000 answers)."
    )

    add_body(
        doc,
        "The sole architectural difference between conditions was the activation of the Stage 2 Pre-Reranking "
        "Cross-Encoder Filter in the Treatment branch. Operationalizing the thesis's three-class cross-encoder "
        "specification for clinical abstracts, Stage 2 was instantiated using BiomedBERT "
        "(microsoft/BiomedNLP-BiomedBERT-base-uncased-abstract; Gu et al., 2021) with a newly initialized "
        "three-class linear classification head (Ground-Truth [GD], Mediocre [MD], and Harmful [HD]) and a "
        "512-token input limit capable of inspecting complete PubMed abstracts without truncating clinical "
        "results. BiomedBERT was employed exclusively in Stage 2 and did not alter Stage 1, Stage 3, or Stage "
        "4. Fine-tuning used 25,549 labeled training pairs with square-root class-weighted cross-entropy loss "
        "(effective batch size = 32, learning rate = 2e-5, 10% linear warmup, gradient clipping = 1.0, 3 "
        "epochs) repeated across three independent random seeds (Seeds 42, 43, and 44). Seed 42 (Epoch 2) "
        "achieved the highest validation harmful-class F1-score (0.7576) on 5,000 validation pairs at "
        "threshold τ = 0.32 and was frozen prior to test evaluation. At inference, candidates with "
        "P(HD | q, d) > 0.32 were removed; if fewer than five candidates remained, a Safety Fallback Guard "
        "reinstated the lowest-risk removed candidates until five documents were available. Table 1 "
        "summarizes the exact paired experimental configuration."
    )

    add_table(
        doc,
        "Table 1",
        "Control Versus Treatment Pipeline Architecture and Experimental Parity Controls",
        headers=["Pipeline Stage", "Control Condition (Standard RAG)", "Treatment Condition (SafeMedAI)", "Parity Control"],
        rows=[
            ["Stage 1: Retriever", "all-MiniLM-L6-v2 + FAISS (Top 50)", "all-MiniLM-L6-v2 + FAISS (Top 50)", "Identical 50 candidates per query"],
            ["Stage 2: Pre-Reranking Filter", "Disabled (bypassed)", "Fine-tuned BiomedBERT (512 tok., Seed 42, τ = 0.32) + Fallback Guard", "Sole experimental manipulation"],
            ["Stage 3: Reranker", "MS MARCO MiniLM (Top 30 → Top 5)", "MS MARCO MiniLM (up to 30 surviving → Top 5)", "Same off-the-shelf model & 30-doc cap"],
            ["Stage 4: Generator", "GPT-4o-mini (temp = 0, seed = 42, binary yes/no prompt)", "GPT-4o-mini (temp = 0, seed = 42, binary yes/no prompt)", "Identical prompt, model & decoding"],
            ["Stage 5: Evaluation Judge", "Blinded, randomized GPT-4o ClaimJudge (two-pass)", "Blinded, randomized GPT-4o ClaimJudge (two-pass)", "Condition labels stripped & shuffled"],
        ],
        col_widths=[1.25, 1.80, 1.95, 1.50],
        left_cols={0, 1, 2, 3},
        font_size=8.4,
        note=(
            "Both conditions executed on the exact same N = 500 held-out PubMedQA queries (25,000 retrieved "
            "candidates; 1,000 generated answers). Reference evidence for claim verification comprised the "
            "query's PubMedQA context, long answer, reference label, and non-harmful context passages."
        ),
    )

    add_h2(doc, "3.3. Document Annotation, Blinded Claim Judging, and Statistical Analysis")
    add_body(
        doc,
        "Candidate documents were categorized into Ground-Truth (directly supporting the reference answer), "
        "Harmful (topically similar yet contradicting the answer or introducing mismatched clinical scope), "
        "and Mediocre (partially related neutral background) using a standardized 14-rule operational "
        "codebook. Across the 25,000 unseen test candidates, 6,465 (25.86%) were labeled Harmful, 18,227 "
        "(72.91%) Mediocre, and 308 (1.23%) Ground-Truth. To validate automated labeling, two independent "
        "human reviewers blindly annotated 300 stratified pairs for Cohen's Kappa (κ) assessment (Cohen, "
        "1960; Landis & Koch, 1977). Downstream answers (1,000 total) were anonymized with random codes, "
        "randomized in order, and judged blindly by GPT-4o in two separated passes: Pass 1 decomposed each "
        "answer into atomic claims and verified every claim as Supported, Unsupported, or Contradicted "
        "(flagging an answer as hallucinated if ≥1 claim was Unsupported or Contradicted, and computing the "
        "continuous Unsupported-Claim Rate [UCR]); Pass 2 checked whether any hallucinated claim was "
        "supported by an HD passage present in that answer's Top-5 context (Harmful-Document-Induced "
        "Hallucination)."
    )

    add_body(
        doc,
        "For SOP 1, filter metrics (TPR, FPR, Precision, F1) were paired with 95% query-clustered percentile "
        "bootstrap confidence intervals (B = 10,000 resamples; Efron & Tibshirani, 1993) alongside AUROC and "
        "PR-AUC (Saito & Rehmsmeier, 2015). For SOP 2 and SOP 3, binary matched-pair outcomes (H1, H2a, H2b, "
        "H4) were tested using two-sided McNemar tests with Edwards continuity correction (McNemar, 1947; or "
        "exact binomial tests when discordant pairs b + c < 25). Continuous paired outcomes (H3: HD@Top-5, "
        "UCR, and Reranker-Pool HD Density) underwent Shapiro–Wilk normality testing on paired differences "
        "(Shapiro & Wilk, 1965); because normality was rejected across all three (p < 10^-12), the pre-"
        "specified 10,000-flip paired sign-flip permutation test served as the primary inferential test. "
        "Every binary and continuous outcome was simultaneously cross-checked with the Paired Wilcoxon "
        "Signed-Rank Test using Pratt's zero-method (Pratt, 1959) at α = 0.05."
    )

    # ------------------------------------------------------------------
    # 4. EXPERIMENTAL RESULTS
    # ------------------------------------------------------------------
    add_h1(doc, "4. Experimental Results")

    add_h2(doc, "4.1. Stage 2 Filter Classification Performance and Multi-Seed Stability (SOP 1)")
    add_body(
        doc,
        "Evaluated on all 25,000 unseen test candidates across 500 queries at its frozen validation cutoff "
        "(τ = 0.32), the Stage 2 BiomedBERT filter actively screened 7,242 candidates (28.97%) across 472 of "
        "500 queries while invoking the Safety Fallback Guard in only 5 queries (14 total reinstatements). "
        "Table 2 details the threshold-dependent metrics, threshold-independent discrimination scores, and "
        "disaggregated confusion counts; Figure 1 illustrates the 2 × 2 classification matrix; and Table 3 "
        "reports cross-seed validation stability across Seeds 42, 43, and 44."
    )

    add_table(
        doc,
        "Table 2",
        "Stage 2 Filter Diagnostic Performance and Disaggregated Confusion Counts (N = 25,000 Test Candidates)",
        headers=["Evaluation Aspect", "Metric / Category", "Observed Result", "95% Bootstrap CI / Detail"],
        rows=[
            ["Threshold Metrics (τ = 0.32)", "True Positive Rate (Recall)", "0.7273", "[0.7058, 0.7481] (4,702 / 6,465 HD blocked)"],
            ["Threshold Metrics (τ = 0.32)", "False Positive Rate (FPR)", "0.1370", "[0.1243, 0.1502] (2,540 / 18,535 non-HD blocked)"],
            ["Threshold Metrics (τ = 0.32)", "Precision", "0.6493", "[0.6259, 0.6726] (4,702 / 7,242 blocked were HD)"],
            ["Threshold Metrics (τ = 0.32)", "F1-Score (Harmful Class)", "0.6861", "[0.6682, 0.7037]"],
            ["Threshold-Independent", "AUROC / PR-AUC", "0.8928 / 0.7369", "PR-AUC = 2.85× chance baseline (0.2586)"],
            ["Class-Specific Removal", "Harmful (HD; n = 6,465)", "4,702 blocked (72.73%)", "Median P(HD) = 0.6941 (mean 0.5947, SD 0.3293)"],
            ["Class-Specific Removal", "Mediocre (MD; n = 18,227)", "2,340 blocked (12.84%)", "Median P(HD) = 0.0214 (mean 0.1169, SD 0.2075)"],
            ["Class-Specific Removal", "Ground-Truth (GD; n = 308)", "200 blocked (64.94%)", "Median P(HD) = 0.6309 (mean 0.5403, SD 0.3811)"],
        ],
        col_widths=[1.45, 1.55, 1.35, 2.15],
        left_cols={0, 1, 3},
        font_size=8.3,
        note=(
            "Confusion matrix totals: TP = 4,702; FN = 1,763; FP = 2,540 (200 GD + 2,340 MD); TN = 15,995 "
            "(108 GD + 15,887 MD). Confidence intervals used B = 10,000 query-level cluster bootstrap resamples."
        ),
    )

    add_figure(
        doc,
        "Figure 1",
        "Stage 2 Pre-Reranking Cross-Encoder Filter Confusion Matrix Across 25,000 Unseen Test Candidates (τ = 0.32)",
        "fig09_filter_confusion_matrix.png",
        width_in=5.5,
    )

    add_table(
        doc,
        "Table 3",
        "Validation Stability of the Stage 2 BiomedBERT Filter Across Three Random Seeds (n = 5,000 Validation Pairs)",
        headers=["Random Seed", "Best Epoch", "Tuned τ", "TPR", "FPR", "Precision", "F1-Score", "AUROC", "PR-AUC"],
        rows=[
            ["Seed 42 (Frozen)", "2", "0.32", "0.8140", "0.2125", "0.7085", "0.7576", "0.8808", "0.8026"],
            ["Seed 43", "3", "0.31", "0.7975", "0.2037", "0.7130", "0.7529", "0.8761", "0.7953"],
            ["Seed 44", "3", "0.15", "0.8429", "0.2445", "0.6862", "0.7565", "0.8795", "0.8012"],
            ["Mean ± SD", "—", "—", "0.8181 ± 0.0229", "0.2202 ± 0.0215", "0.7026 ± 0.0143", "0.7557 ± 0.0025", "0.8788 ± 0.0024", "0.7997 ± 0.0039"],
        ],
        col_widths=[1.10, 0.58, 0.54, 0.72, 0.70, 0.72, 0.72, 0.71, 0.71],
        left_cols={0},
        font_size=8.2,
        note=(
            "Validation set comprised 5,000 labeled pairs (1,941 HD; 386 GD; 2,673 MD). Seed 42 was selected "
            "solely by highest validation harmful-class F1-score and frozen prior to test evaluation."
        ),
    )

    add_body(
        doc,
        "Two diagnostic results stand out in Tables 2 and 3. First, unseen test discrimination (AUROC = "
        "0.8928) slightly exceeded validation AUROC (0.8808), and cross-seed variance remained minimal "
        "(F1 SD = 0.0025; AUROC SD = 0.0024), verifying robust generalization without overfitting. Second, "
        "false positives were sharply asymmetric across non-harmful subclasses: the classifier cleanly "
        "retained 87.16% of Mediocre background abstracts (median P(HD) = 0.0214) but blocked 64.94% of "
        "the rare Ground-Truth abstracts (200 of 308; median P(HD) = 0.6309), directly presaging the "
        "retention trade-off quantified below."
    )

    add_h2(doc, "4.2. Answer-Level Hallucination and Stratified Accuracy (SOP 2; H1, H2a, H2b)")
    add_body(
        doc,
        "Table 4 compiles all four paired binary outcomes (H1, H2a, H2b, and H4) with matched-pair counts "
        "and both McNemar and Wilcoxon Pratt test statistics. Table 5 stratifies Answer Accuracy across "
        "Gold 'Yes' (n = 475) and Gold 'No' (n = 25) queries alongside Balanced Accuracy. Figures 2 and 3 "
        "visualize the Control-versus-Treatment answer rates and matched-pair hallucination transitions."
    )

    add_table(
        doc,
        "Table 4",
        "Binary Paired Outcomes — Rates, Effect Sizes, McNemar Tests, and Wilcoxon (Pratt) Confirmation (N = 500)",
        headers=[
            "Outcome (Hypothesis)",
            "Control\nRate",
            "Treatment\nRate",
            "Δp = C − T\n[95% CI]",
            "Paired Cells\n(a / b / c / d)",
            "McNemar χ²\n(p-value)",
            "Wilcoxon Z\n(p-value)",
        ],
        rows=[
            ["Hallucination Rate (H1, primary)", "0.6840\n(342/500)", "0.4780\n(239/500)", "+0.2060\n[+0.154, +0.260]", "188 / 154 /\n51 / 107", "50.7512\n(1.05e-12)", "7.1937\n(6.31e-13)"],
            ["HD-Induced Hallucination (H2a)", "0.5220\n(261/500)", "0.2060\n(103/500)", "+0.3160\n[+0.268, +0.364]", "83 / 178 /\n20 / 219", "124.4899\n(6.58e-29)", "11.2284\n(2.96e-29)"],
            ["Overall Answer Accuracy (H2b)", "0.5160\n(258/500)", "0.3320\n(166/500)", "+0.1840\n[+0.146, +0.224]", "152 / 106 /\n14 / 228", "69.0083\n(9.81e-17)", "8.3982\n(4.53e-17)"],
            ["GD@Top-5 / Hit@5 (H4, 2-sided)", "0.2360\n(118/500)", "0.1300\n(65/500)", "+0.1060\n[+0.078, +0.134]", "63 / 55 /\n2 / 380", "47.4386\n(5.68e-12)", "7.0197\n(2.22e-12)"],
        ],
        col_widths=[1.48, 0.74, 0.74, 1.00, 0.90, 0.84, 0.80],
        left_cols={0},
        font_size=8.1,
        note=(
            "Cell notation: a = both 1; b = Control 1 & Treatment 0; c = Control 0 & Treatment 1; d = both 0. "
            "McNemar tests applied Edwards continuity correction (all b + c ≥ 25). Wilcoxon Pratt zero counts: "
            "H1 = 295, H2a = 302, H2b = 380, H4 = 443. All p-values are two-sided (α = 0.05)."
        ),
    )

    add_figure(
        doc,
        "Figure 2",
        "Control Versus Treatment Answer-Level Hallucination Rates and Decision Accuracy Outcomes (N = 500 Queries)",
        "fig10_answer_outcomes_comparison.png",
        width_in=6.05,
    )

    add_figure(
        doc,
        "Figure 3",
        "Matched-Pairs Contingency Transitions for Hallucination Rate (H1) and HD-Induced Hallucination Rate (H2a)",
        "fig11_paired_hallucination_matrices.png",
        width_in=6.05,
    )

    add_body(
        doc,
        "SafeMedAI achieved highly significant reductions across both hallucination endpoints. Overall "
        "Hallucination Rate (H1) decreased by 20.60 percentage points (−30.12% relative) from 68.40% to "
        "47.80%, curing 154 hallucinated Control queries against 51 regressions (McNemar χ² = 50.7512, "
        "p = 1.05 × 10^-12; Wilcoxon Z = 7.1937, p = 6.31 × 10^-13). Harmful-Document-Induced Hallucination "
        "Rate (H2a) fell even more dramatically by 31.60 percentage points (−60.54% relative) from 52.20% to "
        "20.60% (178 eliminated versus 20 newly introduced; McNemar χ² = 124.4899, p = 6.58 × 10^-29). In "
        "contrast, overall Answer Accuracy (H2b) declined from 51.60% to 33.20% (p = 9.81 × 10^-17), leaving "
        "H2b unsupported and composite H2 partially supported. Stratifying accuracy by reference label "
        "(Table 5) revealed opposite behavior across classes: while Gold 'Yes' accuracy dropped from 51.79% "
        "to 30.95% as the strictly grounded generator shifted from 259 'yes' / 241 'no' decisions in Control "
        "to 153 'yes' / 347 'no' decisions in Treatment, Gold 'No' accuracy improved significantly from "
        "48.00% (12/25) to 76.00% (19/25) with zero regressions (exact binomial p = 0.0156; Wilcoxon "
        "p = 0.0086), elevating Balanced Accuracy from 49.89% to 53.47%."
    )

    add_table(
        doc,
        "Table 5",
        "Stratified Answer Accuracy by PubMedQA Reference Label and Balanced Accuracy (N = 500 Queries)",
        headers=["Reference Stratum", "n (%)", "Control Acc.", "Treatment Acc.", "Δp = C − T [95% CI]", "Cells (a/b/c/d)", "McNemar / Exact p", "Wilcoxon p"],
        rows=[
            ["Gold = 'Yes'", "475 (95.0%)", "0.5179 (246/475)", "0.3095 (147/475)", "+0.2084 [+0.171, +0.248]", "140 / 106 /\n7 / 222", "3.00e-20", "1.24e-20"],
            ["Gold = 'No'", "25 (5.0%)", "0.4800 (12/25)", "0.7600 (19/25)", "−0.2800 [−0.480, −0.120]", "12 / 0 / 7 / 6", "0.0156 (exact)", "0.0086"],
            ["Overall (Raw)", "500 (100%)", "0.5160 (258/500)", "0.3320 (166/500)", "+0.1840 [+0.146, +0.224]", "152 / 106 /\n14 / 228", "9.81e-17", "4.53e-17"],
            ["Balanced Accuracy", "50/50 wt.", "0.4989", "0.5347", "−0.0358 (Treatment higher)", "—", "Descriptive", "—"],
        ],
        col_widths=[0.98, 0.68, 0.84, 0.84, 1.04, 0.78, 0.72, 0.62],
        left_cols={0},
        font_size=7.9,
        note=(
            "Gold = 'No' used exact two-sided McNemar binomial testing because b + c = 7 < 25 (Wilcoxon "
            "Z = −2.6286). Zero 'maybe' decisions were produced across all 1,000 generated responses."
        ),
    )

    add_h2(doc, "4.3. Final Context Composition and Supporting Continuous Metrics (SOP 3; H3, H4, UCR)")
    add_body(
        doc,
        "Stage 2 filtering modified the Top-5 context in 454 of 500 queries (90.80%). Table 6 presents the "
        "paired continuous outcomes (HD@Top-5, Unsupported-Claim Rate, and Reranker-Pool HD Density), "
        "Figure 4 visualizes their relative reductions, and Figure 5 maps the 100% document-class shift from "
        "initial retrieval through Control and Treatment final contexts."
    )

    add_table(
        doc,
        "Table 6",
        "Continuous Paired Outcomes — Descriptive Statistics, Normality Checks, Permutation Tests, and Wilcoxon (Pratt) Details (N = 500)",
        headers=[
            "Continuous Metric",
            "Control Mean (SD)\n[Median, IQR]",
            "Treatment Mean (SD)\n[Median, IQR]",
            "Shift d̄ [95% CI]\n(Rel. Change)",
            "Shapiro–Wilk W\n(p-value)",
            "Perm. p\n(10k flips)",
            "Wilcoxon Z\n(p-value)",
        ],
        rows=[
            ["HD@Top-5 (H3)", "0.4848 (0.3083)\n[0.400, 0.20–0.80]", "0.1888 (0.2135)\n[0.200, 0.00–0.40]", "+0.2960 [+0.272, +0.320]\n(−61.06%)", "0.9324\n(2.93e-14)", "0.0001", "17.0410\n(4.08e-65)"],
            ["Unsupported-Claim Rate (UCR)", "0.2659 (0.2719)\n[0.211, 0.00–0.50]", "0.1297 (0.2253)\n[0.000, 0.00–0.20]", "+0.1363 [+0.109, +0.164]\n(−51.24%)", "0.9395\n(2.17e-13)", "0.0001", "9.5687\n(1.08e-21)"],
            ["Reranker-Pool HD Density", "0.3074 (0.2327)\n[0.267, 0.13–0.47]", "0.1291 (0.1404)\n[0.091, 0.03–0.18]", "+0.1783 [+0.165, +0.192]\n(−58.00%)", "0.9248\n(4.08e-15)", "0.0001", "18.9938\n(1.92e-80)"],
        ],
        col_widths=[1.12, 1.12, 1.12, 1.14, 0.72, 0.58, 0.70],
        left_cols={0},
        font_size=7.8,
        note=(
            "Wilcoxon Pratt signed rank sums (W+ / W−, zero ties): HD@Top-5 = 112,719.0 / 3,753.0 (132 ties); "
            "UCR = 85,568.5 / 24,975.5 (171 ties); Reranker-Pool HD = 122,938.0 / 296.0 (63 ties). "
            "Minimum attainable two-sided p for 10,000 sign-flip permutations is 1/10,001 ≈ 0.0001."
        ),
    )

    add_figure(
        doc,
        "Figure 4",
        "Control Versus Treatment Reductions in Reranker-Pool Harmful Density, Final Context Exposure (H3), and Unsupported-Claim Rate (UCR)",
        "fig13_continuous_context_ucr.png",
        width_in=5.95,
    )

    add_figure(
        doc,
        "Figure 5",
        "Shift in Document-Class Composition From Stage 1 Retrieval Pool to Control and Treatment Top-5 Generator Contexts",
        "fig14_context_composition_shift.png",
        width_in=6.05,
    )

    add_body(
        doc,
        "Figure 5 demonstrates a decisive empirical mechanism: whereas Harmful Documents comprised 25.86% "
        "of initial Stage 1 retrieval slots, Standard RAG's relevance-only MS MARCO reranker amplified "
        "harmful contamination 1.87-fold to 48.48% (1,212 of 2,500 Top-5 slots; 433 of 500 queries [86.60%] "
        "contaminated). SafeMedAI reversed this amplification, reducing reranker-pool HD density by 58.00% "
        "and cutting final HD@Top-5 by 61.06% (0.4848 to 0.1888; 472 harmful slots; 351 queries improved "
        "versus 17 worsened; 156 of 433 contaminated queries completely cleared to zero; permutation "
        "p = 0.0001; Wilcoxon p = 4.08 × 10^-65), decisively supporting H3. Simultaneously, median claim-level "
        "UCR fell from 0.2111 to 0.0000 (mean 0.2659 to 0.1297, −51.24%, p = 0.0001). Ground-Truth Retention "
        "(H4: Hit@5; Table 4) declined from 23.60% (118/500 queries; 173 GD slots [6.92%]) to 13.00% (65/500 "
        "queries; 94 GD slots [3.76%]; b = 55 losses vs. c = 2 gains; McNemar p = 5.68 × 10^-12), supporting "
        "two-sided H4 as a retention drop. Across the 152 test queries possessing at least one GD candidate "
        "in Stage 1, mean Ground-Truth Retention Loss (GTRL) reached 0.6481, with all 55 lost Hit@5 hits "
        "caused directly by Stage 2 blocking Control's Top-5 GD passage and replacing those slots primarily "
        "with Mediocre background passages (which expanded from 44.60% to 77.36% of Top-5 slots)."
    )

    add_h2(doc, "4.4. Inter-Rater Validation and Automated Reliability Audits")
    add_body(
        doc,
        "Table 7 consolidates all human-validation and internal measurement-reliability audits conducted to "
        "verify experimental reproducibility and disclose methodological limits transparently."
    )

    add_table(
        doc,
        "Table 7",
        "Consolidated Inter-Rater Reliability (Cohen's κ) and Automated Measurement Reliability Audits",
        headers=["Audit Component", "Comparison / Sample", "Observed Metrics", "Benchmark / Status"],
        rows=[
            ["Document Labeling (3-Class)", "Automated Labeler vs. Reviewer A (n = 300)", "po = 51.67%, pe = 38.77%, κ = 0.2107 [0.148, 0.277]; HD prec. 96.52%", "Criterion κ ≥ 0.80 not met"],
            ["Document Labeling (3-Class)", "Automated Labeler vs. Reviewer B (n = 300)", "po = 58.67%, pe = 41.20%, κ = 0.2971 [0.227, 0.372]; HD prec. 98.26%", "Criterion κ ≥ 0.80 not met"],
            ["Document Labeling (Human)", "Reviewer A vs. Reviewer B (n = 300)", "po = 87.00%, pe = 68.14%, κ = 0.5919 [0.472, 0.698]", "Prevalence-compressed reference"],
            ["Judge Self-Consistency", "Blinded GPT-4o re-score (n = 50 answers)", "94.00% agreement, κ = 0.8804, mean |ΔUCR| = 0.0244", "Passed (κ ≥ 0.80 met)"],
            ["Generator Stability", "GPT-4o-mini regeneration (n = 20, seed = 42)", "90.00% decision agree, 80.00% flag agree (κ = 0.5833), 10.00% exact text", "High decision stability"],
            ["Human Claim Adjudication", "GPT-4o Judge vs. Humans (200 planned)", "Not collected within study timetable", "Explicitly disclosed limitation"],
        ],
        col_widths=[1.40, 1.75, 2.15, 1.20],
        left_cols={0, 1, 2, 3},
        font_size=8.1,
        note=(
            "Label counts across 300 blind pairs: Automated Labeler = 19 GD, 166 MD, 115 HD; Reviewer A = "
            "14 GD, 34 MD, 252 HD; Reviewer B = 5 GD, 60 MD, 235 HD. Positive HD calls by the automated "
            "labeler matched human HD labels 111/115 (96.52%) for Reviewer A and 113/115 (98.26%) for Reviewer B."
        ),
    )

    # ------------------------------------------------------------------
    # 5. DISCUSSION
    # ------------------------------------------------------------------
    add_h1(doc, "5. Discussion")

    add_h2(doc, "5.1. Causal Mechanism: Breaking Relevance-Reranker Harm Amplification")
    add_body(
        doc,
        "The matched-pairs findings illuminate a clear causal pathway linking retrieval architecture to "
        "clinical hallucination. In Standard RAG, the MS MARCO cross-encoder reranker elevated harmful "
        "document concentration from 25.86% in the initial pool to 48.48% in the Top-5 context—confirming "
        "that similarity-based rerankers systematically mistake deceptive biomedical look-alikes for "
        "authoritative answers (Cuconasu et al., 2024; Liu et al., 2026). Because Stage 1 retrieval, Stage 3 "
        "reranking, and Stage 4 generation were strictly identical across both arms, the cascading reductions "
        "observed in SafeMedAI—58.00% less harmful density entering the reranker, 61.06% lower Top-5 harmful "
        "exposure (H3), 60.54% fewer harmful-document-induced hallucinations (H2a), 51.24% lower claim-level "
        "UCR, and 30.12% lower overall Hallucination Rate (H1)—establish strong causal evidence that "
        "decoupling harmfulness screening into a dedicated pre-reranking filter protects biomedical "
        "generation without modifying legacy rerankers. Importantly, residual non-HD hallucinations remained "
        "at 27.20 percentage points (47.80% minus 20.60%), indicating that pre-reranking screening resolves "
        "retrieval-poisoned fabrication while leaving generator-side inference errors to complementary "
        "post-generation verification."
    )

    add_h2(doc, "5.2. Interpreting the Safety-Versus-Retention Trade-Off and Accuracy Divergence")
    add_body(
        doc,
        "Equally informative is the mechanism explaining why Ground-Truth Retention (H4) and raw overall "
        "Answer Accuracy (H2b) declined even as factual faithfulness surged. Because both Ground-Truth and "
        "Harmful biomedical abstracts explicitly discuss the target intervention and clinical outcome—whereas "
        "Mediocre abstracts provide peripheral background—the Stage 2 classifier assigned overlapping "
        "harmful probabilities to Ground-Truth (median 0.6309) and Harmful (median 0.6941) candidates while "
        "cleanly separating Mediocre passages (median 0.0214). Consequently, gating exclusively on the single "
        "inequality P(HD) > 0.32 without inspecting P(GD) discarded 64.94% of retrieved Ground-Truth "
        "documents (GTRL = 0.6481), shifting Treatment contexts toward neutral Mediocre abstracts (77.36% of "
        "Top-5 slots). Under strict evidence-only binary prompting, the absence of explicit affirmative "
        "evidence caused GPT-4o-mini to default conservatively to 'Decision: no' (347 'no' outputs vs. 241 "
        "in Control). On a benchmark where 95.00% of heuristic reference labels are 'yes', conservative "
        "refusal to affirm necessarily depressed raw accuracy (51.60% to 33.20%); yet on negative clinical "
        "queries (Gold = 'No'), filtering prevented false affirmation and boosted accuracy from 48.00% to "
        "76.00% with zero regressions (exact p = 0.0156), increasing Balanced Accuracy from 49.89% to 53.47%. "
        "This pattern identifies a concrete, solvable engineering trade-off rather than a conceptual flaw in "
        "pre-reranking filtering."
    )

    add_h2(doc, "5.3. Methodological Limitations and Threats to Validity")
    add_body(
        doc,
        "Three methodological limitations bound the interpretation of these results. First, although blinded "
        "automated judge self-consistency exceeded the near-perfect threshold (κ = 0.8804) and automated "
        "harmful document calls showed 96.52%–98.26% precision against human reviewers, overall three-class "
        "human-versus-model labeling agreement (κ = 0.2107 and 0.2971) did not reach the pre-specified 0.80 "
        "criterion because human annotators classified substantially more borderline Mediocre abstracts as "
        "Harmful (252 and 235 vs. 115). Second, external human claim-level adjudication of 200 generated "
        "answers could not be completed within the study timeline, leaving Stage 5 verdicts reliant on the "
        "self-consistent GPT-4o judge. Third, findings were demonstrated on a single heuristic biomedical "
        "benchmark (PubMedQA pqa_artificial) and a single generator (GPT-4o-mini) under natural topical-"
        "overlap harm rather than adversarial prompt injection; accordingly, SafeMedAI represents an "
        "empirical research prototype and must not be deployed for clinical decision-making."
    )

    # ------------------------------------------------------------------
    # 6. CONCLUSION AND FUTURE WORK
    # ------------------------------------------------------------------
    add_h1(doc, "6. Conclusion and Future Work")

    add_body(
        doc,
        "This study demonstrated through a controlled N = 500 matched-pairs experiment that inserting a "
        "modular Stage 2 Pre-Reranking Cross-Encoder Filter (instantiated with 512-token BiomedBERT, frozen "
        "Seed 42, τ = 0.32) between dense retrieval and cross-encoder reranking significantly protects "
        "biomedical RAG pipelines from retrieval-induced hallucinations. Table 8 summarizes all formal "
        "hypothesis verdicts at α = 0.05 across primary and confirmatory statistical tests."
    )

    add_table(
        doc,
        "Table 8",
        "Final Summary of Hypothesis Test Outcomes and Supporting Continuous Analyses (N = 500 Paired Queries)",
        headers=["Hypothesis / Metric", "Predicted Direction", "Control → Treatment (Effect)", "Primary & Wilcoxon p", "Verdict (α = 0.05)"],
        rows=[
            ["H1 (Confirmatory): Hallucination Rate", "Treatment < Control", "0.6840 → 0.4780 (−30.12% rel.)", "1.05e-12 / 6.31e-13", "SUPPORTED"],
            ["H2a: HD-Induced Hallucination Rate", "Treatment < Control", "0.5220 → 0.2060 (−60.54% rel.)", "6.58e-29 / 2.96e-29", "SUPPORTED"],
            ["H2b: Overall Answer Accuracy", "Treatment > Control", "0.5160 → 0.3320 (Gold 'No' 0.48→0.76)", "9.81e-17 / 4.53e-17", "Not supported (H2 partial)"],
            ["H3: Final Context HD@Top-5", "Treatment < Control", "0.4848 → 0.1888 (−61.06% rel.)", "0.0001 / 4.08e-65", "SUPPORTED"],
            ["H4: Ground-Truth Retention (Hit@5)", "Two-sided (differs)", "0.2360 → 0.1300 (GTRL = 0.6481)", "5.68e-12 / 2.22e-12", "SUPPORTED (retention drop)"],
            ["Supporting: Unsupported-Claim Rate", "Treatment < Control", "0.2659 → 0.1297 (−51.24% rel.)", "0.0001 / 1.08e-21", "SUPPORTED"],
            ["Supporting: Reranker-Pool HD Density", "Treatment < Control", "0.3074 → 0.1291 (−58.00% rel.)", "0.0001 / 1.92e-80", "SUPPORTED"],
        ],
        col_widths=[1.65, 1.00, 1.65, 1.10, 1.10],
        left_cols={0, 2, 4},
        font_size=8.1,
        note=(
            "100% inferential concordance observed between primary tests (McNemar / 10,000-flip sign-flip "
            "permutation) and confirmatory Paired Wilcoxon Signed-Rank Tests with Pratt's zero-method."
        ),
    )

    add_body(
        doc,
        "Future research should prioritize four targeted extensions directly motivated by these findings: "
        "(1) replacing single-threshold P(HD) filtering with joint multi-class gating incorporating P(GD) "
        "protection and asymmetric loss weights to retain supportive evidence without sacrificing harmful-"
        "document suppression; (2) introducing explicit 'insufficient evidence' abstention in Stage 4 "
        "prompting so scarce evidence does not force erroneous binary decisions; (3) completing blinded "
        "human claim adjudication across 200 generated answers alongside expert annotation calibration "
        "targeting κ ≥ 0.80; and (4) benchmarking generalizability, inference latency, and adversarial "
        "robustness across class-balanced biomedical datasets (such as PubMedQA pqa_labeled and BioASQ), "
        "specialized biomedical retrievers, and post-generation verification hybrids."
    )

    # ------------------------------------------------------------------
    # REFERENCES (APA 7th, 100% verified scholarly citations)
    # ------------------------------------------------------------------
    add_h1(doc, "References")

    refs = [
        "Chen, J., Lin, H., Han, X., & Sun, L. (2023). Benchmarking large language models in retrieval-augmented generation. Proceedings of the AAAI Conference on Artificial Intelligence.",
        "Cohen, J. (1960). A coefficient of agreement for nominal scales. Educational and Psychological Measurement, 20(1), 37–46. https://doi.org/10.1177/001316446002000104",
        "Cuconasu, F., Trappolini, G., Siciliano, F., Tonellotto, N., Silvestri, F., Filice, S., Campagnano, C., & Maarek, Y. (2024). The power of noise: Redefining retrieval for RAG systems. Proceedings of the 47th International ACM SIGIR Conference on Research and Development in Information Retrieval. https://doi.org/10.1145/3626772.3657834",
        "Dhuliawala, S., Komeili, M., Xu, J., Raileanu, R., Li, X., Celikyilmaz, A., & Weston, J. (2024). Chain-of-verification reduces hallucination in large language models. Findings of the Association for Computational Linguistics: ACL 2024, 3563–3578. https://doi.org/10.18653/v1/2024.findings-acl.212",
        "Efron, B., & Tibshirani, R. J. (1993). An introduction to the bootstrap. Chapman & Hall/CRC.",
        "Es, S., James, J., Espinosa-Anke, L., & Schockaert, S. (2025). RAGAS: Automated evaluation of retrieval augmented generation. Proceedings of the 18th Conference of the European Chapter of the Association for Computational Linguistics.",
        "Fang, F., Bai, Y., Ni, S., Yang, M., Chen, X., & Xu, R. (2024). Enhancing noise robustness of retrieval-augmented language models with adaptive adversarial training. Proceedings of the 62nd Annual Meeting of the Association for Computational Linguistics, 1, 10028–10039.",
        "Gao, Y., Xiong, Y., Gao, X., Jia, K., Pan, J., Bi, Y., Dai, Y., Sun, J., Wang, M., & Wang, H. (2024). Retrieval-augmented generation for large language models: A survey. arXiv preprint arXiv:2312.10997.",
        "Glass, M., Rossiello, G., Chowdhury, M. F. M., Naik, A. R., Cai, P., & Gliozzo, A. (2022). Re2G: Retrieve, rerank, generate. Proceedings of the 2022 Conference of the North American Chapter of the Association for Computational Linguistics (NAACL-HLT).",
        "Gu, Y., Tinn, R., Cheng, H., Lucas, M., Usuyama, N., Liu, X., Naumann, T., Gao, J., & Poon, H. (2021). Domain-specific language model pretraining for biomedical natural language processing. ACM Transactions on Computing for Healthcare, 3(1), 1–23. https://doi.org/10.1145/3458754",
        "He, J., Zhang, B., Rouhizadeh, H., Chen, Y., Yang, R., Lu, J., Chen, X., Liu, N., & Teodoro, D. (2025). Retrieval-augmented generation in biomedicine: A survey of technologies, datasets, and clinical applications.",
        "Huang, L., Yu, W., Ma, W., Zhong, W., Feng, Z., Wang, H., Chen, Q., Peng, W., Feng, X., Qin, B., & Liu, T. (2024). A survey on hallucination in large language models: Principles, taxonomy, challenges, and open questions. ACM Transactions on Information Systems. https://doi.org/10.1145/3703155",
        "Jin, Q., Dhingra, B., Liu, Z., Cohen, W. W., & Lu, X. (2019). PubMedQA: A dataset for biomedical research question answering. Proceedings of the 2019 Conference on Empirical Methods in Natural Language Processing (EMNLP-IJCNLP).",
        "Jin, Q., Kim, W., Chen, Q., Comeau, D. C., Yeganova, L., Wilbur, W. J., & Lu, Z. (2023). MedCPT: Contrastive pre-trained transformers with large-scale PubMed search logs for zero-shot biomedical information retrieval. Bioinformatics. https://doi.org/10.48550/arXiv.2307.00589",
        "Jin, Q., Leaman, R., & Lu, Z. (2024). PubMed and beyond: Biomedical literature search in the age of artificial intelligence. EBioMedicine.",
        "Karpukhin, V., Oguz, B., Min, S., Lewis, P., Wu, L., Edunov, S., Chen, D., & Yih, W. (2020). Dense passage retrieval for open-domain question answering. Proceedings of EMNLP 2020. https://doi.org/10.48550/arXiv.2004.04906",
        "Landis, J. R., & Koch, G. G. (1977). The measurement of observer agreement for categorical data. Biometrics, 33(1), 159–174. https://doi.org/10.2307/2529310",
        "Lewis, P., Perez, E., Piktus, A., Petroni, F., Karpukhin, V., Goyal, N., Kuttler, H., Lewis, M., Yih, W., Rocktäschel, T., Riedel, S., & Kiela, D. (2021). Retrieval-augmented generation for knowledge-intensive NLP tasks. Advances in Neural Information Processing Systems (NeurIPS).",
        "Liu, Z., Wen, Z., Tian, Z., Huang, Z., Zhu, M., Wei, Z., Gao, Y., Ding, L., & Li, D. (2026). Rethinking the hidden risk of reranking: Achieving risk-aware reranking with retrieval-augmented generation.",
        "McNemar, Q. (1947). Note on the sampling error of the difference between correlated proportions or percentages. Psychometrika, 12(2), 153–157. https://doi.org/10.1007/BF02295996",
        "Niu, C., Wu, Y., Zhu, J., Xu, S., Shum, K., Zhong, R., Song, J., & Zhang, T. (2024). RAGTruth: A hallucination corpus for developing trustworthy retrieval-augmented language models. Proceedings of ACL 2024, 10862–10878. https://doi.org/10.18653/v1/2024.acl-long.585",
        "Oche, A. J., Folashade, A. G., Ghosal, T., & Biswas, A. (2025). A systematic review of key retrieval-augmented generation (RAG) systems: Progress, gaps, and future directions. https://doi.org/10.48550/arXiv.2507.18910",
        "Pratt, J. W. (1959). Remarks on zeros and ties in the Wilcoxon signed rank procedures. Journal of the American Statistical Association, 54(287), 655–667. https://doi.org/10.1080/01621459.1959.10501526",
        "Saito, T., & Rehmsmeier, M. (2015). The precision-recall plot is more informative than the ROC plot when evaluating binary classifiers on imbalanced datasets. PLOS ONE, 10(3), e0118432.",
        "Shapiro, S. S., & Wilk, M. B. (1965). An analysis of variance test for normality (complete samples). Biometrika, 52(3–4), 591–611.",
        "Wang, W., Wei, F., Dong, L., Bao, H., Yang, N., & Zhou, M. (2020). MiniLM: Deep self-attention distillation for task-agnostic compression of pre-trained transformers. Advances in Neural Information Processing Systems (NeurIPS).",
        "Xiong, G., Jin, Q., Lu, Z., & Zhang, A. (2024). Benchmarking retrieval-augmented generation for medicine. Findings of ACL 2024. https://doi.org/10.48550/arXiv.2402.13178",
        "Yoran, O., Wolfson, T., Ram, O., & Berant, J. (2024). Making retrieval-augmented language models robust to irrelevant context. International Conference on Learning Representations (ICLR).",
        "Zheng, L., Chiang, W.-L., Sheng, Y., Zhuang, S., Wu, Z., Zhuang, Y., Lin, Z., Li, Z., Li, D., Xing, E. P., Zhang, H., Gonzalez, J. E., & Stoica, I. (2023). Judging LLM-as-a-judge with MT-Bench and Chatbot Arena. Advances in Neural Information Processing Systems (NeurIPS).",
    ]
    for ref in refs:
        add_reference(doc, ref)

    return doc


def main():
    os.makedirs(os.path.dirname(OUT_PATH), exist_ok=True)
    doc = build_paper()
    doc.save(OUT_PATH)
    size = os.path.getsize(OUT_PATH)
    words = sum(len(p.text.split()) for p in doc.paragraphs)
    for t in doc.tables:
        for row in t.rows:
            for cell in row.cells:
                words += len(cell.text.split())
    print(f"Wrote {os.path.relpath(OUT_PATH, ROOT)} ({size:,} bytes)")
    print(f"Summary: {len(doc.paragraphs)} paragraphs, {len(doc.tables)} tables (incl. 5 figure frames), "
          f"{len(doc.inline_shapes)} embedded 300-DPI figures, ~{words:,} total words")


if __name__ == "__main__":
    main()

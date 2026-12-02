"""Generates documents/WORD/Research_Presentation_Script.docx —
the upgraded, defense-ready 7-section / 18-slide Presentation Content and
Speaking Script synchronized word-for-word with presentation_content_data.py
and SafeMedAI Chapters 1-5.
"""

import os
import re
import sys
import docx
from docx.enum.table import WD_ALIGN_VERTICAL, WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement, parse_xml
from docx.oxml.ns import nsdecls, qn
from docx.shared import Inches, Pt, RGBColor

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "scripts"))

from presentation_content_data import (
    AUDIT_FINDINGS,
    OUTLINE_ROWS,
    PLAIN_GLOSSARY,
    PRESENTATION_META,
    SLIDES,
)

OUT_PATH = os.path.join(ROOT, "documents", "WORD", "Research_Presentation_Script.docx")
FONT_NAME = "Arial"
NAVY = RGBColor(0x1B, 0x36, 0x5D)
TEAL = RGBColor(0x1B, 0x6B, 0x6B)
BLACK = RGBColor(0x11, 0x11, 0x11)
MUTED = RGBColor(0x44, 0x44, 0x44)
_SUP_RE = re.compile(r"10\^(-\d+)")


def _add_page_num(footer):
    p = footer.paragraphs[0]
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.line_spacing = 1.0
    r = p.add_run()
    r.font.name = FONT_NAME
    r.font.size = Pt(10)
    r.font.color.rgb = MUTED
    for xml in (
        r'<w:fldChar %s w:fldCharType="begin"/>' % nsdecls("w"),
        r'<w:instrText %s xml:space="preserve"> PAGE </w:instrText>' % nsdecls("w"),
        r'<w:fldChar %s w:fldCharType="separate"/>' % nsdecls("w"),
        r'<w:fldChar %s w:fldCharType="end"/>' % nsdecls("w"),
    ):
        r._r.append(parse_xml(xml))


def _add_runs(p, text: str, size: float = 10.5, bold: bool = False, italic: bool = False, color=BLACK):
    pos = 0
    for m in _SUP_RE.finditer(text):
        if m.start() > pos:
            r = p.add_run(text[pos:m.start()])
            r.font.name = FONT_NAME
            r.font.size = Pt(size)
            r.bold = bold
            r.italic = italic
            r.font.color.rgb = color
        rb = p.add_run("10")
        rb.font.name = FONT_NAME
        rb.font.size = Pt(size)
        rb.bold = bold
        rb.italic = italic
        rb.font.color.rgb = color
        rs = p.add_run(m.group(1).replace("-", "\u2212"))
        rs.font.name = FONT_NAME
        rs.font.size = Pt(size)
        rs.bold = bold
        rs.italic = italic
        rs.font.superscript = True
        rs.font.color.rgb = color
        pos = m.end()
    if pos < len(text):
        r = p.add_run(text[pos:])
        r.font.name = FONT_NAME
        r.font.size = Pt(size)
        r.bold = bold
        r.italic = italic
        r.font.color.rgb = color


def _set_cell_margins(cell, top=75, bottom=75, left=95, right=95):
    tcPr = cell._tc.get_or_add_tcPr()
    tcMar = OxmlElement("w:tcMar")
    for side, val in (("top", top), ("bottom", bottom), ("left", left), ("right", right)):
        n = OxmlElement(f"w:{side}")
        n.set(qn("w:w"), str(val))
        n.set(qn("w:type"), "dxa")
        tcMar.append(n)
    tcPr.append(tcMar)


def _set_borders(table, color="B8C4D0", sz="4"):
    table._tbl.tblPr.append(parse_xml(
        f'<w:tblBorders {nsdecls("w")}>'
        f'<w:top w:val="single" w:sz="{sz}" w:space="0" w:color="{color}"/>'
        f'<w:bottom w:val="single" w:sz="{sz}" w:space="0" w:color="{color}"/>'
        f'<w:left w:val="single" w:sz="{sz}" w:space="0" w:color="{color}"/>'
        f'<w:right w:val="single" w:sz="{sz}" w:space="0" w:color="{color}"/>'
        f'<w:insideH w:val="single" w:sz="{sz}" w:space="0" w:color="{color}"/>'
        f'<w:insideV w:val="single" w:sz="{sz}" w:space="0" w:color="{color}"/>'
        f'</w:tblBorders>'
    ))


def add_h1(doc, text: str):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.LEFT
    p.paragraph_format.space_before = Pt(14)
    p.paragraph_format.space_after = Pt(5)
    p.paragraph_format.line_spacing = 1.25
    p.paragraph_format.keep_with_next = True
    r = p.add_run(text)
    r.bold = True
    r.font.name = FONT_NAME
    r.font.size = Pt(12.5)
    r.font.color.rgb = NAVY
    pPr = p._p.get_or_add_pPr()
    pPr.append(parse_xml(f'<w:pBdr {nsdecls("w")}><w:bottom w:val="single" w:sz="6" w:space="3" w:color="1B365D"/></w:pBdr>'))
    return p


def add_body(doc, text: str, space_after: float = 6):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    p.paragraph_format.line_spacing = 1.4
    p.paragraph_format.space_before = Pt(0)
    p.paragraph_format.space_after = Pt(space_after)
    _add_runs(p, text, size=10.5)
    return p


def add_simple_table(doc, headers, rows, widths, font_size=8.8):
    tbl = doc.add_table(rows=1 + len(rows), cols=len(headers))
    tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
    tbl.autofit = False
    _set_borders(tbl)
    hdr = tbl.rows[0]
    trPr = hdr._tr.get_or_add_trPr()
    trPr.append(OxmlElement("w:tblHeader"))
    trPr.append(OxmlElement("w:cantSplit"))
    for i, h in enumerate(headers):
        c = hdr.cells[i]
        c.width = Inches(widths[i])
        c.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
        c._tc.get_or_add_tcPr().append(parse_xml(f'<w:shd {nsdecls("w")} w:fill="1B365D"/>'))
        _set_cell_margins(c, top=75, bottom=75, left=75, right=75)
        p = c.paragraphs[0]
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.paragraph_format.line_spacing = 1.12
        p.paragraph_format.space_after = Pt(0)
        p.paragraph_format.keep_with_next = True
        r = p.add_run(h)
        r.bold = True
        r.font.name = FONT_NAME
        r.font.size = Pt(font_size)
        r.font.color.rgb = RGBColor(0xFF, 0xFF, 0xFF)

    for r_idx, row_vals in enumerate(rows):
        row = tbl.rows[r_idx + 1]
        row._tr.get_or_add_trPr().append(OxmlElement("w:cantSplit"))
        fill = "F4F7FA" if r_idx % 2 == 1 else "FFFFFF"
        for i, val in enumerate(row_vals):
            c = row.cells[i]
            c.width = Inches(widths[i])
            c.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
            if fill != "FFFFFF":
                c._tc.get_or_add_tcPr().append(parse_xml(f'<w:shd {nsdecls("w")} w:fill="{fill}"/>'))
            _set_cell_margins(c, top=65, bottom=65, left=75, right=75)
            p = c.paragraphs[0]
            p.alignment = WD_ALIGN_PARAGRAPH.LEFT
            p.paragraph_format.line_spacing = 1.15
            p.paragraph_format.space_after = Pt(0)
            _add_runs(p, str(val), size=font_size, bold=(i == 0))

    sp = doc.add_paragraph()
    sp.paragraph_format.line_spacing = 1.0
    sp.paragraph_format.space_after = Pt(6)


def add_slide_block(doc, s: dict):
    # Shaded slide banner header
    banner = doc.add_table(rows=1, cols=1)
    banner.alignment = WD_TABLE_ALIGNMENT.CENTER
    banner.autofit = False
    _set_borders(banner, color="1B365D", sz="6")
    cell = banner.rows[0].cells[0]
    cell.width = Inches(6.5)
    cell._tc.get_or_add_tcPr().append(parse_xml(f'<w:shd {nsdecls("w")} w:fill="1B365D"/>'))
    _set_cell_margins(cell, top=80, bottom=80, left=110, right=110)
    banner.rows[0]._tr.get_or_add_trPr().append(OxmlElement("w:cantSplit"))

    p1 = cell.paragraphs[0]
    p1.paragraph_format.line_spacing = 1.15
    p1.paragraph_format.space_after = Pt(2)
    p1.paragraph_format.keep_with_next = True
    r_eyebrow = p1.add_run(f"SLIDE {s['num']} OF {len(SLIDES)}   |   {s['section']}   |   {s['presenter']}   |   Target: {s['duration']}")
    r_eyebrow.bold = True
    r_eyebrow.font.name = FONT_NAME
    r_eyebrow.font.size = Pt(8.5)
    r_eyebrow.font.color.rgb = RGBColor(0xC8, 0xDF, 0xF5)

    p2 = cell.add_paragraph()
    p2.paragraph_format.line_spacing = 1.15
    p2.paragraph_format.space_after = Pt(0)
    p2.paragraph_format.keep_with_next = True
    r_t = p2.add_run(f"Slide Title: {s['title']}")
    r_t.bold = True
    r_t.font.name = FONT_NAME
    r_t.font.size = Pt(11.0)
    r_t.font.color.rgb = RGBColor(0xFF, 0xFF, 0xFF)

    # Structured 3-row card: Slide Content / Presentation Script / Important Emphasis
    body_tbl = doc.add_table(rows=3, cols=1)
    body_tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
    body_tbl.autofit = False
    _set_borders(body_tbl, color="C5D0DC", sz="4")

    # Row 1: Slide Content
    c1 = body_tbl.rows[0].cells[0]
    c1.width = Inches(6.5)
    c1._tc.get_or_add_tcPr().append(parse_xml(f'<w:shd {nsdecls("w")} w:fill="F8FAFC"/>'))
    _set_cell_margins(c1, top=80, bottom=80, left=110, right=110)
    body_tbl.rows[0]._tr.get_or_add_trPr().append(OxmlElement("w:cantSplit"))

    p_sc = c1.paragraphs[0]
    p_sc.paragraph_format.line_spacing = 1.2
    p_sc.paragraph_format.space_after = Pt(3)
    r_lbl = p_sc.add_run("SLIDE CONTENT (ON-SCREEN VISUAL POINTS)")
    r_lbl.bold = True
    r_lbl.font.name = FONT_NAME
    r_lbl.font.size = Pt(8.8)
    r_lbl.font.color.rgb = NAVY

    if s.get("figure"):
        p_fig = c1.add_paragraph()
        p_fig.paragraph_format.line_spacing = 1.2
        p_fig.paragraph_format.space_after = Pt(3)
        r_fl = p_fig.add_run("Embedded Visual: ")
        r_fl.bold = True
        r_fl.italic = True
        r_fl.font.name = FONT_NAME
        r_fl.font.size = Pt(9.2)
        r_fl.font.color.rgb = TEAL
        r_fn = p_fig.add_run(f"300-DPI Thesis Chart ({s['figure']})")
        r_fn.italic = True
        r_fn.font.name = FONT_NAME
        r_fn.font.size = Pt(9.2)
        r_fn.font.color.rgb = TEAL

    for pt in s["visual_points"]:
        pb = c1.add_paragraph()
        pb.alignment = WD_ALIGN_PARAGRAPH.LEFT
        pb.paragraph_format.left_indent = Inches(0.22)
        pb.paragraph_format.first_line_indent = Inches(-0.14)
        pb.paragraph_format.line_spacing = 1.2
        pb.paragraph_format.space_after = Pt(2)
        r_dot = pb.add_run("• ")
        r_dot.bold = True
        r_dot.font.name = FONT_NAME
        r_dot.font.size = Pt(9.5)
        r_dot.font.color.rgb = NAVY
        _add_runs(pb, pt, size=9.5)

    # Row 2: Verbatim Presentation Script
    c2 = body_tbl.rows[1].cells[0]
    c2.width = Inches(6.5)
    _set_cell_margins(c2, top=85, bottom=85, left=110, right=110)
    body_tbl.rows[1]._tr.get_or_add_trPr().append(OxmlElement("w:cantSplit"))

    p_sp_lbl = c2.paragraphs[0]
    p_sp_lbl.paragraph_format.line_spacing = 1.2
    p_sp_lbl.paragraph_format.space_after = Pt(4)
    r_sp = p_sp_lbl.add_run("PRESENTATION SCRIPT (VERBATIM SPOKEN GUIDE)")
    r_sp.bold = True
    r_sp.font.name = FONT_NAME
    r_sp.font.size = Pt(8.8)
    r_sp.font.color.rgb = NAVY

    p_sp = c2.add_paragraph()
    p_sp.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    p_sp.paragraph_format.line_spacing = 1.4
    p_sp.paragraph_format.space_after = Pt(0)
    _add_runs(p_sp, f"\"{s['script']}\"", size=10.2)

    # Row 3: Important Panel Emphasis
    c3 = body_tbl.rows[2].cells[0]
    c3.width = Inches(6.5)
    c3._tc.get_or_add_tcPr().append(parse_xml(f'<w:shd {nsdecls("w")} w:fill="EEF6F6"/>'))
    _set_cell_margins(c3, top=75, bottom=75, left=110, right=110)
    body_tbl.rows[2]._tr.get_or_add_trPr().append(OxmlElement("w:cantSplit"))

    p_em = c3.paragraphs[0]
    p_em.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    p_em.paragraph_format.line_spacing = 1.3
    p_em.paragraph_format.space_after = Pt(0)
    r_el = p_em.add_run("IMPORTANT PANEL EMPHASIS: ")
    r_el.bold = True
    r_el.font.name = FONT_NAME
    r_el.font.size = Pt(9.2)
    r_el.font.color.rgb = TEAL
    _add_runs(p_em, s["emphasis"], size=9.5)

    sp = doc.add_paragraph()
    sp.paragraph_format.line_spacing = 1.0
    sp.paragraph_format.space_after = Pt(10)


def build_presentation_script() -> str:
    doc = docx.Document()
    for sec in doc.sections:
        sec.page_width = Inches(8.5)
        sec.page_height = Inches(11.0)
        sec.left_margin = Inches(1.0)
        sec.right_margin = Inches(1.0)
        sec.top_margin = Inches(0.9)
        sec.bottom_margin = Inches(0.9)
        _add_page_num(sec.footer)

    # Cover banner
    p_top = doc.add_paragraph()
    p_top.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_top.paragraph_format.space_before = Pt(6)
    p_top.paragraph_format.space_after = Pt(6)
    r_top = p_top.add_run("THESIS DEFENSE PRESENTATION GUIDE & SLIDE-BY-SLIDE SPEAKING SCRIPT")
    r_top.bold = True
    r_top.font.name = FONT_NAME
    r_top.font.size = Pt(10)
    r_top.font.color.rgb = TEAL

    p_t = doc.add_paragraph()
    p_t.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_t.paragraph_format.line_spacing = 1.25
    p_t.paragraph_format.space_after = Pt(6)
    r_t = p_t.add_run(PRESENTATION_META["title"])
    r_t.bold = True
    r_t.font.name = FONT_NAME
    r_t.font.size = Pt(14)
    r_t.font.color.rgb = NAVY

    p_a = doc.add_paragraph()
    p_a.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_a.paragraph_format.line_spacing = 1.25
    p_a.paragraph_format.space_after = Pt(4)
    r_a = p_a.add_run("Group 7: " + "  |  ".join(PRESENTATION_META["authors"]))
    r_a.bold = True
    r_a.font.name = FONT_NAME
    r_a.font.size = Pt(10)
    r_a.font.color.rgb = BLACK

    p_aff = doc.add_paragraph()
    p_aff.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_aff.paragraph_format.line_spacing = 1.2
    p_aff.paragraph_format.space_after = Pt(10)
    r_aff = p_aff.add_run(
        "BS in Computer Science — College of Computer and Information Sciences, Polytechnic University of the Philippines\n"
        f"Synchronized 1-to-1 With SafeMedAI_Thesis_Defense_Presentation.pptx & Finalized Chapters 1–5 ({PRESENTATION_META['target_duration']})"
    )
    r_aff.italic = True
    r_aff.font.name = FONT_NAME
    r_aff.font.size = Pt(9.2)
    r_aff.font.color.rgb = MUTED

    # Part 1: Evaluation of Previous Draft
    add_h1(doc, "Part 1: Evaluation of Previous Presentation Draft & Improvements Made")
    add_body(
        doc,
        "A rigorous pre-defense review of the earlier 6-section presentation draft concluded that while its "
        "core experimental figures were accurate, it required substantial restructuring and refinement before "
        "an actual thesis defense. Five concrete weaknesses were diagnosed and resolved across this finalized "
        "18-slide script and companion PowerPoint slide deck:"
    )
    add_simple_table(
        doc,
        ["Diagnosed Gap in Previous Draft", "Improvement Implemented in Finalized Defense Presentation"],
        [[k, v] for k, v in AUDIT_FINDINGS],
        widths=[2.05, 4.45],
        font_size=8.8,
    )

    # Part 2: Improved 7-Section / 18-Slide Outline
    add_h1(doc, "Part 2: Improved 7-Section Defense Outline & 4-Presenter Pacing Plan")
    add_body(
        doc,
        "The improved architecture organizes the defense into seven purposeful sections spanning 18 focused "
        "slides (~15.5 minutes at ~130 words per minute), eliminating repetitive objectives/SOP overlap, "
        "foregrounding Control-versus-Treatment parity, separating Context Purity from Answer Reliability, "
        "and dedicating an explicit slide to Reliability Audits and Limitations before Conclusions:"
    )
    add_simple_table(
        doc,
        ["Defense Section", "Suggested Presenter", "Slides", "Time", "Core Takeaway for Panelists"],
        OUTLINE_ROWS,
        widths=[1.45, 1.15, 0.72, 0.58, 2.60],
        font_size=8.5,
    )

    # Part 3: Slide-by-Slide Content & Verbatim Speaking Script
    doc.add_page_break()
    add_h1(doc, "Part 3: Complete Slide-by-Slide Content, Speaking Script & Panel Emphasis (Slides 1–18)")
    add_body(
        doc,
        "Each slide block below provides (1) the exact Slide Title, (2) concise on-screen visual points "
        "matching SafeMedAI_Thesis_Defense_Presentation.pptx, (3) the verbatim spoken script written in "
        "clear, natural academic English understandable to non-programming panelists, and (4) the core "
        "takeaway to emphasize during delivery. All spoken scripts are also embedded directly inside "
        "PowerPoint Presenter View speaker notes."
    )
    for s in SLIDES:
        add_slide_block(doc, s)

    # Part 4: Plain-English Statistical & Technical Glossary
    doc.add_page_break()
    add_h1(doc, "Part 4: Plain-English Technical & Statistical Quick Reference for Presenters")
    add_body(
        doc,
        "Use the concise explanations below if a panelist without a computer science or biostatistics "
        "background asks for clarification on any model, metric, or statistical test during the defense:"
    )
    add_simple_table(
        doc,
        ["Concept / Term", "Plain-English Explanation for Defense Panelists"],
        [[k, v] for k, v in PLAIN_GLOSSARY],
        widths=[1.85, 4.65],
        font_size=9.0,
    )

    os.makedirs(os.path.dirname(OUT_PATH), exist_ok=True)
    doc.save(OUT_PATH)
    return OUT_PATH


def main():
    out = build_presentation_script()
    d = docx.Document(out)
    words = sum(len(p.text.split()) for p in d.paragraphs)
    for t in d.tables:
        for row in t.rows:
            for c in row.cells:
                words += len(c.text.split())
    print(f"Wrote {os.path.relpath(out, ROOT)} ({os.path.getsize(out):,} bytes, ~{words:,} words, {len(SLIDES)} slides)")


if __name__ == "__main__":
    main()

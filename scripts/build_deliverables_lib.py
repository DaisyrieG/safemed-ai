"""Shared APA-styled Word (.docx) document builder for SafeMedAI final deliverables."""

import os
import re
from typing import List, Optional, Sequence

from docx import Document
from docx.enum.table import WD_ALIGN_VERTICAL, WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement, parse_xml
from docx.oxml.ns import nsdecls, qn
from docx.shared import Inches, Pt, RGBColor

NAVY = RGBColor(0x1B, 0x36, 0x5D)
SLATE = RGBColor(0x2B, 0x54, 0x7E)
CHARCOAL = RGBColor(0x22, 0x22, 0x22)
MUTED = RGBColor(0x55, 0x5E, 0x6B)
WHITE = RGBColor(0xFF, 0xFF, 0xFF)
HEX_NAVY = "1B365D"
HEX_ZEBRA = "F4F7FA"
HEX_CALLOUT = "EEF4FA"
HEX_WARN = "FEF7E0"
HEX_WARN_BORDER = "B45309"
HEX_BORDER = "CBD5E1"

AUTHORS = [
    "Biso, Erika P.",
    "Busilacan, Althea May T.",
    "Gente, Daisyrie I.",
    "Samson, Christelle Joy A.",
]
THESIS_TITLE = (
    "SafeMedAI: Reducing Harmful Document Exposure in Biomedical RAG "
    "Using a Pre-Reranking Cross-Encoder Filter"
)
INSTITUTION = "Polytechnic University of the Philippines — College of Computer and Information Sciences"
DEGREE_LINE = "Bachelor of Science in Computer Science (Group 7)"
DATE_STR = "December 2, 2026"

_INLINE_RE = re.compile(r"(\*\*[^*]+\*\*|\*[^*]+\*|`[^`]+`)")


def set_cell_shading(cell, fill_hex: str) -> None:
    tcPr = cell._tc.get_or_add_tcPr()
    shd = parse_xml(f'<w:shd {nsdecls("w")} w:fill="{fill_hex}"/>')
    tcPr.append(shd)


def set_cell_margins(cell, top=80, bottom=80, left=110, right=110) -> None:
    tcPr = cell._tc.get_or_add_tcPr()
    tcMar = OxmlElement("w:tcMar")
    for side, val in (("top", top), ("bottom", bottom), ("left", left), ("right", right)):
        node = OxmlElement(f"w:{side}")
        node.set(qn("w:w"), str(val))
        node.set(qn("w:type"), "dxa")
        tcMar.append(node)
    tcPr.append(tcMar)


def set_table_borders(table, border_hex: str = HEX_BORDER) -> None:
    tblPr = table._tbl.tblPr
    borders = parse_xml(
        f'<w:tblBorders {nsdecls("w")}>'
        f'<w:top w:val="single" w:sz="8" w:space="0" w:color="{HEX_NAVY}"/>'
        f'<w:bottom w:val="single" w:sz="8" w:space="0" w:color="{HEX_NAVY}"/>'
        f'<w:insideH w:val="single" w:sz="4" w:space="0" w:color="{border_hex}"/>'
        f'<w:left w:val="none"/><w:right w:val="none"/><w:insideV w:val="none"/>'
        f"</w:tblBorders>"
    )
    tblPr.append(borders)


def _add_page_number(run) -> None:
    fldChar1 = parse_xml(r'<w:fldChar %s w:fldCharType="begin"/>' % nsdecls("w"))
    instrText = parse_xml(r'<w:instrText %s xml:space="preserve"> PAGE </w:instrText>' % nsdecls("w"))
    fldChar2 = parse_xml(r'<w:fldChar %s w:fldCharType="separate"/>' % nsdecls("w"))
    fldChar3 = parse_xml(r'<w:fldChar %s w:fldCharType="end"/>' % nsdecls("w"))
    run._r.append(fldChar1)
    run._r.append(instrText)
    run._r.append(fldChar2)
    run._r.append(fldChar3)


def new_document(running_header: str) -> Document:
    doc = Document()
    for sec in doc.sections:
        sec.page_width = Inches(8.5)
        sec.page_height = Inches(11.0)
        sec.top_margin = Inches(1.0)
        sec.bottom_margin = Inches(1.0)
        sec.left_margin = Inches(1.0)
        sec.right_margin = Inches(1.0)
        sec.different_first_page_header_footer = True

        hdr = sec.header.paragraphs[0]
        hdr.alignment = WD_ALIGN_PARAGRAPH.RIGHT
        r = hdr.add_run(running_header)
        r.font.name = "Calibri"
        r.font.size = Pt(9)
        r.font.color.rgb = MUTED

        ftr = sec.footer.paragraphs[0]
        ftr.alignment = WD_ALIGN_PARAGRAPH.CENTER
        r1 = ftr.add_run("SafeMedAI — Group 7 (PUP CCIS)   |   Page ")
        r1.font.name = "Calibri"
        r1.font.size = Pt(9)
        r1.font.color.rgb = MUTED
        r2 = ftr.add_run()
        r2.font.name = "Calibri"
        r2.font.size = Pt(9)
        r2.font.color.rgb = MUTED
        _add_page_number(r2)

    normal = doc.styles["Normal"]
    normal.font.name = "Calibri"
    normal.font.size = Pt(11)
    normal.font.color.rgb = CHARCOAL
    normal.paragraph_format.line_spacing = 1.15
    normal.paragraph_format.space_after = Pt(6)
    normal.paragraph_format.space_before = Pt(0)
    return doc


def add_inline_formatted(paragraph, text: str, base_size: float = 11.0,
                         base_color: RGBColor = CHARCOAL, base_bold: bool = False,
                         base_italic: bool = False) -> None:
    pos = 0
    for m in _INLINE_RE.finditer(text):
        if m.start() > pos:
            r = paragraph.add_run(text[pos : m.start()])
            r.font.name = "Calibri"
            r.font.size = Pt(base_size)
            r.font.color.rgb = base_color
            r.bold = base_bold
            r.italic = base_italic
        tok = m.group(0)
        if tok.startswith("**"):
            r = paragraph.add_run(tok[2:-2])
            r.font.name = "Calibri"
            r.font.size = Pt(base_size)
            r.font.color.rgb = base_color
            r.bold = True
            r.italic = base_italic
        elif tok.startswith("*"):
            r = paragraph.add_run(tok[1:-1])
            r.font.name = "Calibri"
            r.font.size = Pt(base_size)
            r.font.color.rgb = base_color
            r.bold = base_bold
            r.italic = True
        else:
            r = paragraph.add_run(tok[1:-1])
            r.font.name = "Consolas"
            r.font.size = Pt(max(8.5, base_size - 1.0))
            r.font.color.rgb = SLATE
            r.bold = base_bold
        pos = m.end()
    if pos < len(text):
        r = paragraph.add_run(text[pos:])
        r.font.name = "Calibri"
        r.font.size = Pt(base_size)
        r.font.color.rgb = base_color
        r.bold = base_bold
        r.italic = base_italic


def add_title_page(doc: Document, doc_label: str, subtitle: str, status_note: str,
                   extra_meta: Optional[List[str]] = None) -> None:
    for _ in range(3):
        doc.add_paragraph()

    p_inst = doc.add_paragraph()
    p_inst.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r = p_inst.add_run(INSTITUTION.upper())
    r.font.name = "Calibri"
    r.font.size = Pt(10.5)
    r.font.bold = True
    r.font.color.rgb = SLATE

    p_deg = doc.add_paragraph()
    p_deg.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_deg.paragraph_format.space_after = Pt(24)
    r = p_deg.add_run(DEGREE_LINE)
    r.font.name = "Calibri"
    r.font.size = Pt(10.5)
    r.font.color.rgb = MUTED

    p_lbl = doc.add_paragraph()
    p_lbl.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_lbl.paragraph_format.space_after = Pt(8)
    r = p_lbl.add_run(doc_label.upper())
    r.font.name = "Calibri"
    r.font.size = Pt(12)
    r.font.bold = True
    r.font.color.rgb = SLATE

    p_title = doc.add_paragraph()
    p_title.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_title.paragraph_format.space_after = Pt(10)
    r = p_title.add_run(THESIS_TITLE)
    r.font.name = "Calibri"
    r.font.size = Pt(19)
    r.font.bold = True
    r.font.color.rgb = NAVY

    if subtitle:
        p_sub = doc.add_paragraph()
        p_sub.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p_sub.paragraph_format.space_after = Pt(28)
        r = p_sub.add_run(subtitle)
        r.font.name = "Calibri"
        r.font.size = Pt(12)
        r.font.italic = True
        r.font.color.rgb = MUTED

    p_by = doc.add_paragraph()
    p_by.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_by.paragraph_format.space_after = Pt(6)
    r = p_by.add_run("Researchers")
    r.font.name = "Calibri"
    r.font.size = Pt(10.5)
    r.font.bold = True
    r.font.color.rgb = NAVY

    for author in AUTHORS:
        pa = doc.add_paragraph()
        pa.alignment = WD_ALIGN_PARAGRAPH.CENTER
        pa.paragraph_format.space_after = Pt(2)
        r = pa.add_run(author)
        r.font.name = "Calibri"
        r.font.size = Pt(11)
        r.font.color.rgb = CHARCOAL

    p_date = doc.add_paragraph()
    p_date.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_date.paragraph_format.space_before = Pt(20)
    p_date.paragraph_format.space_after = Pt(22)
    r = p_date.add_run(DATE_STR)
    r.font.name = "Calibri"
    r.font.size = Pt(11)
    r.font.bold = True
    r.font.color.rgb = SLATE

    add_callout(doc, "Document Status & Verification Note", status_note, warn=("pending" in status_note.lower() or "revision" in status_note.lower()))
    if extra_meta:
        for line in extra_meta:
            pm = doc.add_paragraph()
            pm.alignment = WD_ALIGN_PARAGRAPH.CENTER
            pm.paragraph_format.space_after = Pt(2)
            add_inline_formatted(pm, line, base_size=9.5, base_color=MUTED)
    doc.add_page_break()


def add_h1(doc: Document, text: str) -> None:
    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(14)
    p.paragraph_format.space_after = Pt(6)
    p.paragraph_format.keep_with_next = True
    pPr = p._p.get_or_add_pPr()
    pBdr = parse_xml(f'<w:pBdr {nsdecls("w")}><w:bottom w:val="single" w:sz="8" w:space="3" w:color="{HEX_NAVY}"/></w:pBdr>')
    pPr.append(pBdr)
    r = p.add_run(text)
    r.font.name = "Calibri"
    r.font.size = Pt(15)
    r.font.bold = True
    r.font.color.rgb = NAVY


def add_h2(doc: Document, text: str) -> None:
    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(12)
    p.paragraph_format.space_after = Pt(4)
    p.paragraph_format.keep_with_next = True
    r = p.add_run(text)
    r.font.name = "Calibri"
    r.font.size = Pt(12.5)
    r.font.bold = True
    r.font.color.rgb = SLATE


def add_h3(doc: Document, text: str) -> None:
    p = doc.add_paragraph()
    p.paragraph_format.space_before = Pt(9)
    p.paragraph_format.space_after = Pt(3)
    p.paragraph_format.keep_with_next = True
    r = p.add_run(text)
    r.font.name = "Calibri"
    r.font.size = Pt(11.2)
    r.font.bold = True
    r.font.color.rgb = CHARCOAL


def add_body(doc: Document, text: str, space_after: float = 6.0, italic: bool = False) -> None:
    p = doc.add_paragraph()
    p.paragraph_format.space_after = Pt(space_after)
    add_inline_formatted(p, text, base_size=11.0, base_color=CHARCOAL, base_italic=italic)


def add_bullet(doc: Document, text: str, level: int = 0) -> None:
    p = doc.add_paragraph(style="List Bullet")
    p.paragraph_format.left_indent = Inches(0.32 + 0.22 * level)
    p.paragraph_format.space_after = Pt(3.5)
    add_inline_formatted(p, text, base_size=10.8, base_color=CHARCOAL)


def add_numbered(doc: Document, num_label: str, text: str) -> None:
    p = doc.add_paragraph()
    p.paragraph_format.left_indent = Inches(0.32)
    p.paragraph_format.first_line_indent = Inches(-0.24)
    p.paragraph_format.space_after = Pt(4)
    r = p.add_run(f"{num_label} ")
    r.font.name = "Calibri"
    r.font.size = Pt(10.8)
    r.font.bold = True
    r.font.color.rgb = NAVY
    add_inline_formatted(p, text, base_size=10.8, base_color=CHARCOAL)


def add_callout(doc: Document, title: str, body: str, warn: bool = False) -> None:
    tbl = doc.add_table(rows=1, cols=1)
    tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
    cell = tbl.cell(0, 0)
    fill = HEX_WARN if warn else HEX_CALLOUT
    bdr_color = HEX_WARN_BORDER if warn else HEX_NAVY
    set_cell_shading(cell, fill)
    set_cell_margins(cell, top=100, bottom=100, left=160, right=140)
    tcPr = cell._tc.get_or_add_tcPr()
    tcPr.append(
        parse_xml(
            f'<w:tcBorders {nsdecls("w")}>'
            f'<w:left w:val="single" w:sz="20" w:space="0" w:color="{bdr_color}"/>'
            f'<w:top w:val="none"/><w:right w:val="none"/><w:bottom w:val="none"/>'
            f"</w:tcBorders>"
        )
    )
    p = cell.paragraphs[0]
    p.paragraph_format.space_after = Pt(3)
    rt = p.add_run(title)
    rt.font.name = "Calibri"
    rt.font.size = Pt(10.5)
    rt.font.bold = True
    rt.font.color.rgb = RGBColor(0x92, 0x40, 0x0E) if warn else NAVY

    p2 = cell.add_paragraph()
    p2.paragraph_format.space_after = Pt(0)
    add_inline_formatted(p2, body, base_size=10.0, base_color=CHARCOAL)

    spacer = doc.add_paragraph()
    spacer.paragraph_format.space_after = Pt(4)


def add_table(doc: Document, headers: Sequence[str], rows: Sequence[Sequence[str]],
              caption: Optional[str] = None, note: Optional[str] = None,
              font_size: float = 9.0) -> None:
    if caption:
        pc = doc.add_paragraph()
        pc.paragraph_format.space_before = Pt(8)
        pc.paragraph_format.space_after = Pt(4)
        pc.paragraph_format.keep_with_next = True
        add_inline_formatted(pc, caption, base_size=10.2, base_color=NAVY, base_bold=True)

    ncols = len(headers)
    tbl = doc.add_table(rows=1 + len(rows), cols=ncols)
    tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
    set_table_borders(tbl)

    # Header row
    hdr_row = tbl.rows[0]
    trPr = hdr_row._tr.get_or_add_trPr()
    trPr.append(parse_xml(f'<w:tblHeader {nsdecls("w")}/>'))
    trPr.append(parse_xml(f'<w:cantSplit {nsdecls("w")}/>'))
    for j, h in enumerate(headers):
        cell = hdr_row.cells[j]
        set_cell_shading(cell, HEX_NAVY)
        set_cell_margins(cell, top=70, bottom=70, left=80, right=80)
        cell.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
        p = cell.paragraphs[0]
        p.paragraph_format.space_after = Pt(0)
        p.paragraph_format.line_spacing = 1.05
        add_inline_formatted(p, h.strip(), base_size=font_size, base_color=WHITE, base_bold=True)

    # Data rows
    for i, rdata in enumerate(rows):
        row = tbl.rows[i + 1]
        r_trPr = row._tr.get_or_add_trPr()
        r_trPr.append(parse_xml(f'<w:cantSplit {nsdecls("w")}/>'))
        for j in range(ncols):
            val = str(rdata[j]) if j < len(rdata) else ""
            cell = row.cells[j]
            if i % 2 == 1:
                set_cell_shading(cell, HEX_ZEBRA)
            set_cell_margins(cell, top=55, bottom=55, left=80, right=80)
            cell.vertical_alignment = WD_ALIGN_VERTICAL.CENTER
            p = cell.paragraphs[0]
            p.paragraph_format.space_after = Pt(0)
            p.paragraph_format.line_spacing = 1.05
            add_inline_formatted(p, val.strip(), base_size=font_size, base_color=CHARCOAL)

    if note:
        pn = doc.add_paragraph()
        pn.paragraph_format.space_before = Pt(3)
        pn.paragraph_format.space_after = Pt(8)
        add_inline_formatted(pn, note, base_size=9.0, base_color=MUTED, base_italic=True)
    else:
        sp = doc.add_paragraph()
        sp.paragraph_format.space_after = Pt(4)


def add_figure(doc: Document, img_path: str, caption: str, width_inches: float = 4.9) -> None:
    if not os.path.isfile(img_path):
        add_callout(doc, "Missing Figure Notice", f"Figure file not found at `{img_path}`.", warn=True)
        return
    p_img = doc.add_paragraph()
    p_img.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_img.paragraph_format.space_before = Pt(8)
    p_img.paragraph_format.space_after = Pt(3)
    p_img.paragraph_format.keep_with_next = True
    p_img.add_run().add_picture(img_path, width=Inches(width_inches))

    p_cap = doc.add_paragraph()
    p_cap.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_cap.paragraph_format.space_after = Pt(10)
    add_inline_formatted(p_cap, caption, base_size=9.5, base_color=MUTED, base_italic=True)


def render_markdown_to_doc(doc: Document, md_text: str, strip_first_h1: bool = False) -> None:
    """Cleanly renders structured Markdown (headings, tables, blockquotes, lists, code, prose) into python-docx."""
    lines = md_text.replace("\r\n", "\n").split("\n")
    i = 0
    n = len(lines)
    skipped_h1 = False

    def flush_para(buf: List[str]) -> None:
        if not buf:
            return
        text = " ".join(s.strip() for s in buf if s.strip())
        if text:
            add_body(doc, text)
        buf.clear()

    para_buf: List[str] = []
    while i < n:
        line = lines[i]
        s = line.strip()

        if not s:
            flush_para(para_buf)
            i += 1
            continue

        if s == "---":
            flush_para(para_buf)
            i += 1
            continue

        # Code block
        if s.startswith("```"):
            flush_para(para_buf)
            i += 1
            code_lines = []
            while i < n and not lines[i].strip().startswith("```"):
                code_lines.append(lines[i])
                i += 1
            i += 1
            tbl = doc.add_table(rows=1, cols=1)
            tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
            cell = tbl.cell(0, 0)
            set_cell_shading(cell, "F1F5F9")
            set_cell_margins(cell, top=80, bottom=80, left=120, right=120)
            p = cell.paragraphs[0]
            p.paragraph_format.space_after = Pt(0)
            p.paragraph_format.line_spacing = 1.05
            r = p.add_run("\n".join(code_lines))
            r.font.name = "Consolas"
            r.font.size = Pt(8.8)
            r.font.color.rgb = CHARCOAL
            sp = doc.add_paragraph()
            sp.paragraph_format.space_after = Pt(4)
            continue

        # Headings
        if s.startswith("# "):
            flush_para(para_buf)
            if strip_first_h1 and not skipped_h1:
                skipped_h1 = True
            else:
                add_h1(doc, s[2:].strip())
            i += 1
            continue
        if s.startswith("## "):
            flush_para(para_buf)
            add_h1(doc, s[3:].strip())
            i += 1
            continue
        if s.startswith("### "):
            flush_para(para_buf)
            add_h2(doc, s[4:].strip())
            i += 1
            continue
        if s.startswith("#### "):
            flush_para(para_buf)
            add_h3(doc, s[5:].strip())
            i += 1
            continue

        # Blockquote
        if s.startswith(">"):
            flush_para(para_buf)
            q_lines = []
            while i < n and lines[i].strip().startswith(">"):
                q_lines.append(lines[i].strip().lstrip(">").strip())
                i += 1
            add_callout(doc, "Key Note", " ".join(q_lines))
            continue

        # Markdown Table
        if s.startswith("|") and i + 1 < n and lines[i + 1].strip().startswith("|") and "---" in lines[i + 1]:
            flush_para(para_buf)
            hdrs = [c.strip() for c in s.strip("|").split("|")]
            i += 2  # skip separator
            trows = []
            while i < n and lines[i].strip().startswith("|"):
                cells = [c.strip().replace("<br><br>", "\n").replace("<br>", "\n")
                         for c in lines[i].strip().strip("|").split("|")]
                trows.append(cells)
                i += 1
            fs = 8.2 if len(hdrs) >= 8 else (8.8 if len(hdrs) >= 6 else 9.4)
            add_table(doc, hdrs, trows, font_size=fs)
            continue

        # Bullet list
        if s.startswith("- ") or s.startswith("* "):
            flush_para(para_buf)
            item_lines = [s[2:].strip()]
            i += 1
            while i < n and lines[i].startswith("  ") and lines[i].strip() and not lines[i].strip().startswith(("- ", "* ")):
                item_lines.append(lines[i].strip())
                i += 1
            add_bullet(doc, " ".join(item_lines))
            continue

        # Numbered list
        m_num = re.match(r"^(\d+\.)\s+(.*)$", s)
        if m_num:
            flush_para(para_buf)
            num_lbl, rest = m_num.group(1), m_num.group(2)
            item_lines = [rest]
            i += 1
            while i < n and lines[i].startswith("   ") and lines[i].strip() and not re.match(r"^\d+\.\s+", lines[i].strip()):
                item_lines.append(lines[i].strip())
                i += 1
            add_numbered(doc, num_lbl, " ".join(item_lines))
            continue

        para_buf.append(s)
        i += 1

    flush_para(para_buf)

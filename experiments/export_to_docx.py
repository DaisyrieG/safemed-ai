"""Exports results/Full_Chapters_4_and_5_Reference.md to results/Thesis_Chapters_4-5_Group7.docx and verifies the file.

The Word formatting follows the group's revised Chapters 1-3 document: Letter paper, 1-inch margins, Arial 11 body text,
justified and double-spaced with a 0.5-inch first-line indent; centered bold-italic captions ("Table N. Title") above
tables and figures; 10-point notes; grid tables with a shaded header row in 9.5-point Arial.

After saving, the script reopens the .docx and checks that it contains no reference to "Chapter 3", that Chapter 5
contains no citation, author name, eponym or year, and that the expected tables, figures and images are present.
It exits with status 1 if any check fails.

Run from backend/:  python export_to_docx.py [--md PATH] [--out PATH]
"""

import argparse
import os
import re
import sys
from typing import List

from docx import Document
from docx.enum.section import WD_ORIENT
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_LINE_SPACING
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Inches, Pt, RGBColor

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BACKEND = ROOT
DEFAULT_MD = os.path.join(ROOT, "documents", "Thesis_Chapters_4-5_Draft.md")
DEFAULT_OUT = os.path.join(ROOT, "documents", "Thesis_Chapters_4-5_Group7_(notfinal).docx")

FONT = "Arial"
TABLE_WIDTH_IN = 6.0
WIDE_TABLE_WIDTH_IN = 6.5
CHAR_DXA = 115
CELL_PAD_DXA = 260
EXPECTED_TABLES = list(range(15, 30))
EXPECTED_FIGURES = list(range(12, 16))

# First authors in the Chapters 1-3 reference list, plus eponymous test names; none may appear in Chapter 5.
REFERENCE_AUTHORS = [
    "Campbell", "Stanley", "Chen", "Cohen", "Cuconasu", "Efron", "Tibshirani", "Es", "Fang", "Gao", "Gilardi", "Glass",
    "He", "Huang", "Jia", "Jin", "Karpukhin", "Landis", "Koch", "Lewis", "Liu", "McNemar", "Min", "Nguyen", "Niu",
    "Oche", "Powers", "Reimers", "Gurevych", "Saito", "Rehmsmeier", "Shapiro", "Wilk", "Sharifymoghaddam", "Song", "Sun",
    "van Rijsbergen", "Rijsbergen", "Vargas", "Pedronette", "Wang", "Xiong", "Yoran", "Yu", "Zheng", "Zhu",
    "Wilcoxon", "Pratt", "PubMedQA", "MS MARCO",
]

INLINE = re.compile(r"(\*\*\*.+?\*\*\*|\*\*.+?\*\*|\*[^*\s][^*]*?\*|<sup>.*?</sup>|<sub>.*?</sub>)")
CAPTION = re.compile(r"^\*\*\*(Table|Figure) (\d+)\. (.+)\*\*\*$")
PANEL = re.compile(r"^\*(Panel [A-Z]\. .+)\*$")
IMAGE = re.compile(r"^!\[[^\]]*\]\(([^)]+)\)$")


def set_run_font(run, size=None, bold=None, italic=None):
    run.font.name = FONT
    run._element.get_or_add_rPr().get_or_add_rFonts().set(qn("w:eastAsia"), FONT)
    if size is not None:
        run.font.size = Pt(size)
    if bold is not None:
        run.font.bold = bold
    if italic is not None:
        run.font.italic = italic
    run.font.color.rgb = RGBColor(0, 0, 0)


def add_inline(paragraph, text: str, size: float, bold: bool = False, italic: bool = False):
    """Adds text with **bold**, *italic*, ***bold italic***, <sup> and <sub> markup as formatted runs."""
    for part in INLINE.split(text):
        if not part:
            continue
        b, i, sup, sub, body = bold, italic, False, False, part
        if part.startswith("***") and part.endswith("***") and len(part) > 6:
            b, i, body = True, True, part[3:-3]
        elif part.startswith("**") and part.endswith("**") and len(part) > 4:
            b, body = True, part[2:-2]
        elif part.startswith("*") and part.endswith("*") and len(part) > 2:
            i, body = not italic, part[1:-1]
        elif part.startswith("<sup>"):
            sup, body = True, part[5:-6]
        elif part.startswith("<sub>"):
            sub, body = True, part[5:-6]
        if any(m in body for m in ("**", "<sup>", "<sub>")) or (body.count("*") >= 2 and not sup and not sub):
            add_inline(paragraph, body, size, b, i)
            continue
        run = paragraph.add_run(body)
        set_run_font(run, size, b, i)
        if sup:
            run.font.superscript = True
        if sub:
            run.font.subscript = True


def fmt(paragraph, align=None, first_indent=None, line=None, before=0, after=0, keep_next=False, rule=None):
    pf = paragraph.paragraph_format
    if align is not None:
        pf.alignment = align
    if first_indent is not None:
        pf.first_line_indent = Inches(first_indent)
    if line is not None:
        pf.line_spacing = line
    if rule is not None:
        pf.line_spacing_rule = rule
    pf.space_before = Pt(before)
    pf.space_after = Pt(after)
    pf.keep_with_next = keep_next


def style_headings(doc):
    for name, size in (("Heading 1", 14), ("Heading 2", 12), ("Heading 3", 11)):
        st = doc.styles[name]
        st.font.name, st.font.size, st.font.bold, st.font.italic = FONT, Pt(size), True, False
        st.font.color.rgb = RGBColor(0, 0, 0)
        rpr = st.element.get_or_add_rPr()
        rpr.get_or_add_rFonts().set(qn("w:ascii"), FONT)
        rpr.get_or_add_rFonts().set(qn("w:hAnsi"), FONT)
        rpr.get_or_add_rFonts().set(qn("w:eastAsia"), FONT)
    normal = doc.styles["Normal"]
    normal.font.name, normal.font.size = FONT, Pt(11)
    normal.element.get_or_add_rPr().get_or_add_rFonts().set(qn("w:eastAsia"), FONT)


def add_page_number_header(section):
    p = section.header.paragraphs[0]
    p.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    field = OxmlElement("w:fldSimple")
    field.set(qn("w:instr"), "PAGE")
    run = p.add_run("1")
    set_run_font(run, 11)
    p._p.remove(run._r)
    field.append(run._r)
    p._p.append(field)


def cell_props(cell, width_dxa: int, header: bool):
    tcpr = cell._tc.get_or_add_tcPr()
    for old in tcpr.findall(qn("w:tcW")):
        tcpr.remove(old)
    tcw = OxmlElement("w:tcW")
    tcw.set(qn("w:w"), str(width_dxa))
    tcw.set(qn("w:type"), "dxa")
    tcpr.insert(0, tcw)
    borders = OxmlElement("w:tcBorders")
    for edge in ("top", "left", "bottom", "right"):
        e = OxmlElement(f"w:{edge}")
        for k, v in (("val", "single"), ("sz", "4"), ("space", "0"), ("color", "7F7F7F")):
            e.set(qn(f"w:{k}"), v)
        borders.append(e)
    tcpr.append(borders)
    if header:
        shd = OxmlElement("w:shd")
        shd.set(qn("w:val"), "clear")
        shd.set(qn("w:color"), "auto")
        shd.set(qn("w:fill"), "E7E6E6")
        tcpr.append(shd)
    mar = OxmlElement("w:tcMar")
    for edge, w in (("top", 50), ("left", 90), ("bottom", 50), ("right", 90)):
        e = OxmlElement(f"w:{edge}")
        e.set(qn("w:w"), str(w))
        e.set(qn("w:type"), "dxa")
        mar.append(e)
    tcpr.append(mar)


def parse_table(lines: List[str]) -> List[List[str]]:
    rows = []
    for line in lines:
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if all(re.fullmatch(r":?-{3,}:?", c) for c in cells if c):
            continue
        rows.append(cells)
    return rows


def column_widths(rows: List[List[str]], total_dxa: int) -> List[int]:
    """Column widths in twips: each column at least as wide as its longest word or number, the rest of the table
    width shared in proportion to how much text the column holds."""
    plain = lambda s: re.sub(r"<[^>]+>|\*", "", s)
    ncol = len(rows[0])
    longest_token = [max((len(tok) for r in rows for tok in re.split(r"[\s/]+|(?<=[-–])", plain(r[c])) if tok), default=1)
                     for c in range(ncol)]
    content = [min(max(len(plain(r[c])) for r in rows), 40) for c in range(ncol)]
    minimum = [CHAR_DXA * max(t, 3) + CELL_PAD_DXA for t in longest_token]
    spare = total_dxa - sum(minimum)
    if spare <= 0:
        scale = total_dxa / sum(minimum)
        widths = [int(m * scale) for m in minimum]
    else:
        extra = [max(c - t, 0) for c, t in zip(content, longest_token)]
        widths = [m + int(spare * e / sum(extra)) if sum(extra) else m + spare // ncol for m, e in zip(minimum, extra)]
    widths[-1] += total_dxa - sum(widths)
    return widths


def add_table(doc, rows: List[List[str]]):
    ncol = max(len(r) for r in rows)
    rows = [r + [""] * (ncol - len(r)) for r in rows]
    total_dxa = int((TABLE_WIDTH_IN if ncol < 6 else WIDE_TABLE_WIDTH_IN) * 1440)
    widths = column_widths(rows, total_dxa)

    table = doc.add_table(rows=len(rows), cols=ncol)
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    tblpr = table._tbl.tblPr
    layout = OxmlElement("w:tblLayout")
    layout.set(qn("w:type"), "fixed")
    look = tblpr.find(qn("w:tblLook"))
    if look is not None:
        look.addprevious(layout)
    else:
        tblpr.append(layout)
    tblw = tblpr.find(qn("w:tblW"))
    if tblw is None:
        tblw = OxmlElement("w:tblW")
        style = tblpr.find(qn("w:tblStyle"))
        if style is not None:
            style.addnext(tblw)
        else:
            tblpr.insert(0, tblw)
    tblw.set(qn("w:w"), str(total_dxa))
    tblw.set(qn("w:type"), "dxa")
    grid = table._tbl.tblGrid
    for gc, w in zip(grid.findall(qn("w:gridCol")), widths):
        gc.set(qn("w:w"), str(w))

    for ri, (row, cells) in enumerate(zip(table.rows, rows)):
        trpr = row._tr.get_or_add_trPr()
        cant = OxmlElement("w:cantSplit")
        trpr.append(cant)
        if ri == 0:
            hdr = OxmlElement("w:tblHeader")
            trpr.append(hdr)
        for ci, text in enumerate(cells):
            cell = row.cells[ci]
            cell_props(cell, widths[ci], ri == 0)
            p = cell.paragraphs[0]
            fmt(p, align=WD_ALIGN_PARAGRAPH.LEFT, line=1.04, after=1)
            add_inline(p, text, 9.5, bold=(ri == 0))
    return table


def build(md_path: str, out_path: str):
    md_dir = os.path.dirname(os.path.abspath(md_path))
    with open(md_path, "r", encoding="utf-8") as f:
        lines = f.read().splitlines()

    doc = Document()
    sec = doc.sections[0]
    sec.orientation = WD_ORIENT.PORTRAIT
    sec.page_width, sec.page_height = Inches(8.5), Inches(11)
    for side in ("left_margin", "right_margin", "top_margin", "bottom_margin"):
        setattr(sec, side, Inches(1))
    style_headings(doc)
    add_page_number_header(sec)
    doc.core_properties.title = "Chapters 4 and 5"
    doc.core_properties.author = "Group 7"

    blocks, buf = [], []
    for line in lines + [""]:
        if not line.strip():
            if buf:
                blocks.append(buf)
                buf = []
            continue
        if buf and (line.startswith("|") != buf[0].startswith("|")):
            blocks.append(buf)
            buf = []
        buf.append(line)

    chapter_count = 0
    after_table = False
    for block in blocks:
        first = block[0]
        if first.startswith("|"):
            add_table(doc, parse_table(block))
            after_table = True
            continue
        gap = 6 if after_table else 0
        after_table = False
        text = " ".join(l.strip() for l in block)
        if text.startswith("# "):
            chapter_count += 1
            h = doc.add_heading(level=1)
            add_inline(h, text[2:].strip(), 14, bold=True)
            fmt(h, align=WD_ALIGN_PARAGRAPH.CENTER, line=1.15, before=0, after=12, keep_next=True)
            h.paragraph_format.page_break_before = chapter_count > 1
        elif text.startswith("## "):
            h = doc.add_heading(level=2)
            add_inline(h, text[3:].strip(), 12, bold=True)
            fmt(h, align=WD_ALIGN_PARAGRAPH.LEFT, line=1.15, before=12, after=6, keep_next=True)
        elif text.startswith("### "):
            h = doc.add_heading(level=3)
            add_inline(h, text[4:].strip(), 11, bold=True)
            fmt(h, align=WD_ALIGN_PARAGRAPH.LEFT, line=1.15, before=12, after=6, keep_next=True)
        elif CAPTION.match(text):
            kind, num, title = CAPTION.match(text).groups()
            p = doc.add_paragraph()
            add_inline(p, f"{kind} {num}. {title}", 11, bold=True, italic=True)
            fmt(p, align=WD_ALIGN_PARAGRAPH.CENTER, line=1.15, before=12, after=6, keep_next=True)
        elif PANEL.match(text):
            p = doc.add_paragraph()
            add_inline(p, PANEL.match(text).group(1), 10, italic=True)
            fmt(p, align=WD_ALIGN_PARAGRAPH.LEFT, line=1.1, before=6, after=3, keep_next=True)
        elif IMAGE.match(text):
            path = os.path.join(md_dir, IMAGE.match(text).group(1))
            p = doc.add_paragraph()
            fmt(p, align=WD_ALIGN_PARAGRAPH.CENTER, line=1.0, before=0, after=4, keep_next=True)
            from PIL import Image
            with Image.open(path) as im:
                ratio = im.width / im.height
            p.add_run().add_picture(path, width=Inches(5.6 if ratio > 1.3 else 3.9))
        elif text.startswith("Note."):
            p = doc.add_paragraph()
            add_inline(p, text, 10)
            fmt(p, align=WD_ALIGN_PARAGRAPH.LEFT, line=1.1, before=4, after=10)
        elif text.startswith("- "):
            for item in [l[2:].strip() for l in block if l.startswith("- ")]:
                p = doc.add_paragraph()
                add_inline(p, item, 11)
                fmt(p, align=WD_ALIGN_PARAGRAPH.JUSTIFY, line=1.5, after=4)
                p.paragraph_format.left_indent = Inches(0.25)
                p.paragraph_format.first_line_indent = Inches(-0.25)
        else:
            p = doc.add_paragraph()
            add_inline(p, text, 11)
            fmt(p, align=WD_ALIGN_PARAGRAPH.JUSTIFY, first_indent=0.5, line=2.0, rule=WD_LINE_SPACING.DOUBLE, before=gap)

    os.makedirs(os.path.dirname(os.path.abspath(out_path)), exist_ok=True)
    doc.save(out_path)


def document_text(path: str) -> List[str]:
    """Paragraph and table-cell texts of the body, in document order."""
    from docx.table import Table
    from docx.text.paragraph import Paragraph
    doc = Document(path)
    out = []
    for child in doc.element.body.iterchildren():
        if child.tag == qn("w:p"):
            out.append(Paragraph(child, doc).text)
        elif child.tag == qn("w:tbl"):
            for row in Table(child, doc).rows:
                out.append(" | ".join(c.text for c in row.cells))
    return out


def verify(path: str) -> bool:
    texts = document_text(path)
    doc = Document(path)
    full = "\n".join(texts)
    ok = True

    chapter3 = re.findall(r"(?i)\bchapter\s*(?:3|three)\b|\bch\.\s*3\b", full)
    print(f"  references to 'Chapter 3': {len(chapter3)}")
    ok &= not chapter3

    start = next((i for i, t in enumerate(texts) if t.strip().upper().startswith("CHAPTER 5")), None)
    if start is None:
        print("  CHAPTER 5 heading not found")
        return False
    ch5 = "\n".join(texts[start:])
    checks = {
        "parenthetical citations": re.findall(r"\([^()]*\b(?:19|20)\d{2}[a-z]?\b[^()]*\)", ch5),
        "'et al.'": re.findall(r"\bet al\b", ch5),
        "years": re.findall(r"(?<![\d.,])(?:19|20)\d{2}(?![\d.,])", ch5),
        "author or eponym names": [n for n in REFERENCE_AUTHORS if re.search(rf"\b{re.escape(n)}\b", ch5)],
    }
    for name, hits in checks.items():
        print(f"  Chapter 5 {name}: {len(hits)}{' ' + str(hits[:5]) if hits else ''}")
        ok &= not hits

    captions = [re.match(r"^(Table|Figure) (\d+)\.", t) for t in texts]
    tables = [int(m.group(2)) for m in captions if m and m.group(1) == "Table"]
    figures = [int(m.group(2)) for m in captions if m and m.group(1) == "Figure"]
    images = len(doc.inline_shapes)
    print(f"  table captions: {tables[0] if tables else '-'}-{tables[-1] if tables else '-'} ({len(tables)}); "
          f"figure captions: {figures}; embedded images: {images}; Word tables: {len(doc.tables)}")
    ok &= tables == EXPECTED_TABLES and figures == EXPECTED_FIGURES and images == len(EXPECTED_FIGURES)
    return ok


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--md", default=DEFAULT_MD)
    ap.add_argument("--out", default=DEFAULT_OUT)
    args = ap.parse_args()
    build(args.md, args.out)
    print(f"Wrote {os.path.relpath(args.out, BACKEND)} ({os.path.getsize(args.out) / 1e6:.2f} MB)")
    print("Verification:")
    passed = verify(args.out)
    print("  RESULT:", "PASS" if passed else "FAIL")
    sys.exit(0 if passed else 1)


if __name__ == "__main__":
    main()

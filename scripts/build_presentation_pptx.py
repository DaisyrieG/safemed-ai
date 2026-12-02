"""Builds documents/PRESENTATION/SafeMedAI_Thesis_Defense_Presentation.pptx —
a polished, 16:9 widescreen 18-slide academic thesis defense deck built from
presentation_content_data.py with embedded 300-DPI thesis charts, custom vector
Control-vs.-Treatment architecture diagram, color-coded verdict tables, and
complete Presenter View speaker notes.
"""

import os
import re
import sys
from PIL import Image
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.util import Inches, Pt

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "scripts"))

from presentation_content_data import PRESENTATION_META, SLIDES

FIG_DIR = os.path.join(ROOT, "results", "figures", "chapter4_thesis")
OUT_PATH = os.path.join(ROOT, "documents", "PRESENTATION", "SafeMedAI_Thesis_Defense_Presentation.pptx")

# Palette
NAVY = RGBColor(0x1B, 0x36, 0x5D)
DARK_NAVY = RGBColor(0x12, 0x26, 0x42)
TEAL = RGBColor(0x1B, 0x7A, 0x7A)
TEAL_LIGHT = RGBColor(0xE8, 0xF5, 0xF5)
CORAL = RGBColor(0xC0, 0x4B, 0x48)
CORAL_LIGHT = RGBColor(0xFD, 0xEE, 0xEE)
AMBER = RGBColor(0xB8, 0x6E, 0x10)
AMBER_LIGHT = RGBColor(0xFD, 0xF4, 0xE3)
SLATE = RGBColor(0x4F, 0x5F, 0x70)
ICE = RGBColor(0xF3, 0xF6, 0xFA)
BORDER = RGBColor(0xD0, 0xDA, 0xE5)
WHITE = RGBColor(0xFF, 0xFF, 0xFF)
TEXT = RGBColor(0x1E, 0x24, 0x2B)
MUTED = RGBColor(0x5B, 0x67, 0x75)
GREEN_BG = RGBColor(0xE6, 0xF4, 0xEA)
GREEN_TXT = RGBColor(0x13, 0x6F, 0x3A)

FONT = "Arial"
_SUP_MAP = str.maketrans("0123456789-", "\u2070\u00b9\u00b2\u00b3\u2074\u2075\u2076\u2077\u2078\u2079\u207b")


def clean_sup(text: str) -> str:
    """Convert 10^-12 into clean Unicode 10⁻¹² for slide labels."""
    return re.sub(r"10\^(-\d+)", lambda m: "10" + m.group(1).translate(_SUP_MAP), text)


def set_notes(slide, s: dict):
    notes = slide.notes_slide.notes_text_frame
    notes.text = (
        f"SLIDE {s['num']} OF {len(SLIDES)} | {s['presenter']} | Target: {s['duration']}\n\n"
        f"SPEAKING SCRIPT:\n{clean_sup(s['script'])}\n\n"
        f"IMPORTANT PANEL EMPHASIS:\n{clean_sup(s['emphasis'])}"
    )


def add_rect(slide, x, y, w, h, fill, line=None, line_pt=1.0, rounded=False):
    shape_type = MSO_SHAPE.ROUNDED_RECTANGLE if rounded else MSO_SHAPE.RECTANGLE
    shp = slide.shapes.add_shape(shape_type, Inches(x), Inches(y), Inches(w), Inches(h))
    if rounded and len(shp.adjustments) > 0:
        shp.adjustments[0] = 0.06
    shp.fill.solid()
    shp.fill.fore_color.rgb = fill
    if line is None:
        shp.line.fill.background()
    else:
        shp.line.color.rgb = line
        shp.line.width = Pt(line_pt)
    return shp


def add_textbox(slide, x, y, w, h, text="", size=13, bold=False, italic=False, color=TEXT, align=PP_ALIGN.LEFT, anchor=MSO_ANCHOR.TOP):
    tb = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    tf = tb.text_frame
    tf.word_wrap = True
    tf.vertical_anchor = anchor
    tf.margin_left = Inches(0.06)
    tf.margin_right = Inches(0.06)
    tf.margin_top = Inches(0.04)
    tf.margin_bottom = Inches(0.04)
    if text:
        p = tf.paragraphs[0]
        p.alignment = align
        r = p.add_run()
        r.text = clean_sup(text)
        r.font.name = FONT
        r.font.size = Pt(size)
        r.font.bold = bold
        r.font.italic = italic
        r.font.color.rgb = color
    return tb


def add_chrome(slide, s: dict):
    """Consistent clean academic header bar and footer across content slides."""
    # Top slim accent bar
    add_rect(slide, 0, 0, 13.333, 0.12, NAVY)
    add_rect(slide, 0, 0.12, 3.6, 0.05, TEAL)

    # Section eyebrow
    add_textbox(
        slide, 0.55, 0.25, 9.5, 0.30,
        f"{s['section'].upper()}   |   {s['presenter']}",
        size=9.5, bold=True, color=TEAL,
    )
    # Slide title
    add_textbox(
        slide, 0.55, 0.52, 12.2, 0.58,
        s["title"], size=21.5, bold=True, color=NAVY,
    )
    # Thin divider under title
    add_rect(slide, 0.55, 1.15, 12.23, 0.02, BORDER)

    # Footer
    add_rect(slide, 0.55, 7.02, 12.23, 0.015, BORDER)
    add_textbox(
        slide, 0.55, 7.08, 9.5, 0.30,
        "SafeMedAI  |  BSCS Thesis Defense — Group 7, PUP CCIS",
        size=9.0, color=MUTED,
    )
    add_textbox(
        slide, 11.4, 7.08, 1.38, 0.30,
        f"Slide {s['num']} / {len(SLIDES)}",
        size=9.5, bold=True, color=NAVY, align=PP_ALIGN.RIGHT,
    )


def add_bullets_in_box(slide, x, y, w, h, items, size=12.5, space_after=7, lead_bold=True):
    tb = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    tf = tb.text_frame
    tf.word_wrap = True
    tf.margin_left = Inches(0.06)
    tf.margin_right = Inches(0.06)
    tf.margin_top = Inches(0.04)
    tf.margin_bottom = Inches(0.04)
    for idx, item in enumerate(items):
        p = tf.paragraphs[0] if idx == 0 else tf.add_paragraph()
        p.alignment = PP_ALIGN.LEFT
        p.space_after = Pt(space_after)
        p.line_spacing = 1.18

        r_dot = p.add_run()
        r_dot.text = "▸ "
        r_dot.font.name = FONT
        r_dot.font.size = Pt(size)
        r_dot.font.bold = True
        r_dot.font.color.rgb = TEAL

        txt = clean_sup(item)
        if lead_bold and ":" in txt and txt.index(":") < 62:
            lead, rest = txt.split(":", 1)
            r1 = p.add_run()
            r1.text = lead + ":"
            r1.font.name = FONT
            r1.font.size = Pt(size)
            r1.font.bold = True
            r1.font.color.rgb = NAVY
            r2 = p.add_run()
            r2.text = rest
            r2.font.name = FONT
            r2.font.size = Pt(size)
            r2.font.color.rgb = TEXT
        else:
            r = p.add_run()
            r.text = txt
            r.font.name = FONT
            r.font.size = Pt(size)
            r.font.color.rgb = TEXT
    return tb


def place_picture_fit(slide, img_path, box_x, box_y, box_w, box_h, border=True):
    with Image.open(img_path) as im:
        iw, ih = im.size
    aspect = iw / float(ih)
    if box_w / box_h > aspect:
        h = box_h
        w = h * aspect
    else:
        w = box_w
        h = w / aspect
    x = box_x + (box_w - w) / 2.0
    y = box_y + (box_h - h) / 2.0
    if border:
        add_rect(slide, x - 0.06, y - 0.06, w + 0.12, h + 0.12, WHITE, line=BORDER, line_pt=1.0)
    slide.shapes.add_picture(img_path, Inches(x), Inches(y), width=Inches(w), height=Inches(h))


def add_styled_table(slide, x, y, w, h, headers, rows, col_widths, font_size=10.5, highlight_verdict=False):
    shp = slide.shapes.add_table(1 + len(rows), len(headers), Inches(x), Inches(y), Inches(w), Inches(h))
    tbl = shp.table
    for i, cw in enumerate(col_widths):
        tbl.columns[i].width = Inches(cw)

    # Header
    for c_idx, h_txt in enumerate(headers):
        cell = tbl.cell(0, c_idx)
        cell.fill.solid()
        cell.fill.fore_color.rgb = NAVY
        cell.vertical_anchor = MSO_ANCHOR.MIDDLE
        p = cell.text_frame.paragraphs[0]
        p.alignment = PP_ALIGN.CENTER
        r = p.add_run()
        r.text = clean_sup(h_txt)
        r.font.name = FONT
        r.font.size = Pt(font_size)
        r.font.bold = True
        r.font.color.rgb = WHITE

    for r_idx, r_vals in enumerate(rows):
        row_fill = ICE if r_idx % 2 == 1 else WHITE
        for c_idx, val in enumerate(r_vals):
            cell = tbl.cell(r_idx + 1, c_idx)
            cell.fill.solid()
            txt = clean_sup(str(val))
            txt_color = TEXT
            is_bold = (c_idx == 0)

            if highlight_verdict and c_idx == len(headers) - 1:
                is_bold = True
                if txt.startswith("SUPPORTED") and "drop" not in txt.lower():
                    cell.fill.fore_color.rgb = GREEN_BG
                    txt_color = GREEN_TXT
                elif "drop" in txt.lower():
                    cell.fill.fore_color.rgb = AMBER_LIGHT
                    txt_color = AMBER
                else:
                    cell.fill.fore_color.rgb = CORAL_LIGHT
                    txt_color = CORAL
            elif "H1 (Primary)" in txt or (c_idx == 2 and "H1" in txt):
                cell.fill.fore_color.rgb = TEAL_LIGHT
                txt_color = NAVY
                is_bold = True
            else:
                cell.fill.fore_color.rgb = row_fill

            cell.vertical_anchor = MSO_ANCHOR.MIDDLE
            p = cell.text_frame.paragraphs[0]
            p.alignment = PP_ALIGN.LEFT if c_idx in (0, 1) else PP_ALIGN.CENTER
            r = p.add_run()
            r.text = txt
            r.font.name = FONT
            r.font.size = Pt(font_size)
            r.font.bold = is_bold
            r.font.color.rgb = txt_color


# =============================================================================
# SLIDE RENDERERS BY LAYOUT TYPE
# =============================================================================

def render_title_slide(slide, s):
    add_rect(slide, 0, 0, 13.333, 7.5, DARK_NAVY)
    add_rect(slide, 0, 0, 0.35, 7.5, TEAL)
    add_rect(slide, 0.35, 0, 0.08, 7.5, RGBColor(0x63, 0xB3, 0xB3))

    add_textbox(
        slide, 0.95, 0.95, 11.4, 0.45,
        "UNDERGRADUATE THESIS DEFENSE  |  GROUP 7  |  PUP CCIS",
        size=12, bold=True, color=RGBColor(0x88, 0xD4, 0xD4),
    )
    add_textbox(
        slide, 0.95, 1.55, 11.5, 2.2,
        PRESENTATION_META["title"],
        size=32, bold=True, color=WHITE,
    )
    add_rect(slide, 0.95, 3.85, 3.2, 0.07, TEAL)

    # Authors card strip
    add_rect(slide, 0.95, 4.25, 11.3, 1.35, NAVY, line=TEAL, line_pt=1.0, rounded=True)
    add_textbox(
        slide, 1.2, 4.42, 10.8, 0.35,
        "PRESENTED BY:", size=10, bold=True, color=RGBColor(0x9A, 0xD8, 0xD8),
    )
    add_textbox(
        slide, 1.2, 4.82, 10.8, 0.55,
        "Erika P. Biso   •   Althea May T. Busilacan   •   Daisyrie I. Gente   •   Christelle Joy A. Samson",
        size=16, bold=True, color=WHITE,
    )

    add_textbox(
        slide, 0.95, 5.95, 11.4, 0.95,
        "Bachelor of Science in Computer Science  |  College of Computer and Information Sciences\n"
        "Polytechnic University of the Philippines  •  December 2026",
        size=12.5, color=RGBColor(0xCC, 0xD8, 0xE6),
    )


def render_cards_3(slide, s):
    add_chrome(slide, s)
    cards = [
        ("1. Exponential Literature Growth", "36M+ Articles", "PubMed hosts over 36 million biomedical articles and adds 1 million+ every year (Jin et al., 2024)—far beyond manual clinician review.", NAVY),
        ("2. LLM Hallucination Risk", "Parametric Errors", "Standalone Large Language Models rely on static memory and generate fluent, plausible-sounding medical claims that contradict clinical evidence (Huang et al., 2024).", CORAL),
        ("3. RAG's Hidden Blind Spot", "Retrieval Poisoning", "Retrieval-Augmented Generation grounds answers in retrieved abstracts, yet misleading retrieved passages still induce fluent hallucinations (Niu et al., 2024).", TEAL),
    ]
    w = 3.82
    gap = 0.38
    start_x = 0.55
    for idx, (hdr, big, desc, col) in enumerate(cards):
        cx = start_x + idx * (w + gap)
        add_rect(slide, cx, 1.50, w, 4.15, ICE, line=BORDER, line_pt=1.0, rounded=True)
        add_rect(slide, cx, 1.50, w, 0.55, col)
        add_textbox(slide, cx + 0.12, 1.58, w - 0.24, 0.42, hdr, size=13, bold=True, color=WHITE)
        add_textbox(slide, cx + 0.15, 2.25, w - 0.30, 0.65, big, size=24, bold=True, color=col, align=PP_ALIGN.CENTER)
        add_rect(slide, cx + 0.5, 2.95, w - 1.0, 0.03, BORDER)
        add_textbox(slide, cx + 0.18, 3.15, w - 0.36, 2.25, desc, size=13, color=TEXT)

    # Bottom takeaway strip
    add_rect(slide, 0.55, 5.95, 12.23, 0.80, TEAL_LIGHT, line=TEAL, line_pt=1.2, rounded=True)
    add_textbox(
        slide, 0.78, 6.10, 11.8, 0.52,
        "Core Takeaway: Grounding an LLM in retrieved literature only prevents hallucinations when the retrieved passages themselves are screened for factual harm.",
        size=13.5, bold=True, color=NAVY, align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE,
    )


def render_comparison_problem(slide, s):
    add_chrome(slide, s)
    # Left: 3 document classes
    add_textbox(slide, 0.55, 1.32, 6.8, 0.38, "Three Document Categories Returned by Stage 1 Retrieval", size=14, bold=True, color=NAVY)
    classes = [
        ("Ground-Truth Document (GD)", "Directly and factually supports the correct clinical answer (only 1.23% of retrieved candidates).", TEAL, TEAL_LIGHT),
        ("Mediocre Document (MD)", "Partially related or neutral background; neither confirms the answer nor actively misleads (72.91%).", SLATE, ICE),
        ("Harmful Document (HD) — The Hidden Trap", "Shares strong medical keywords with the query yet contradicts the true conclusion or studies an incompatible population or treatment (25.86%).", CORAL, CORAL_LIGHT),
    ]
    for idx, (lbl, desc, accent, bg) in enumerate(classes):
        cy = 1.82 + idx * 1.62
        add_rect(slide, 0.55, cy, 7.15, 1.42, bg, line=accent, line_pt=1.2, rounded=True)
        add_rect(slide, 0.55, cy, 0.16, 1.42, accent)
        add_textbox(slide, 0.85, cy + 0.12, 6.65, 0.36, lbl, size=13.5, bold=True, color=accent)
        add_textbox(slide, 0.85, cy + 0.52, 6.65, 0.80, desc, size=12.0, color=TEXT)

    # Right: Big measured amplification callout
    add_rect(slide, 8.05, 1.45, 4.73, 5.20, DARK_NAVY, line=CORAL, line_pt=1.8, rounded=True)
    add_textbox(slide, 8.25, 1.68, 4.33, 0.45, "WHY STANDARD RAG FAILS", size=12, bold=True, color=RGBColor(0xF5, 0xB7, 0xB1), align=PP_ALIGN.CENTER)
    add_textbox(slide, 8.25, 2.25, 4.33, 1.15, "1.87×", size=58, bold=True, color=RGBColor(0xFF, 0x8A, 0x80), align=PP_ALIGN.CENTER)
    add_textbox(slide, 8.25, 3.45, 4.33, 0.70, "Harmful Document Amplification\nby Standard Relevance Reranking", size=14.5, bold=True, color=WHITE, align=PP_ALIGN.CENTER)
    add_rect(slide, 8.65, 4.30, 3.53, 0.03, TEAL)
    add_textbox(
        slide, 8.35, 4.48, 4.13, 1.95,
        "• Stage 1 Initial Pool: 25.86% HD\n"
        "• Control Top-5 Context: 48.48% HD\n"
        "• Queries Exposed: 433 / 500 (86.60%)\n\n"
        "Relevance rerankers reward shared medical words—promoting misleading look-alikes straight into the prompt.",
        size=11.5, color=RGBColor(0xE0, 0xEA, 0xF5),
    )


def render_two_col_obj(slide, s):
    add_chrome(slide, s)
    # General objective top banner
    add_rect(slide, 0.55, 1.35, 12.23, 1.15, NAVY, rounded=True)
    add_textbox(slide, 0.78, 1.44, 11.8, 0.30, "GENERAL OBJECTIVE", size=10.5, bold=True, color=RGBColor(0x9A, 0xD8, 0xD8))
    add_textbox(
        slide, 0.78, 1.75, 11.8, 0.65,
        "Develop, implement, and evaluate SafeMedAI—a modular Pre-Reranking Cross-Encoder Filter positioned between retrieval and reranking—to screen out harmful documents and mitigate biomedical RAG hallucinations.",
        size=13.5, bold=True, color=WHITE,
    )

    # Left: 3 Specific Objectives
    add_textbox(slide, 0.55, 2.70, 7.6, 0.35, "Specific Objectives", size=14, bold=True, color=NAVY)
    objs = [
        ("1. Filter Detection (SOP 1)", "Quantify isolated Stage 2 classification accuracy (TPR, FPR, Precision, F1, AUROC, PR-AUC), error patterns, and 3-seed stability on 25,000 unseen test candidates."),
        ("2. Answer Reliability (SOP 2)", "Test via matched-pairs evaluation (N = 500) whether adding Stage 2 lowers Hallucination Rate (H1) and HD-Induced Hallucinations (H2a) while assessing Answer Accuracy (H2b)."),
        ("3. Context Purity & Audits (SOP 3)", "Measure shifts in final Top-5 harmful exposure (H3) and ground-truth retention (H4), paired with reliability and human inter-rater validation audits."),
    ]
    for idx, (h, d) in enumerate(objs):
        cy = 3.12 + idx * 1.24
        add_rect(slide, 0.55, cy, 7.65, 1.10, ICE, line=BORDER, rounded=True)
        add_rect(slide, 0.55, cy, 0.14, 1.10, TEAL)
        add_textbox(slide, 0.82, cy + 0.08, 7.22, 0.32, h, size=12.5, bold=True, color=NAVY)
        add_textbox(slide, 0.82, cy + 0.40, 7.22, 0.64, d, size=11.0, color=TEXT)

    # Right: Scope & Limitations card
    add_rect(slide, 8.48, 2.75, 4.30, 3.95, AMBER_LIGHT, line=AMBER, line_pt=1.2, rounded=True)
    add_rect(slide, 8.48, 2.75, 4.30, 0.48, AMBER)
    add_textbox(slide, 8.62, 2.83, 4.02, 0.34, "Scope & Ethical Boundaries", size=13, bold=True, color=WHITE)
    add_bullets_in_box(
        slide, 8.62, 3.35, 4.02, 3.25,
        [
            "Dataset: PubMedQA pqa_artificial (211,269 abstracts; heuristic 92.8% 'yes' skew).",
            "Fixed Backbones: Off-the-shelf Stages 1, 3, and 4 isolate Stage 2's causal effect.",
            "Single Control: Standard RAG without filtering; risk-aware rerankers left to future work.",
            "Harm Type: Natural topical-overlap distractors (not adversarial attacks).",
            "Clinical Notice: Research prototype only—NOT clinically validated for patient care.",
        ],
        size=11.0, space_after=8,
    )


def render_table_sop(slide, s):
    add_chrome(slide, s)
    add_styled_table(
        slide, 0.55, 1.40, 12.23, 4.35,
        s["table_headers"], s["table_rows"],
        col_widths=[1.15, 4.25, 2.05, 4.78],
        font_size=11.2,
    )
    add_rect(slide, 0.55, 5.95, 12.23, 0.85, TEAL_LIGHT, line=TEAL, line_pt=1.2, rounded=True)
    add_textbox(
        slide, 0.78, 6.08, 11.8, 0.60,
        "Pre-Specified Inferential Discipline:  H1 (Overall Hallucination Rate) was locked in Chapter 3 as the SINGLE CONFIRMATORY ENDPOINT (α = 0.05, two-sided); H4 was explicitly pre-specified as TWO-SIDED to detect either retention gains or retention losses objectively.",
        size=12.0, bold=True, color=NAVY, align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE,
    )


def render_architecture(slide, s):
    add_chrome(slide, s)
    # Row 1: Control pipeline (y=1.60)
    add_textbox(slide, 0.55, 1.30, 5.0, 0.35, "CONTROL ARM — Standard RAG (No Filter)", size=12.5, bold=True, color=SLATE)
    add_rect(slide, 0.55, 1.68, 2.25, 1.25, ICE, line=SLATE, line_pt=1.3, rounded=True)
    add_textbox(slide, 0.63, 1.78, 2.09, 1.05, "Stage 1: Retriever\nall-MiniLM-L6-v2\n+ FAISS (211k docs)\n→ Top-50 Candidates", size=10.5, bold=True, color=TEXT, align=PP_ALIGN.CENTER)

    # Dashed bypass box
    add_rect(slide, 3.25, 1.92, 2.35, 0.78, WHITE, line=BORDER, line_pt=1.0, rounded=True)
    add_textbox(slide, 3.30, 2.04, 2.25, 0.55, "Stage 2 Bypassed\n(Top 30 passed directly)", size=10.0, italic=True, color=MUTED, align=PP_ALIGN.CENTER)

    add_rect(slide, 6.05, 1.68, 2.25, 1.25, ICE, line=SLATE, line_pt=1.3, rounded=True)
    add_textbox(slide, 6.13, 1.78, 2.09, 1.05, "Stage 3: Reranker\nMS MARCO MiniLM\n(Off-the-shelf)\nTop 30 → Top 5", size=10.5, bold=True, color=TEXT, align=PP_ALIGN.CENTER)

    add_rect(slide, 8.75, 1.68, 2.25, 1.25, ICE, line=SLATE, line_pt=1.3, rounded=True)
    add_textbox(slide, 8.83, 1.78, 2.09, 1.05, "Stage 4: Generator\nGPT-4o-mini\ntemp=0, seed=42\nBinary Yes / No", size=10.5, bold=True, color=TEXT, align=PP_ALIGN.CENTER)

    # Arrows row 1
    for ax in (2.86, 5.66, 8.36):
        add_textbox(slide, ax, 2.05, 0.38, 0.45, "→", size=22, bold=True, color=SLATE, align=PP_ALIGN.CENTER)

    # Row 2: Treatment pipeline (y=3.55)
    add_textbox(slide, 0.55, 3.25, 7.0, 0.35, "TREATMENT ARM — SafeMedAI (With Stage 2 Pre-Reranking Filter)", size=12.5, bold=True, color=TEAL)
    add_rect(slide, 0.55, 3.63, 2.25, 1.35, TEAL_LIGHT, line=TEAL, line_pt=1.5, rounded=True)
    add_textbox(slide, 0.63, 3.74, 2.09, 1.12, "Stage 1: Retriever\nIdentical Top-50\nCandidates\n(Exact Parity)", size=10.5, bold=True, color=NAVY, align=PP_ALIGN.CENTER)

    add_rect(slide, 3.20, 3.53, 2.45, 1.55, NAVY, line=TEAL, line_pt=2.0, rounded=True)
    add_textbox(slide, 3.28, 3.62, 2.29, 1.38, "STAGE 2: FILTER\nBiomedBERT (512 tok.)\nBlocks P(HD) > 0.32\n+ Safety Fallback Guard\n(≥ 5 docs guaranteed)", size=10.3, bold=True, color=WHITE, align=PP_ALIGN.CENTER)

    add_rect(slide, 6.05, 3.63, 2.25, 1.35, TEAL_LIGHT, line=TEAL, line_pt=1.5, rounded=True)
    add_textbox(slide, 6.13, 3.74, 2.09, 1.12, "Stage 3: Reranker\nIdentical MS MARCO\nUp to 30 Surviving\n→ Top 5", size=10.5, bold=True, color=NAVY, align=PP_ALIGN.CENTER)

    add_rect(slide, 8.75, 3.63, 2.25, 1.35, TEAL_LIGHT, line=TEAL, line_pt=1.5, rounded=True)
    add_textbox(slide, 8.83, 3.74, 2.09, 1.12, "Stage 4: Generator\nIdentical GPT-4o-mini\nIdentical Prompt\nBinary Yes / No", size=10.5, bold=True, color=NAVY, align=PP_ALIGN.CENTER)

    for ax in (2.82, 5.68, 8.36):
        add_textbox(slide, ax, 4.02, 0.38, 0.45, "→", size=22, bold=True, color=TEAL, align=PP_ALIGN.CENTER)

    # Right vertical Stage 5 Judge box spanning both arms
    add_rect(slide, 11.25, 1.68, 1.53, 3.30, DARK_NAVY, line=TEAL, line_pt=1.5, rounded=True)
    add_textbox(
        slide, 11.30, 1.88, 1.43, 2.95,
        "Stage 5:\nBlinded\nJudge\n\nGPT-4o\n\n1,000\nCoded &\nShuffled\nAnswers",
        size=10.5, bold=True, color=WHITE, align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE,
    )
    add_textbox(slide, 10.97, 2.05, 0.32, 0.45, "→", size=20, bold=True, color=NAVY, align=PP_ALIGN.CENTER)
    add_textbox(slide, 10.97, 4.02, 0.32, 0.45, "→", size=20, bold=True, color=NAVY, align=PP_ALIGN.CENTER)

    # Bottom parity highlights
    add_rect(slide, 0.55, 5.42, 12.23, 1.35, ICE, line=BORDER, rounded=True)
    add_bullets_in_box(
        slide, 0.72, 5.52, 11.9, 1.15,
        [
            "Strict Experimental Control: Both arms receive the exact same 50 initial candidates, identical 30-document reranker cap, identical off-the-shelf reranker, and identical GPT-4o-mini prompt (0 'maybe' responses across all 1,000 answers).",
            "Custom Python Implementation: Built without black-box orchestration frameworks so every score, filter removal, reinstatement (14 across 5 queries), and Top-5 trace is 100% logged and reproducible.",
        ],
        size=11.5, space_after=6,
    )


def render_two_col_cards(slide, s, left_hdr, left_col, left_bg, left_items, right_hdr, right_col, right_bg, right_items, bottom_banner=None):
    add_chrome(slide, s)
    h_card = 4.65 if bottom_banner else 5.35
    # Left Card
    add_rect(slide, 0.55, 1.40, 5.95, h_card, left_bg, line=left_col, line_pt=1.2, rounded=True)
    add_rect(slide, 0.55, 1.40, 5.95, 0.52, left_col)
    add_textbox(slide, 0.72, 1.48, 5.60, 0.38, left_hdr, size=13.5, bold=True, color=WHITE)
    add_bullets_in_box(slide, 0.72, 2.05, 5.60, h_card - 0.75, left_items, size=11.5, space_after=8)

    # Right Card
    add_rect(slide, 6.83, 1.40, 5.95, h_card, right_bg, line=right_col, line_pt=1.2, rounded=True)
    add_rect(slide, 6.83, 1.40, 5.95, 0.52, right_col)
    add_textbox(slide, 7.00, 1.48, 5.60, 0.38, right_hdr, size=13.5, bold=True, color=WHITE)
    add_bullets_in_box(slide, 7.00, 2.05, 5.60, h_card - 0.75, right_items, size=11.5, space_after=8)

    if bottom_banner:
        add_rect(slide, 0.55, 6.20, 12.23, 0.65, TEAL_LIGHT, line=TEAL, line_pt=1.0, rounded=True)
        add_textbox(slide, 0.75, 6.28, 11.83, 0.50, bottom_banner, size=11.5, bold=True, color=NAVY, align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE)


def render_fig_right(slide, s):
    add_chrome(slide, s)
    # Left concise card
    add_rect(slide, 0.55, 1.38, 5.25, 5.42, ICE, line=BORDER, rounded=True)
    add_bullets_in_box(slide, 0.70, 1.52, 4.95, 5.15, s["visual_points"], size=11.3, space_after=8)
    # Right framed 300-DPI figure
    img_path = os.path.join(FIG_DIR, s["figure"])
    place_picture_fit(slide, img_path, 6.02, 1.42, 6.72, 5.34, border=True)


def render_fig_bottom(slide, s):
    add_chrome(slide, s)
    # Top compact takeaway strip
    add_rect(slide, 0.55, 1.32, 12.23, 1.72, ICE, line=BORDER, rounded=True)
    add_bullets_in_box(slide, 0.72, 1.40, 11.90, 1.58, s["visual_points"], size=10.6, space_after=4)
    # Bottom centered wide dual-matrix figure
    img_path = os.path.join(FIG_DIR, s["figure"])
    place_picture_fit(slide, img_path, 0.75, 3.18, 11.83, 3.72, border=True)


def render_table_verdict(slide, s):
    add_chrome(slide, s)
    add_styled_table(
        slide, 0.55, 1.38, 12.23, 4.55,
        s["table_headers"], s["table_rows"],
        col_widths=[3.25, 2.05, 1.95, 2.38, 2.60],
        font_size=10.8,
        highlight_verdict=True,
    )
    add_rect(slide, 0.55, 6.08, 12.23, 0.75, NAVY, rounded=True)
    add_textbox(
        slide, 0.75, 6.16, 11.83, 0.58,
        "100% Inferential Concordance Across All Paired Tests (McNemar  •  10,000-Flip Permutation  •  Wilcoxon Pratt Zero-Method) at α = 0.05",
        size=12.0, bold=True, color=WHITE, align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE,
    )


def render_closing(slide, s):
    add_rect(slide, 0, 0, 13.333, 7.5, DARK_NAVY)
    add_rect(slide, 0, 0, 0.35, 7.5, TEAL)

    add_textbox(slide, 0.95, 0.95, 11.4, 0.45, "SAFEMEDAI — GROUP 7  |  PUP CCIS", size=12, bold=True, color=RGBColor(0x88, 0xD4, 0xD4), align=PP_ALIGN.CENTER)
    add_textbox(slide, 0.95, 1.50, 11.4, 1.05, "Thank You — Questions & Discussion", size=38, bold=True, color=WHITE, align=PP_ALIGN.CENTER)
    add_rect(slide, 4.9, 2.65, 3.5, 0.06, TEAL)

    # 4 Headline KPI pills
    pills = [
        ("−30.12%", "Hallucination Rate (H1)\np = 1.05 × 10⁻¹²"),
        ("−60.54%", "HD-Induced Halluc. (H2a)\np = 6.58 × 10⁻²⁹"),
        ("−61.06%", "Top-5 Harmful Exp. (H3)\np = 0.0001"),
        ("−51.24%", "Unsupported Claims (UCR)\nMedian → 0.0000"),
    ]
    pw = 2.68
    pgap = 0.28
    px0 = 0.88
    for idx, (num, sub) in enumerate(pills):
        px = px0 + idx * (pw + pgap)
        add_rect(slide, px, 3.15, pw, 1.65, NAVY, line=TEAL, line_pt=1.3, rounded=True)
        add_textbox(slide, px + 0.1, 3.30, pw - 0.2, 0.68, num, size=28, bold=True, color=RGBColor(0x80, 0xE5, 0xD5), align=PP_ALIGN.CENTER)
        add_textbox(slide, px + 0.1, 4.02, pw - 0.2, 0.65, sub, size=11.0, color=WHITE, align=PP_ALIGN.CENTER)

    add_textbox(
        slide, 0.95, 5.25, 11.4, 0.55,
        "Biso, Erika P.   •   Busilacan, Althea May T.   •   Gente, Daisyrie I.   •   Samson, Christelle Joy A.",
        size=14.5, bold=True, color=WHITE, align=PP_ALIGN.CENTER,
    )
    add_textbox(
        slide, 0.95, 5.90, 11.4, 0.85,
        "Full Statistician Verification Package (6 Raw CSVs, Reproducibility Scripts & 300-DPI Figures) Available for Audit\n"
        "Research Prototype — Not Clinically Validated for Medical Decisions",
        size=11.0, italic=True, color=RGBColor(0xB8, 0xC8, 0xDC), align=PP_ALIGN.CENTER,
    )


def build_pptx() -> str:
    prs = Presentation()
    prs.slide_width = Inches(13.333)
    prs.slide_height = Inches(7.5)
    blank = prs.slide_layouts[6]

    for s in SLIDES:
        slide = prs.slides.add_slide(blank)
        lay = s["layout"]
        if lay == "title":
            render_title_slide(slide, s)
        elif lay == "cards_3":
            render_cards_3(slide, s)
        elif lay == "comparison_problem":
            render_comparison_problem(slide, s)
        elif lay == "two_col_obj":
            render_two_col_obj(slide, s)
        elif lay == "table_sop":
            render_table_sop(slide, s)
        elif lay == "architecture":
            render_architecture(slide, s)
        elif lay == "two_col_method":
            render_two_col_cards(
                slide, s,
                "Stage 2 Model Alignment (BiomedBERT)", NAVY, ICE, s["visual_points"][:2],
                "Zero-Leakage Data Split & 3-Seed Freezing", TEAL, TEAL_LIGHT, s["visual_points"][2:],
                bottom_banner="Consistency Note: Chapters 1–3 defined Stage 2 architecturally as a fine-tuned 3-class cross-encoder; BiomedBERT instantiated Stage 2 exclusively.",
            )
        elif lay == "two_col_stats":
            render_two_col_cards(
                slide, s,
                "Stage 5 Blinded Claim-Level Judging", NAVY, ICE, s["visual_points"][:2],
                "Matched-Pairs Statistical Testing Plan", TEAL, TEAL_LIGHT, s["visual_points"][2:],
                bottom_banner="Statistical Power: N = 500 paired queries exceeds the a priori McNemar minimum (n = 194) for >95% statistical power at α = 0.05.",
            )
        elif lay == "two_col_audit":
            render_two_col_cards(
                slide, s,
                "Validated Internal Measurement Reliability", TEAL, TEAL_LIGHT, s["visual_points"][:3],
                "Transparently Disclosed Study Limitations", CORAL, CORAL_LIGHT, s["visual_points"][3:],
            )
        elif lay == "two_col_concl":
            render_two_col_cards(
                slide, s,
                "Evidence-Based Conclusions (Chapter 5)", NAVY, ICE, s["visual_points"][:4],
                "Prioritized Actionable Recommendations", TEAL, TEAL_LIGHT, s["visual_points"][4:],
            )
        elif lay == "fig_right":
            render_fig_right(slide, s)
        elif lay == "fig_bottom":
            render_fig_bottom(slide, s)
        elif lay == "table_verdict":
            render_table_verdict(slide, s)
        elif lay == "closing":
            render_closing(slide, s)
        else:
            raise ValueError(f"Unknown layout: {lay}")

        set_notes(slide, s)

    os.makedirs(os.path.dirname(OUT_PATH), exist_ok=True)
    prs.save(OUT_PATH)
    return OUT_PATH


def main():
    out = build_pptx()
    print(f"Wrote {os.path.relpath(out, ROOT)} ({os.path.getsize(out):,} bytes, {len(SLIDES)} slides w/ Presenter Notes)")


if __name__ == "__main__":
    main()

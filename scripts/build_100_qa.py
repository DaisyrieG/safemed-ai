"""Builds SafeMedAI_Final_Deliverables/Research_Defense_100_QA.docx
from qa_bank_part1.py (Q1–Q50) and qa_bank_part2.py (Q51–Q100).
"""

import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "scripts"))

from build_deliverables_lib import (
    CHARCOAL,
    MUTED,
    NAVY,
    SLATE,
    add_body,
    add_callout,
    add_h1,
    add_inline_formatted,
    add_table,
    add_title_page,
    new_document,
)
from docx.shared import Inches, Pt
from qa_bank_part1 import PART1_CATEGORIES
from qa_bank_part2 import PART2_CATEGORIES

WORD_DIR = os.path.join(ROOT, "documents", "WORD")
os.makedirs(WORD_DIR, exist_ok=True)


def build_100_qa() -> str:
    all_cats = PART1_CATEGORIES + PART2_CATEGORIES
    total_q = sum(len(qs) for _, qs in all_cats)
    assert total_q == 100, f"Expected exactly 100 questions, got {total_q}"

    doc = new_document("SafeMedAI — Research Defense: 100 Potential Questions & Answers")
    add_title_page(
        doc,
        "Research Defense Preparation Bank",
        "100 Thesis-Specific Panel Questions, Defensible Answers, and Follow-Up Responses",
        "FINALIZED FOR DEFENSE (December 2, 2026). All 100 questions and answers are strictly aligned "
        "to SafeMedAI's finalized Chapter 3-compliant Codebook v3 study (N = 500; H1, H2a, H3, H4 "
        "supported), Chapter 2 literature, Chapter 3 methodology, and completed 300-pair human label "
        "validation (κ = 0.2107 / 0.2971). Zero fabricated numbers.",
    )

    # Quick Index Table
    add_h1(doc, "Category Index (100 Questions Across 10 Defense Domains)")
    idx_rows = []
    for cat_title, qs in all_cats:
        n_tough = sum(1 for _, tag, *_ in qs if "Tough" in tag)
        n_tech = sum(1 for _, tag, *_ in qs if tag == "Technical")
        n_core = sum(1 for _, tag, *_ in qs if tag == "Core")
        idx_rows.append([cat_title, str(len(qs)), f"{n_core} Core / {n_tech} Technical / {n_tough} Tough Panel"])
    add_table(doc, ["Defense Category", "Questions", "Difficulty Mix"], idx_rows, font_size=9.0)

    add_callout(
        doc,
        "How to Study This Bank Efficiently Tonight",
        "Focus first on the **Tough Panel Challenge** questions (especially Q5, Q13, Q25 [Panel Comment #2], "
        "Q32, Q36, Q61, Q67, Q73, Q74, Q75, Q77, Q78, Q83, and Q89), then divide the 10 categories among your "
        "four groupmates according to presentation roles so every panelist question has an immediate lead speaker.",
    )

    seen_nums = []
    for cat_title, qs in all_cats:
        doc.add_page_break()
        add_h1(doc, cat_title)
        for qnum, tag, question, answer, followup in qs:
            seen_nums.append(qnum)
            # Question line
            pq = doc.add_paragraph()
            pq.paragraph_format.space_before = Pt(9)
            pq.paragraph_format.space_after = Pt(2.5)
            pq.paragraph_format.keep_with_next = True
            rq_num = pq.add_run(f"Q{qnum}. ")
            rq_num.font.name = "Calibri"
            rq_num.font.size = Pt(11.2)
            rq_num.font.bold = True
            rq_num.font.color.rgb = NAVY

            rq_tag = pq.add_run(f"[{tag}] ")
            rq_tag.font.name = "Calibri"
            rq_tag.font.size = Pt(9.5)
            rq_tag.font.bold = True
            rq_tag.font.color.rgb = SLATE

            add_inline_formatted(pq, question, base_size=11.0, base_color=NAVY, base_bold=True)

            # Answer paragraph
            pa = doc.add_paragraph()
            pa.paragraph_format.left_indent = Inches(0.22)
            pa.paragraph_format.space_after = Pt(3.5 if followup else 6.0)
            ra_lbl = pa.add_run("Answer: ")
            ra_lbl.font.name = "Calibri"
            ra_lbl.font.size = Pt(10.5)
            ra_lbl.font.bold = True
            ra_lbl.font.color.rgb = SLATE
            add_inline_formatted(pa, answer, base_size=10.5, base_color=CHARCOAL)

            # Optional follow-up box/line
            if followup:
                pf = doc.add_paragraph()
                pf.paragraph_format.left_indent = Inches(0.36)
                pf.paragraph_format.space_after = Pt(6.5)
                add_inline_formatted(pf, f"*{followup}*", base_size=9.8, base_color=MUTED)

    assert seen_nums == list(range(1, 101)), "Question numbering must be strictly 1..100"
    out = os.path.join(WORD_DIR, "Research_Defense_100_QA.docx")
    doc.save(out)
    return out


def main() -> None:
    p = build_100_qa()
    print(f"Wrote {os.path.relpath(p, ROOT)} ({os.path.getsize(p):,} bytes) — verified 100 unique Q&As (Q1..Q100)")


if __name__ == "__main__":
    main()

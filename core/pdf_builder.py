"""
pdf_builder.py — Build a PDF CV matching the reference format.
"""

import os
from datetime import date
from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.enums import TA_RIGHT, TA_JUSTIFY, TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.platypus import (
    BaseDocTemplate,
    Frame,
    HRFlowable,
    PageTemplate,
    Paragraph,
    Spacer,
    Table,
    TableStyle,
)


# ── Constants ──────────────────────────────────────────────────────────────────
BLACK = colors.HexColor("#000000")
DARK  = colors.HexColor("#1a1a1a")

PAGE_W, PAGE_H = A4
MARGIN_H = 14 * mm
MARGIN_V = 12 * mm
CONTENT_W = PAGE_W - 2 * MARGIN_H

# Bullet character + thin space — used for hanging-indent bullets
BULLET_CHAR = "&#8226;"   # •
# Width of "• " at 9.5pt Helvetica ≈ 6pt; tune here if misaligned
BULLET_INDENT = 6


# ── Styles ─────────────────────────────────────────────────────────────────────
def _styles() -> dict:
    return {
        # ── Header ────────────────────────────────────────────────────────────
        "name": ParagraphStyle(
            "name",
            fontName="Helvetica-Bold",
            fontSize=28,
            textColor=BLACK,
            leading=30,
            spaceAfter=1 * mm,
        ),
        "subtitle": ParagraphStyle(
            "subtitle",
            fontName="Helvetica-Bold",
            fontSize=9.5,
            textColor=BLACK,
            leading=13,
            spaceAfter=0.8 * mm,
        ),
        "contact": ParagraphStyle(
            "contact",
            fontName="Helvetica",
            fontSize=9,
            textColor=BLACK,
            leading=13,
            spaceAfter=0.5 * mm,
        ),
        # ── Section heading ───────────────────────────────────────────────────
        "section_heading": ParagraphStyle(
            "section_heading",
            fontName="Helvetica-Bold",
            fontSize=9.5,
            textColor=BLACK,
            leading=12,
            spaceBefore=2.5 * mm,
            spaceAfter=0.5 * mm,
        ),
        # ── Entry header (company / institution) ──────────────────────────────
        "entry_name_left": ParagraphStyle(
            "entry_name_left",
            fontName="Helvetica-Bold",
            fontSize=9.5,
            textColor=BLACK,
            leading=13,
            leftIndent=0,
        ),
        "entry_date_right": ParagraphStyle(
            "entry_date_right",
            fontName="Helvetica",
            fontSize=9.5,
            textColor=BLACK,
            leading=13,
            alignment=TA_RIGHT,
        ),
        # Job title / degree / location — NO extra spaceAfter; lines sit tight
        "entry_meta": ParagraphStyle(
            "entry_meta",
            fontName="Helvetica",
            fontSize=9.5,
            textColor=BLACK,
            leading=13,
            leftIndent=0,
            spaceAfter=0,
        ),
        # ── Bullets ───────────────────────────────────────────────────────────
        # Hanging indent: ■ sits at leftIndent=0, text wraps at BULLET_INDENT
        "bullet": ParagraphStyle(
            "bullet",
            fontName="Helvetica",
            fontSize=9.5,
            textColor=BLACK,
            leading=13,
            leftIndent=BULLET_INDENT,
            firstLineIndent=-BULLET_INDENT,
            spaceAfter=2,           # 2pt ≈ 0.7mm — very tight between bullets
            alignment=TA_LEFT,      # TA_JUSTIFY would stretch the bullet-to-text gap inconsistently
        ),
        # ── Freelance / projects ──────────────────────────────────────────────
        "proj_name": ParagraphStyle(
            "proj_name",
            fontName="Helvetica-Bold",
            fontSize=9.5,
            textColor=BLACK,
            leading=13,
            leftIndent=0,
            spaceAfter=0,
        ),
        "tech_line": ParagraphStyle(
            "tech_line",
            fontName="Helvetica-Oblique",
            fontSize=9.5,
            textColor=DARK,
            leading=13,
            leftIndent=0,
            spaceAfter=1,
        ),
        # ── Skills ────────────────────────────────────────────────────────────
        "skill_line": ParagraphStyle(
            "skill_line",
            fontName="Helvetica",
            fontSize=9.5,
            textColor=BLACK,
            leading=13,
            leftIndent=0,
            spaceAfter=2,
        ),
    }


# ── Helpers ────────────────────────────────────────────────────────────────────
def _section(story: list, styles: dict, title: str) -> None:
    story.append(Paragraph(title.upper(), styles["section_heading"]))
    story.append(HRFlowable(
        width=CONTENT_W, thickness=0.75, color=BLACK,
        spaceBefore=0, spaceAfter=1 * mm,
    ))


def _entry_header(story: list, styles: dict, left: str, right: str) -> None:
    """Company/institution name left, date right — on the same line."""
    left_col = CONTENT_W * 0.62
    right_col = CONTENT_W - left_col   # exact remainder — no float gap
    tbl = Table(
        [[Paragraph(left, styles["entry_name_left"]),
          Paragraph(right, styles["entry_date_right"])]],
        colWidths=[left_col, right_col],
        hAlign="LEFT",
    )
    tbl.setStyle(TableStyle([
        ("VALIGN",        (0, 0), (-1, -1), "TOP"),
        ("TOPPADDING",    (0, 0), (-1, -1), 0),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 0),
        ("LEFTPADDING",   (0, 0), (-1, -1), 0),
        ("RIGHTPADDING",  (0, 0), (-1, -1), 0),
    ]))
    story.append(tbl)


def _bullets(story: list, styles: dict, items: list) -> None:
    """Render bullet list. Hanging indent keeps wrapped text aligned with text start."""
    for item in items:
        story.append(Paragraph(f"{BULLET_CHAR} {item.strip()}", styles["bullet"]))


# ── Section builders ───────────────────────────────────────────────────────────
def _build_header(story: list, styles: dict, personal: dict) -> None:
    story.append(Paragraph(personal.get("name", "").upper(), styles["name"]))

    if personal.get("subtitle"):
        story.append(Paragraph(personal["subtitle"], styles["subtitle"]))

    contact = [p for p in [personal.get("phone"), personal.get("email")] if p]
    if contact:
        story.append(Paragraph(" | ".join(contact), styles["contact"]))

    social = [p for p in [
        personal.get("linkedin"), personal.get("github"), personal.get("portfolio"),
    ] if p]
    if social:
        story.append(Paragraph(" | ".join(social), styles["contact"]))

    story.append(Spacer(1, 0.5 * mm))


def _build_education(story: list, styles: dict, education: list) -> None:
    if not education:
        return
    _section(story, styles, "Education")
    for edu in education:
        _entry_header(story, styles, edu.get("institution", ""), edu.get("period", ""))
        if edu.get("degree"):
            story.append(Paragraph(edu["degree"], styles["entry_meta"]))
        if edu.get("notes"):
            story.append(Paragraph(edu["notes"], styles["entry_meta"]))


def _build_experience(story: list, styles: dict, experience: list) -> None:
    if not experience:
        return
    _section(story, styles, "Experience")
    for i, exp in enumerate(experience):
        if i > 0:
            story.append(Spacer(1, 1.5 * mm))
        _entry_header(story, styles, exp.get("company", ""), exp.get("period", ""))
        if exp.get("title"):
            story.append(Paragraph(exp["title"], styles["entry_meta"]))
        if exp.get("location"):
            story.append(Paragraph(exp["location"], styles["entry_meta"]))
        story.append(Spacer(1, 1 * mm))
        _bullets(story, styles, exp.get("highlights", []))


def _build_freelance_projects(story: list, styles: dict, projects: list) -> None:
    if not projects:
        return
    _section(story, styles, "Freelance Project")
    for i, proj in enumerate(projects):
        if i > 0:
            story.append(Spacer(1, 1.5 * mm))
        story.append(Paragraph(proj.get("name", ""), styles["proj_name"]))
        if proj.get("technologies"):
            story.append(Paragraph(
                f"Technologies: {proj['technologies']}", styles["tech_line"]
            ))
        _bullets(story, styles, proj.get("highlights", []))


def _build_courses(story: list, styles: dict, courses: list) -> None:
    if not courses:
        return
    _section(story, styles, "Courses")
    for i, course in enumerate(courses):
        if i > 0:
            story.append(Spacer(1, 1.5 * mm))
        _entry_header(story, styles, course.get("name", ""), course.get("period", ""))
        if course.get("location"):
            story.append(Paragraph(course["location"], styles["entry_meta"]))
        story.append(Spacer(1, 1 * mm))
        _bullets(story, styles, course.get("highlights", []))


def _build_skills(story: list, styles: dict, skills: dict) -> None:
    if not skills:
        return
    _section(story, styles, "Technical Skills")

    label_map = {
        "programming_languages": "Programming Languages",
        "frameworks_tools":      "Frameworks and Tools",
        "concepts":              "Concepts",
        "technical":             "Technical",
        "tools":                 "Tools",
        "soft":                  "Soft Skills",
        "languages":             "Languages",
    }
    for key, label in label_map.items():
        value = skills.get(key)
        if not value:
            continue
        if isinstance(value, list):
            value = ", ".join(value)
        story.append(Paragraph(f"<b>{label}:</b> {value}", styles["skill_line"]))


# ── Public interface ───────────────────────────────────────────────────────────
def build_pdf(cv_data: dict, output_path: str) -> str:
    Path(output_path).parent.mkdir(parents=True, exist_ok=True)

    # Use BaseDocTemplate + explicit Frame with zero padding so CONTENT_W exactly
    # matches the flowable available width. SimpleDocTemplate adds 6pt frame
    # padding on each side, which would misalign the HRFlowable divider vs tables.
    doc = BaseDocTemplate(
        output_path,
        pagesize=A4,
        leftMargin=MARGIN_H,
        rightMargin=MARGIN_H,
        topMargin=MARGIN_V,
        bottomMargin=MARGIN_V,
    )
    frame = Frame(
        MARGIN_H, MARGIN_V, CONTENT_W, PAGE_H - 2 * MARGIN_V,
        leftPadding=0, rightPadding=0, topPadding=0, bottomPadding=0,
    )
    doc.addPageTemplates([PageTemplate(id="normal", frames=[frame])])

    styles = _styles()
    story  = []

    _build_header(story, styles, cv_data.get("personal", {}))
    _build_education(story, styles, cv_data.get("education", []))
    _build_experience(story, styles, cv_data.get("experience", []))
    _build_freelance_projects(story, styles, cv_data.get("freelance_projects", []))
    _build_courses(story, styles, cv_data.get("courses", []))
    _build_skills(story, styles, cv_data.get("skills", {}))

    doc.build(story)
    return output_path


def make_output_filename(job_title: str, company_name: str, output_dir: str) -> str:
    def sanitize(text: str) -> str:
        safe = "".join(c if c.isalnum() or c in " _-" else "" for c in text)
        return safe.strip().replace(" ", "_")

    today = date.today().strftime("%Y-%m-%d")
    return os.path.join(output_dir, f"{sanitize(job_title)}_{sanitize(company_name)}_{today}.pdf")

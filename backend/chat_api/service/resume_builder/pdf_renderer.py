"""RTL Persian PDF renderer using ReportLab, Vazirmatn TTF fonts, arabic_reshaper, and python-bidi."""

from __future__ import annotations

from html import escape
import io
import os
from pathlib import Path
import re
from threading import Lock
from typing import Any

import arabic_reshaper
from bidi.algorithm import get_display
from reportlab.lib import colors
from reportlab.lib.enums import TA_LEFT, TA_RIGHT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from config import Config
from .renderer import (
    LABELS,
    contact_lines,
    date_range,
    full_name,
    non_empty,
    text_str,
)

_font_lock = Lock()
_FONT_REGULAR_NAME = "ResumeVazirmatn"
_FONT_BOLD_NAME = "ResumeVazirmatnBold"


def _shape_escaped(value: Any) -> str:
    """Shape Persian/Arabic glyphs, apply BiDi display ordering, and XML-escape for ReportLab."""
    raw = text_str(value)
    if not raw:
        return ""
    # Strip ASCII control characters that could break ReportLab XML parser
    raw = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]", "", raw)
    shaped = get_display(arabic_reshaper.reshape(raw))
    return escape(shaped)


def _is_ltr_contact(value: str) -> bool:
    return bool(re.match(r"(?:https?://|www\.|[\w.+-]+@)", value, re.IGNORECASE))


def _resolve_font_paths() -> tuple[str, str | None]:
    assets_dir = Path(__file__).resolve().parents[2] / "assets" / "fonts"
    regular_candidates = [
        Config.RESUME_FONT_PATH or os.getenv("RESUME_FONT_PATH"),
        str(assets_dir / "Vazirmatn-Regular.ttf"),
        r"C:\Windows\Fonts\tahoma.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        "/usr/share/fonts/TTF/DejaVuSans.ttf",
    ]
    bold_candidates = [
        str(assets_dir / "Vazirmatn-Bold.ttf"),
        r"C:\Windows\Fonts\tahomabd.ttf",
    ]

    regular_path = next((c for c in regular_candidates if c and Path(c).is_file()), None)
    if not regular_path:
        raise RuntimeError(
            "فونت فارسی برای تولید PDF یافت نشد. فایل Vazirmatn-Regular.ttf یا متغیر RESUME_FONT_PATH را بررسی کنید."
        )
    bold_path = next((c for c in bold_candidates if c and Path(c).is_file()), None)
    return regular_path, bold_path


def _register_fonts() -> tuple[str, str]:
    with _font_lock:
        registered = set(pdfmetrics.getRegisteredFontNames())
        regular_path, bold_path = _resolve_font_paths()
        if _FONT_REGULAR_NAME not in registered:
            pdfmetrics.registerFont(TTFont(_FONT_REGULAR_NAME, regular_path))
        if bold_path:
            if _FONT_BOLD_NAME not in registered:
                pdfmetrics.registerFont(TTFont(_FONT_BOLD_NAME, bold_path))
            return _FONT_REGULAR_NAME, _FONT_BOLD_NAME
        return _FONT_REGULAR_NAME, _FONT_REGULAR_NAME


class PdfResumeRenderer:
    """Render structured ResumeSchema dict directly to PDF bytes without calling the LLM."""

    def render(self, resume: dict[str, Any]) -> bytes:
        font_reg, font_bold = _register_fonts()
        buffer = io.BytesIO()
        doc_title = full_name(resume)
        document = SimpleDocTemplate(
            buffer,
            pagesize=A4,
            rightMargin=18 * mm,
            leftMargin=18 * mm,
            topMargin=16 * mm,
            bottomMargin=16 * mm,
            title=doc_title,
            author="Sekkeh Resume Builder",
        )

        styles = getSampleStyleSheet()
        title_style = ParagraphStyle(
            "resume-title",
            parent=styles["Title"],
            fontName=font_bold,
            fontSize=21,
            leading=28,
            textColor=colors.HexColor("#17324D"),
            alignment=TA_RIGHT,
            spaceAfter=3 * mm,
        )
        contact_rtl_style = ParagraphStyle(
            "resume-contact-rtl",
            parent=styles["Normal"],
            fontName=font_reg,
            fontSize=9,
            leading=15,
            alignment=TA_RIGHT,
            textColor=colors.HexColor("#52606D"),
            spaceAfter=1 * mm,
        )
        contact_ltr_style = ParagraphStyle(
            "resume-contact-ltr",
            parent=contact_rtl_style,
            alignment=TA_RIGHT,
        )
        heading_style = ParagraphStyle(
            "resume-heading",
            parent=styles["Heading2"],
            fontName=font_bold,
            fontSize=13,
            leading=20,
            alignment=TA_RIGHT,
            textColor=colors.HexColor("#17324D"),
            spaceBefore=4 * mm,
            spaceAfter=2 * mm,
        )
        sub_heading_style = ParagraphStyle(
            "resume-subheading",
            parent=styles["BodyText"],
            fontName=font_bold,
            fontSize=10.5,
            leading=18,
            alignment=TA_RIGHT,
            textColor=colors.HexColor("#1F2933"),
            spaceAfter=1 * mm,
        )
        body_style = ParagraphStyle(
            "resume-body",
            parent=styles["BodyText"],
            fontName=font_reg,
            fontSize=10,
            leading=18,
            alignment=TA_RIGHT,
            textColor=colors.HexColor("#1F2933"),
            spaceAfter=1.5 * mm,
        )
        small_style = ParagraphStyle(
            "resume-small",
            parent=body_style,
            fontSize=9.2,
            leading=16,
            textColor=colors.HexColor("#52606D"),
        )
        ltr_small_style = ParagraphStyle(
            "resume-ltr-small",
            parent=small_style,
            alignment=TA_LEFT,
        )

        story: list[Any] = [Paragraph(_shape_escaped(doc_title), title_style)]

        contacts = contact_lines(resume)
        if contacts:
            for item in contacts:
                if _is_ltr_contact(item):
                    story.append(Paragraph(escape(item), contact_ltr_style))
                else:
                    story.append(Paragraph(_shape_escaped(item), contact_rtl_style))
            story.append(Spacer(1, 3 * mm))

        def add_section(label: str) -> None:
            story.append(Paragraph(_shape_escaped(label), heading_style))

        def add_bullet(value: Any) -> None:
            val_text = text_str(value)
            if val_text:
                story.append(Paragraph(_shape_escaped(f"• {val_text}"), body_style))

        if text_str(resume.get("professional_summary")):
            add_section(LABELS["summary"])
            story.append(Paragraph(_shape_escaped(resume["professional_summary"]), body_style))

        if text_str(resume.get("career_objective")):
            add_section(LABELS["objective"])
            story.append(Paragraph(_shape_escaped(resume["career_objective"]), body_style))

        strengths = non_empty(resume.get("key_strengths") or [])
        if strengths:
            add_section(LABELS["strengths"])
            for st in strengths:
                add_bullet(st)

        experiences = resume.get("work_experiences") or []
        if experiences:
            add_section(LABELS["experience"])
            for item in experiences:
                if not isinstance(item, dict):
                    continue
                title_parts = non_empty([item.get("job_title"), item.get("company_name")])
                title_line = " | ".join(title_parts)
                d_range = date_range(item)
                if d_range:
                    title_line = f"{title_line} — {d_range}" if title_line else d_range
                if title_line:
                    story.append(Paragraph(_shape_escaped(title_line), sub_heading_style))
                if text_str(item.get("description")):
                    story.append(Paragraph(_shape_escaped(item["description"]), small_style))
                for val in [
                    *(item.get("key_responsibilities") or []),
                    *(item.get("achievements") or []),
                ]:
                    if text_str(val) != text_str(item.get("description")):
                        add_bullet(val)

        internships = resume.get("internships") or []
        if internships:
            add_section(LABELS["internship"])
            for item in internships:
                if not isinstance(item, dict):
                    continue
                head = " | ".join(
                    non_empty([item.get("role"), item.get("company_name"), item.get("duration")])
                )
                if head:
                    story.append(Paragraph(_shape_escaped(head), sub_heading_style))
                for val in [
                    *(item.get("responsibilities") or []),
                    *(item.get("key_learnings") or []),
                ]:
                    add_bullet(val)

        educations = resume.get("educations") or []
        if educations:
            add_section(LABELS["education"])
            for item in educations:
                if not isinstance(item, dict):
                    continue
                edu_line = " | ".join(
                    non_empty(
                        [
                            item.get("degree"),
                            item.get("field_of_study"),
                            item.get("institution_name"),
                            date_range(item),
                        ]
                    )
                )
                if edu_line:
                    story.append(Paragraph(_shape_escaped(edu_line), sub_heading_style))
                for val in [
                    *(item.get("relevant_courses") or []),
                    *(item.get("academic_projects") or []),
                    *(item.get("achievements") or []),
                ]:
                    add_bullet(val)

        skills = resume.get("skills") or []
        if skills:
            add_section(LABELS["skills"])
            rows = []
            for item in skills:
                if isinstance(item, dict) and text_str(item.get("name")):
                    rows.append(
                        [
                            Paragraph(_shape_escaped(item.get("level") or "—"), small_style),
                            Paragraph(_shape_escaped(item.get("name")), body_style),
                        ]
                    )
            if rows:
                table = Table(rows, colWidths=[50 * mm, 105 * mm], hAlign="RIGHT")
                table.setStyle(
                    TableStyle(
                        [
                            ("GRID", (0, 0), (-1, -1), 0.25, colors.HexColor("#D8DEE4")),
                            ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#F5F7F9")),
                            ("RIGHTPADDING", (0, 0), (-1, -1), 6),
                            ("LEFTPADDING", (0, 0), (-1, -1), 6),
                            ("TOPPADDING", (0, 0), (-1, -1), 5),
                            ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
                        ]
                    )
                )
                story.append(table)

        for proj_key, label_key in (("projects", "projects"), ("other_projects", "other_projects")):
            projects = resume.get(proj_key) or []
            if projects:
                add_section(LABELS[label_key])
                for proj in projects:
                    if not isinstance(proj, dict):
                        continue
                    p_head = " | ".join(non_empty([proj.get("name"), proj.get("role")]))
                    if p_head:
                        story.append(Paragraph(_shape_escaped(p_head), sub_heading_style))
                    p_desc = text_str(proj.get("description") or proj.get("problem_statement"))
                    if p_desc:
                        story.append(Paragraph(_shape_escaped(p_desc), small_style))
                    techs = non_empty(proj.get("tech_stack") or [])
                    if techs:
                        story.append(
                            Paragraph(_shape_escaped(f"فناوری‌ها: {'، '.join(techs)}"), small_style)
                        )
                    for val in [*(proj.get("key_features") or []), *(proj.get("outcomes") or [])]:
                        add_bullet(val)
                    if text_str(proj.get("url")):
                        story.append(Paragraph(escape(text_str(proj["url"])), ltr_small_style))

        certs = resume.get("certificates") or []
        if certs:
            add_section(LABELS["certificates"])
            for cert in certs:
                if isinstance(cert, dict):
                    c_text = " | ".join(
                        non_empty([cert.get("name"), cert.get("issuer"), cert.get("issue_date")])
                    )
                    if c_text:
                        add_bullet(c_text)

        for section_key, raw_values in (
            ("tools", resume.get("tools_platforms")),
            ("languages", resume.get("languages")),
            ("interests", resume.get("interests")),
        ):
            if raw_values:
                add_section(LABELS[section_key])
                for val in raw_values:
                    if isinstance(val, dict):
                        nm = text_str(val.get("name"))
                        lvl = text_str(val.get("level"))
                        add_bullet(f"{nm} — {lvl}" if lvl else nm)
                    else:
                        add_bullet(val)

        document.build(story)
        return buffer.getvalue()


def render_resume_pdf(resume: dict[str, Any]) -> bytes:
    return PdfResumeRenderer().render(resume)

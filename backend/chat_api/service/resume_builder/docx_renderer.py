"""RTL Persian DOCX (Word) renderer using python-docx (ported from intelligent-resume-builder)."""

from __future__ import annotations

import io
import re
from typing import Any

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Inches, Pt, RGBColor

from .renderer import LABELS, contact_lines, date_range, full_name, non_empty, text_str


def _rtl(paragraph) -> None:
    paragraph.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    paragraph.paragraph_format.space_after = Pt(6)
    paragraph.paragraph_format.right_indent = Inches(0)
    ppr = paragraph._p.get_or_add_pPr()
    for tag in ("w:bidi", "w:jc"):
        for element in ppr.findall(qn(tag)):
            ppr.remove(element)
    bidi = OxmlElement("w:bidi")
    bidi.set(qn("w:val"), "1")
    ppr.append(bidi)
    justification = OxmlElement("w:jc")
    justification.set(qn("w:val"), "right")
    ppr.append(justification)
    for run in paragraph.runs:
        run._r.get_or_add_rPr().append(OxmlElement("w:rtl"))
        run.font.name = "Tahoma"
        run._element.rPr.rFonts.set(qn("w:cs"), "Tahoma")


def _set_run(run, size: float = 10, bold: bool = False, color: str = "1F2933") -> None:
    run.font.name = "Tahoma"
    run._element.get_or_add_rPr().rFonts.set(qn("w:cs"), "Tahoma")
    run.font.size = Pt(size)
    run.font.bold = bold
    run.font.color.rgb = RGBColor.from_string(color)
    rtl = OxmlElement("w:rtl")
    run._element.get_or_add_rPr().append(rtl)


def _set_rtl_style(style) -> None:
    style.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    ppr = style._element.get_or_add_pPr()
    for tag in ("w:bidi", "w:jc"):
        for element in ppr.findall(qn(tag)):
            ppr.remove(element)
    bidi = OxmlElement("w:bidi")
    bidi.set(qn("w:val"), "1")
    ppr.append(bidi)
    justification = OxmlElement("w:jc")
    justification.set(qn("w:val"), "right")
    ppr.append(justification)


def _is_ltr_contact(value: str) -> bool:
    return bool(re.match(r"(?:https?://|www\.|[\w.+-]+@)", value, re.IGNORECASE))


def _set_ltr(paragraph) -> None:
    paragraph.alignment = WD_ALIGN_PARAGRAPH.LEFT
    ppr = paragraph._p.get_or_add_pPr()
    for tag in ("w:bidi", "w:jc"):
        for element in ppr.findall(qn(tag)):
            ppr.remove(element)
    justification = OxmlElement("w:jc")
    justification.set(qn("w:val"), "left")
    ppr.append(justification)


class DocxResumeRenderer:
    """Render structured ResumeSchema dict directly to RTL Word (.docx) bytes."""

    def render(self, resume: dict[str, Any]) -> bytes:
        document = Document()
        section = document.sections[0]
        section.top_margin = Inches(0.65)
        section.bottom_margin = Inches(0.65)
        section.left_margin = Inches(0.7)
        section.right_margin = Inches(0.7)

        styles = document.styles
        normal = styles["Normal"]
        normal.font.name = "Tahoma"
        normal._element.rPr.rFonts.set(qn("w:cs"), "Tahoma")
        normal.font.size = Pt(10)
        _set_rtl_style(normal)
        _set_rtl_style(styles["List Bullet"])

        title = document.add_paragraph()
        title.paragraph_format.space_after = Pt(3)
        run = title.add_run(full_name(resume))
        _set_run(run, 22, True, "17324D")
        _rtl(title)

        contacts = contact_lines(resume)
        if contacts:
            for value in contacts:
                paragraph = document.add_paragraph()
                run = paragraph.add_run(value)
                _set_run(run, 9, False, "52606D")
                if _is_ltr_contact(value):
                    rpr = run._element.get_or_add_rPr()
                    for element in rpr.findall(qn("w:rtl")):
                        rpr.remove(element)
                    _set_ltr(paragraph)
                else:
                    _rtl(paragraph)

        def heading(label: str) -> None:
            p = document.add_paragraph()
            p.paragraph_format.space_before = Pt(10)
            p.paragraph_format.space_after = Pt(4)
            _set_run(p.add_run(label), 13, True, "17324D")
            _rtl(p)

        def paragraph(
            value: str, size: float = 10, bold: bool = False, color: str = "1F2933"
        ) -> None:
            if not value:
                return
            p = document.add_paragraph(value)
            for r in p.runs:
                _set_run(r, size, bold, color)
            _rtl(p)

        def bullet(value: str) -> None:
            s = text_str(value)
            if not s:
                return
            p = document.add_paragraph(style="List Bullet")
            p.paragraph_format.left_indent = Inches(0.25)
            _set_run(p.add_run(s), 10)
            _rtl(p)

        if text_str(resume.get("professional_summary")):
            heading(LABELS["summary"])
            paragraph(text_str(resume["professional_summary"]))

        if text_str(resume.get("career_objective")):
            heading(LABELS["objective"])
            paragraph(text_str(resume["career_objective"]))

        strengths = non_empty(resume.get("key_strengths") or [])
        if strengths:
            heading(LABELS["strengths"])
            for st in strengths:
                bullet(st)

        if resume.get("work_experiences"):
            heading(LABELS["experience"])
            for item in resume["work_experiences"]:
                if not isinstance(item, dict):
                    continue
                val = " | ".join(
                    non_empty([item.get("job_title"), item.get("company_name"), date_range(item)])
                )
                if val:
                    paragraph(val, bold=True)
                if text_str(item.get("description")):
                    paragraph(text_str(item["description"]), 9, False, "52606D")
                for b_val in [
                    *(item.get("key_responsibilities") or []),
                    *(item.get("achievements") or []),
                ]:
                    if text_str(b_val) != text_str(item.get("description")):
                        bullet(b_val)

        if resume.get("internships"):
            heading(LABELS["internship"])
            for item in resume["internships"]:
                if not isinstance(item, dict):
                    continue
                head = " | ".join(
                    non_empty([item.get("role"), item.get("company_name"), item.get("duration")])
                )
                if head:
                    paragraph(head, bold=True)
                for b_val in [
                    *(item.get("responsibilities") or []),
                    *(item.get("key_learnings") or []),
                ]:
                    bullet(b_val)

        if resume.get("educations"):
            heading(LABELS["education"])
            for item in resume["educations"]:
                if not isinstance(item, dict):
                    continue
                edu_head = " | ".join(
                    non_empty(
                        [
                            item.get("degree"),
                            item.get("field_of_study"),
                            item.get("institution_name"),
                            date_range(item),
                        ]
                    )
                )
                if edu_head:
                    paragraph(edu_head, bold=True)
                for b_val in [
                    *(item.get("relevant_courses") or []),
                    *(item.get("academic_projects") or []),
                    *(item.get("achievements") or []),
                ]:
                    bullet(b_val)

        if resume.get("skills"):
            heading(LABELS["skills"])
            for item in resume["skills"]:
                if isinstance(item, dict) and text_str(item.get("name")):
                    bullet(" | ".join(non_empty([item.get("name"), item.get("level")])))

        for proj_key, label_key in (("projects", "projects"), ("other_projects", "other_projects")):
            projs = resume.get(proj_key) or []
            if projs:
                heading(LABELS[label_key])
                for proj in projs:
                    if not isinstance(proj, dict):
                        continue
                    p_head = " | ".join(non_empty([proj.get("name"), proj.get("role")]))
                    if p_head:
                        paragraph(p_head, bold=True)
                    p_desc = text_str(proj.get("description") or proj.get("problem_statement"))
                    if p_desc:
                        paragraph(p_desc, 9, False, "52606D")
                    techs = non_empty(proj.get("tech_stack") or [])
                    if techs:
                        paragraph(f"فناوری‌ها: {'، '.join(techs)}", 9, False, "52606D")
                    for b_val in [*(proj.get("key_features") or []), *(proj.get("outcomes") or [])]:
                        bullet(b_val)
                    if text_str(proj.get("url")):
                        p = document.add_paragraph(text_str(proj["url"]))
                        for r in p.runs:
                            _set_run(r, 9, False, "52606D")
                            rpr = r._element.get_or_add_rPr()
                            for el in rpr.findall(qn("w:rtl")):
                                rpr.remove(el)
                        _set_ltr(p)

        if resume.get("certificates"):
            heading(LABELS["certificates"])
            for cert in resume["certificates"]:
                if isinstance(cert, dict):
                    c_text = " | ".join(
                        non_empty([cert.get("name"), cert.get("issuer"), cert.get("issue_date")])
                    )
                    if c_text:
                        bullet(c_text)

        for key, values in [
            ("tools", resume.get("tools_platforms")),
            ("languages", resume.get("languages")),
            ("interests", resume.get("interests")),
        ]:
            if values:
                heading(LABELS[key])
                for value in values:
                    if isinstance(value, dict):
                        nm = text_str(value.get("name"))
                        lvl = text_str(value.get("level"))
                        bullet(f"{nm} — {lvl}" if lvl else nm)
                    else:
                        bullet(str(value))

        footer = section.footer.paragraphs[0]
        footer.add_run("رزومه تولیدشده توسط رزومه‌ساز هوشمند سکه")
        _rtl(footer)

        output = io.BytesIO()
        document.save(output)
        return output.getvalue()


def render_resume_docx(resume: dict[str, Any]) -> bytes:
    return DocxResumeRenderer().render(resume)

"""Clean Persian text & helper formatters for structured ResumeSchema (used by finalize & PDF)."""

from __future__ import annotations

from collections.abc import Iterable
import re
from typing import Any
from urllib.parse import unquote, urlsplit, urlunsplit

LABELS = {
    "summary": "خلاصه حرفه‌ای",
    "objective": "هدف شغلی",
    "strengths": "نقاط قوت کلیدی",
    "experience": "سوابق کاری",
    "internship": "کارآموزی",
    "education": "تحصیلات",
    "skills": "مهارت‌های تخصصی",
    "tools": "ابزارها و پلتفرم‌ها",
    "projects": "پروژه‌ها",
    "other_projects": "سایر پروژه‌ها",
    "certificates": "گواهینامه‌ها",
    "languages": "زبان‌ها",
    "interests": "علایق",
    "contact": "اطلاعات تماس",
}


def text_str(value: Any) -> str:
    return "" if value is None else str(value).strip()


def non_empty(values: Iterable[Any]) -> list[str]:
    out: list[str] = []
    for val in values:
        s = text_str(val)
        if s and val not in ([], {}):
            out.append(s)
    return out


def full_name(resume: dict[str, Any]) -> str:
    personal = resume.get("personal_info") or {}
    return (
        text_str(personal.get("full_name"))
        or " ".join(
            val
            for val in (text_str(personal.get("first_name")), text_str(personal.get("last_name")))
            if val
        )
        or "رزومه"
    )


def normalize_profile_url(value: Any, platform: str) -> str:
    """Clean URL encoding and duplicated-domain artifacts in LinkedIn/GitHub links."""
    raw = unquote(text_str(value))
    if not raw:
        return ""
    raw = re.sub(r"\s+", "", raw)
    if raw.startswith("www."):
        raw = "https://" + raw
    elif not re.match(r"^[a-z][a-z0-9+.-]*://", raw, re.IGNORECASE):
        raw = "https://" + raw

    parsed = urlsplit(raw)
    path = parsed.path
    if platform == "linkedin" and (parsed.hostname or "").lower().endswith("linkedin.com"):
        path = re.sub(r"^/(?:in/)?linkedin\.com/(?:in/)?", "/in/", path, flags=re.IGNORECASE)
    elif platform == "github" and (parsed.hostname or "").lower().endswith("github.com"):
        path = re.sub(r"^/github\.com/", "/", path, flags=re.IGNORECASE)
    return urlunsplit((parsed.scheme, parsed.netloc, path, parsed.query, parsed.fragment))


def contact_lines(resume: dict[str, Any]) -> list[str]:
    contact = resume.get("contact_info") or {}
    location = "، ".join(non_empty([contact.get("city"), contact.get("country")]))
    return non_empty(
        [
            location,
            contact.get("phone"),
            contact.get("email"),
            normalize_profile_url(contact.get("linkedin"), "linkedin"),
            normalize_profile_url(contact.get("github"), "github"),
            contact.get("website"),
        ]
    )


def _raw_date_str(raw_obj: Any) -> str:
    if isinstance(raw_obj, dict):
        return text_str(raw_obj.get("raw_value") or raw_obj.get("normalized_value"))
    return text_str(raw_obj)


def date_range(item: dict[str, Any]) -> str:
    if item.get("duration"):
        return text_str(item["duration"])
    start = text_str(item.get("start_date")) or _raw_date_str(item.get("start_date_raw"))
    end = (
        "اکنون"
        if item.get("is_current")
        else (text_str(item.get("end_date")) or _raw_date_str(item.get("end_date_raw")))
    )
    return " تا ".join(part for part in (start, end) if part)


def derive_resume_title(resume: dict[str, Any], custom_title: str | None = None) -> str:
    if custom_title and custom_title.strip():
        return custom_title.strip()[:120]

    name = full_name(resume)
    work = resume.get("work_experiences") or []
    primary_role = ""
    for job in work:
        if isinstance(job, dict) and text_str(job.get("job_title")):
            primary_role = text_str(job["job_title"])
            break

    if not primary_role:
        internships = resume.get("internships") or []
        for intern in internships:
            if isinstance(intern, dict) and text_str(intern.get("role")):
                primary_role = text_str(intern["role"])
                break

    if name != "رزومه" and primary_role:
        return f"رزومه {name} — {primary_role}"[:120]
    if name != "رزومه":
        return f"رزومه {name}"[:120]
    if primary_role:
        return f"رزومه {primary_role}"[:120]
    return "رزومه ساخته‌شده با رزومه‌ساز هوشمند"[:120]


def render_structured_resume_text(resume: dict[str, Any]) -> str:
    """
    Render structured ResumeSchema dict into clean, sectioned Persian text
    optimized for human reading, embedding generation, and ANALYZE job matching.
    """
    lines: list[str] = []

    name = full_name(resume)
    if name and name != "رزومه":
        lines.append(f"نام و نام خانوادگی: {name}")

    contacts = contact_lines(resume)
    if contacts:
        lines.append(f"{LABELS['contact']}: {' | '.join(contacts)}")

    summary = text_str(resume.get("professional_summary"))
    if summary:
        lines.extend(["", f"{LABELS['summary']}:", summary])

    objective = text_str(resume.get("career_objective"))
    if objective:
        lines.extend(["", f"{LABELS['objective']}:", objective])

    strengths = non_empty(resume.get("key_strengths") or [])
    if strengths:
        lines.extend(["", f"{LABELS['strengths']}:", "، ".join(strengths)])

    experiences = resume.get("work_experiences") or []
    if experiences:
        lines.extend(["", f"{LABELS['experience']}:"])
        for item in experiences:
            if not isinstance(item, dict):
                continue
            header_parts = non_empty([item.get("job_title"), item.get("company_name")])
            d_range = date_range(item)
            header = " در ".join(header_parts) if len(header_parts) == 2 else " ".join(header_parts)
            if d_range:
                header = f"{header} ({d_range})" if header else d_range
            if header:
                lines.append(f"- {header}")
            desc = text_str(item.get("description"))
            if desc:
                lines.append(f"  توضیحات: {desc}")
            for resp in non_empty(item.get("key_responsibilities") or []):
                if resp != desc:
                    lines.append(f"  • مسئولیت: {resp}")
            for ach in non_empty(item.get("achievements") or []):
                lines.append(f"  • دستاورد: {ach}")

    internships = resume.get("internships") or []
    if internships:
        lines.extend(["", f"{LABELS['internship']}:"])
        for item in internships:
            if not isinstance(item, dict):
                continue
            header = " | ".join(
                non_empty([item.get("role"), item.get("company_name"), item.get("duration")])
            )
            if header:
                lines.append(f"- {header}")
            for resp in non_empty(item.get("responsibilities") or []):
                lines.append(f"  • {resp}")
            for learn in non_empty(item.get("key_learnings") or []):
                lines.append(f"  • دستاورد کارآموزی: {learn}")

    educations = resume.get("educations") or []
    if educations:
        lines.extend(["", f"{LABELS['education']}:"])
        for item in educations:
            if not isinstance(item, dict):
                continue
            edu_header = " | ".join(
                non_empty(
                    [
                        item.get("degree"),
                        item.get("field_of_study"),
                        item.get("institution_name"),
                        date_range(item),
                    ]
                )
            )
            if edu_header:
                lines.append(f"- {edu_header}")
            courses = non_empty(item.get("relevant_courses") or [])
            if courses:
                lines.append(f"  دروس مرتبط: {'، '.join(courses)}")
            for proj in non_empty(item.get("academic_projects") or []):
                lines.append(f"  • پروژه دانشگاهی: {proj}")
            for ach in non_empty(item.get("achievements") or []):
                lines.append(f"  • دستاورد تحصیلی: {ach}")

    skills = resume.get("skills") or []
    if skills:
        lines.extend(["", f"{LABELS['skills']}:"])
        skill_items: list[str] = []
        for sk in skills:
            if isinstance(sk, dict) and text_str(sk.get("name")):
                nm = text_str(sk["name"])
                lvl = text_str(sk.get("level"))
                skill_items.append(f"{nm} ({lvl})" if lvl else nm)
            elif isinstance(sk, str) and sk.strip():
                skill_items.append(sk.strip())
        if skill_items:
            lines.append("، ".join(skill_items))

    tools = non_empty(resume.get("tools_platforms") or [])
    if tools:
        lines.extend(["", f"{LABELS['tools']}:", "، ".join(tools)])

    for proj_key, label_key in (("projects", "projects"), ("other_projects", "other_projects")):
        projs = resume.get(proj_key) or []
        if projs:
            lines.extend(["", f"{LABELS[label_key]}:"])
            for proj in projs:
                if not isinstance(proj, dict):
                    continue
                p_head = " | ".join(non_empty([proj.get("name"), proj.get("role")]))
                if p_head:
                    lines.append(f"- {p_head}")
                p_desc = text_str(proj.get("description") or proj.get("problem_statement"))
                if p_desc:
                    lines.append(f"  {p_desc}")
                techs = non_empty(proj.get("tech_stack") or [])
                if techs:
                    lines.append(f"  فناوری‌ها: {'، '.join(techs)}")
                for feat in non_empty(proj.get("key_features") or []):
                    lines.append(f"  • قابلیت: {feat}")
                for out in non_empty(proj.get("outcomes") or []):
                    lines.append(f"  • نتیجه: {out}")
                if proj.get("url"):
                    lines.append(f"  لینک: {text_str(proj['url'])}")

    certs = resume.get("certificates") or []
    if certs:
        lines.extend(["", f"{LABELS['certificates']}:"])
        for cert in certs:
            if not isinstance(cert, dict):
                continue
            c_line = " | ".join(
                non_empty([cert.get("name"), cert.get("issuer"), cert.get("issue_date"), cert.get("url")])
            )
            if c_line:
                lines.append(f"- {c_line}")

    languages = resume.get("languages") or []
    if languages:
        lines.extend(["", f"{LABELS['languages']}:"])
        for lang in languages:
            if isinstance(lang, dict) and text_str(lang.get("name")):
                nm = text_str(lang["name"])
                lvl = text_str(lang.get("level"))
                lines.append(f"- {nm} ({lvl})" if lvl else f"- {nm}")

    interests = non_empty(resume.get("interests") or [])
    if interests:
        lines.extend(["", f"{LABELS['interests']}:", "، ".join(interests)])

    rendered = "\n".join(lines).strip()
    return rendered or name

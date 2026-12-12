"""Database-backed session management for multi-worker Gunicorn deployment."""

from __future__ import annotations

from copy import deepcopy
from datetime import datetime, timedelta, timezone
import re
from typing import Any, Callable
from uuid import uuid4

from flask import current_app

from config import Config
from ...extensions import db
from ...models.resume import Resume
from ...models.resume_builder_session import ResumeBuilderSession
from .extractor import ResumeLLMExtractor
from .gap_analyzer import analyze_gaps
from .merger import merge_resume_data
from .normalizer import clean_text
from .docx_renderer import render_resume_docx
from .pdf_renderer import render_resume_pdf
from .question_generator import (
    select_next_question,
    update_question_history_on_answer,
)
from .renderer import (
    derive_resume_title,
    full_name,
    normalize_profile_url,
    render_structured_resume_text,
)
from .schemas import ResumeSchema


class SessionNotFoundError(Exception):
    """Session does not exist, has expired, or belongs to another user."""


class ResumeNotOwnedError(Exception):
    """Imported Resume does not exist or belongs to another user."""


class SessionConflictError(Exception):
    """Concurrent update conflict detected on the same session."""


def _cfg_int(key: str, default: int) -> int:
    try:
        if key in current_app.config:
            return int(current_app.config[key])
    except RuntimeError:
        pass
    return int(getattr(Config, key, default))


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


def _as_utc(dt: datetime | None) -> datetime | None:
    if dt is None:
        return None
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def _is_session_expired(session: ResumeBuilderSession, now: datetime | None = None) -> bool:
    check_now = now or _utc_now()
    expires_at = _as_utc(session.expires_at)
    return expires_at is not None and expires_at <= check_now


def _purge_expired_for_user(user_id: int) -> None:
    now = _utc_now()
    expired_rows = (
        ResumeBuilderSession.query.filter(
            ResumeBuilderSession.user_id == user_id,
            ResumeBuilderSession.expires_at <= now,
        ).all()
    )
    if expired_rows:
        for row in expired_rows:
            db.session.delete(row)
        db.session.commit()


def serialize_session(session: ResumeBuilderSession) -> dict[str, Any]:
    gaps = dict(session.gaps or {})
    deficiencies = list(gaps.get("deficiencies") or [])
    current_q = session.current_question
    next_q_text = current_q.get("text") if isinstance(current_q, dict) else None
    is_complete = session.status in ("completed", "finalized") or next_q_text is None

    return {
        "session_id": session.session_id,
        "status": session.status,
        "is_complete": is_complete,
        "version": session.version,
        "raw_text": session.raw_text,
        "normalized_text": session.normalized_text,
        "structured_data": session.structured_data or ResumeSchema().model_dump(mode="json"),
        "gaps": gaps,
        "deficiencies": deficiencies,
        "coverage_score": float(gaps.get("coverage_score", 0.0)),
        "coverage_graph": gaps.get("graph"),
        "current_question": current_q,
        "next_question": next_q_text,
        "qa_history": list(session.qa_history or []),
        "messages": list(session.messages or []),
        "question_count": int(session.question_count or 0),
        "max_questions": _cfg_int("RESUME_BUILDER_MAX_QUESTIONS", 8),
        "resume_id": session.resume_id,
        "rendered_preview": render_structured_resume_text(session.structured_data or {}),
        "created_at": _as_utc(session.created_at).isoformat() if session.created_at else None,
        "updated_at": _as_utc(session.updated_at).isoformat() if session.updated_at else None,
        "expires_at": _as_utc(session.expires_at).isoformat() if session.expires_at else None,
    }


def get_session_for_user(session_id: str, user_id: int) -> ResumeBuilderSession:
    session = ResumeBuilderSession.query.filter_by(
        session_id=session_id,
        user_id=user_id,
    ).first()
    if session is None:
        raise SessionNotFoundError("Session not found")

    if _is_session_expired(session):
        db.session.delete(session)
        db.session.commit()
        raise SessionNotFoundError("Session expired")

    return session


def _query_for_update(session_id: str, user_id: int) -> ResumeBuilderSession | None:
    query = ResumeBuilderSession.query.filter_by(session_id=session_id, user_id=user_id)
    if db.engine.dialect.name == "postgresql":
        query = query.with_for_update()
    return query.first()


def create_session(
    *,
    user_id: int,
    raw_text: str | None = None,
    resume_id: int | None = None,
    llm_fn: Callable[..., str] | None = None,
) -> dict[str, Any]:
    _purge_expired_for_user(user_id)

    imported_text = ""
    source_resume_id: int | None = None
    if resume_id is not None:
        owned_resume = Resume.query.filter_by(id=resume_id, user_id=user_id).first()
        if not owned_resume:
            raise ResumeNotOwnedError("Resume not found")
        imported_text = (owned_resume.content or "").strip()
        source_resume_id = owned_resume.id

    user_raw = (raw_text or "").strip()
    if imported_text and user_raw:
        combined_raw = f"{imported_text}\n\n{user_raw}"
    elif imported_text:
        combined_raw = imported_text
    else:
        combined_raw = user_raw

    max_input = _cfg_int("RESUME_BUILDER_MAX_INPUT_CHARS", 20000)
    if not combined_raw:
        raise ValueError("متن ورودی نمی‌تواند خالی باشد.")
    if len(combined_raw) > max_input:
        raise ValueError(f"طول متن ورودی از حد مجاز ({max_input} کاراکتر) بیشتر است.")

    normalized = clean_text(combined_raw)
    if not normalized:
        raise ValueError("متن ورودی پس از نرمال‌سازی خالی است.")

    # Release read transaction before external LLM call
    db.session.rollback()

    extractor = ResumeLLMExtractor(llm_fn=llm_fn)
    extracted_schema = extractor.extract(normalized)
    structured_dict = extracted_schema.model_dump(mode="json")

    gaps = analyze_gaps(extracted_schema, normalized, previous_score=0.0)
    max_questions = _cfg_int("RESUME_BUILDER_MAX_QUESTIONS", 8)

    next_q = select_next_question(
        gaps.get("deficiencies", []),
        gaps.get("deficiency_codes", []),
        qa_history=[],
        asked_deficiency_codes=[],
        asked_deficiencies=[],
        max_questions=max_questions,
    )

    qa_history: list[dict[str, Any]] = []
    asked_codes: list[str] = []
    asked_defs: list[str] = []
    messages: list[dict[str, str]] = [{"role": "user", "content": combined_raw}]

    if next_q:
        q_entry = {
            "text": next_q["text"],
            "question_text": next_q["text"],
            "question_code": next_q.get("question_code"),
            "priority": next_q.get("priority", "medium"),
            "source_deficiency": next_q.get("source_deficiency"),
            "answered": False,
            "answer": None,
        }
        qa_history.append(q_entry)
        if next_q.get("question_code"):
            asked_codes.append(str(next_q["question_code"]))
        if next_q.get("source_deficiency"):
            asked_defs.append(str(next_q["source_deficiency"]))
        messages.append({"role": "assistant", "content": next_q["text"]})
        status = "collecting"
    else:
        messages.append({"role": "assistant", "content": "رزومه شما با موفقیت تکمیل شد."})
        status = "completed"

    ttl = _cfg_int("RESUME_BUILDER_SESSION_TTL_SECONDS", 86400)
    now = _utc_now()
    session = ResumeBuilderSession(
        session_id=str(uuid4()),
        user_id=user_id,
        status=status,
        version=1,
        raw_text=combined_raw,
        normalized_text=normalized,
        conversation_text=normalized,
        conversation_summary="",
        structured_data=structured_dict,
        gaps=gaps,
        current_question=next_q,
        qa_history=qa_history,
        messages=messages,
        asked_deficiencies=asked_defs,
        asked_deficiency_codes=asked_codes,
        suppressed_facts=[],
        question_count=len(qa_history),
        resume_id=source_resume_id,
        created_at=now,
        updated_at=now,
        expires_at=now + timedelta(seconds=ttl),
    )
    db.session.add(session)
    db.session.commit()
    return serialize_session(session)


def submit_answer(
    *,
    session_id: str,
    user_id: int,
    answer: str,
    llm_fn: Callable[..., str] | None = None,
) -> dict[str, Any]:
    max_input = _cfg_int("RESUME_BUILDER_MAX_INPUT_CHARS", 20000)
    clean_raw_answer = (answer or "").strip()
    if not clean_raw_answer:
        raise ValueError("متن پاسخ نمی‌تواند خالی باشد.")
    if len(clean_raw_answer) > max_input:
        raise ValueError(f"طول پاسخ از حد مجاز ({max_input} کاراکتر) بیشتر است.")

    session = get_session_for_user(session_id, user_id)
    expected_version = int(session.version or 1)
    prior_structured = deepcopy(session.structured_data or {})
    prior_gaps = deepcopy(session.gaps or {})
    prior_question = deepcopy(session.current_question)
    prior_qa_history = deepcopy(session.qa_history or [])
    prior_messages = deepcopy(session.messages or [])
    prior_asked_defs = list(session.asked_deficiencies or [])
    prior_asked_codes = list(session.asked_deficiency_codes or [])
    prior_conv_text = session.conversation_text or session.normalized_text or ""

    normalized_answer = clean_text(clean_raw_answer)
    if not normalized_answer:
        raise ValueError("پاسخ پس از نرمال‌سازی خالی است.")

    # Release DB connection before long LLM request
    db.session.rollback()

    last_q_text = prior_question.get("text") if isinstance(prior_question, dict) else None
    extractor = ResumeLLMExtractor(llm_fn=llm_fn)
    incoming_schema = extractor.extract(
        normalized_answer,
        current_resume=prior_structured,
        last_question=last_q_text,
    )

    merged_schema = merge_resume_data(
        prior_structured,
        incoming_schema,
        previous_question=prior_question,
        raw_answer=normalized_answer,
    )
    merged_dict = merged_schema.model_dump(mode="json")

    updated_conv_text = (
        f"{prior_conv_text}\n{normalized_answer}".strip()
        if prior_conv_text
        else normalized_answer
    )
    previous_score = float(prior_gaps.get("coverage_score", 0.0))
    gaps = analyze_gaps(merged_schema, updated_conv_text, previous_score=previous_score)

    updated_history = update_question_history_on_answer(
        prior_qa_history,
        prior_question,
        gaps.get("deficiency_codes", []),
        clean_raw_answer,
    )

    max_questions = _cfg_int("RESUME_BUILDER_MAX_QUESTIONS", 8)
    next_q = select_next_question(
        gaps.get("deficiencies", []),
        gaps.get("deficiency_codes", []),
        qa_history=updated_history,
        asked_deficiency_codes=prior_asked_codes,
        asked_deficiencies=prior_asked_defs,
        max_questions=max_questions,
    )

    new_messages = list(prior_messages)
    new_messages.append({"role": "user", "content": clean_raw_answer})
    new_asked_codes = list(prior_asked_codes)
    new_asked_defs = list(prior_asked_defs)

    if next_q:
        updated_history.append(
            {
                "text": next_q["text"],
                "question_text": next_q["text"],
                "question_code": next_q.get("question_code"),
                "priority": next_q.get("priority", "medium"),
                "source_deficiency": next_q.get("source_deficiency"),
                "answered": False,
                "answer": None,
            }
        )
        if next_q.get("question_code"):
            new_asked_codes.append(str(next_q["question_code"]))
        if next_q.get("source_deficiency"):
            new_asked_defs.append(str(next_q["source_deficiency"]))
        new_messages.append({"role": "assistant", "content": next_q["text"]})
        next_status = "collecting"
    else:
        new_messages.append({"role": "assistant", "content": "رزومه شما با موفقیت تکمیل شد."})
        next_status = "completed"

    # Re-acquire row with FOR UPDATE + optimistic version check
    locked = _query_for_update(session_id, user_id)
    if locked is None or _is_session_expired(locked):
        if locked is not None:
            db.session.delete(locked)
            db.session.commit()
        raise SessionNotFoundError("Session not found or expired")

    if int(locked.version or 1) != expected_version:
        db.session.rollback()
        raise SessionConflictError("Concurrent update conflict on session")

    ttl = _cfg_int("RESUME_BUILDER_SESSION_TTL_SECONDS", 86400)
    now = _utc_now()
    locked.version = expected_version + 1
    locked.status = next_status
    locked.normalized_text = normalized_answer
    locked.conversation_text = updated_conv_text
    locked.structured_data = merged_dict
    locked.gaps = gaps
    locked.current_question = next_q
    locked.qa_history = updated_history
    locked.messages = new_messages
    locked.asked_deficiencies = new_asked_defs
    locked.asked_deficiency_codes = new_asked_codes
    locked.question_count = len(updated_history)
    locked.updated_at = now
    locked.expires_at = now + timedelta(seconds=ttl)

    db.session.commit()
    return serialize_session(locked)


def finalize_session(
    *,
    session_id: str,
    user_id: int,
    title: str | None = None,
) -> dict[str, Any]:
    """Render clean Persian resume text and save to resumes table without calling the LLM."""
    locked = _query_for_update(session_id, user_id)
    if locked is None or _is_session_expired(locked):
        if locked is not None:
            db.session.delete(locked)
            db.session.commit()
        raise SessionNotFoundError("Session not found")

    structured = locked.structured_data or {}
    final_title = derive_resume_title(structured, custom_title=title)
    final_content = render_structured_resume_text(structured)
    if not final_content.strip():
        raise ValueError("اطلاعات کافی برای ساخت متن نهایی رزومه وجود ندارد.")

    # Create a new Resume record in resumes table (or update if already finalized in this session)
    resume_record: Resume | None = None
    if locked.status == "finalized" and locked.resume_id:
        resume_record = Resume.query.filter_by(id=locked.resume_id, user_id=user_id).first()

    if resume_record is not None:
        resume_record.title = final_title[:120]
        resume_record.content = final_content
        resume_record.updated_at = _utc_now()
    else:
        resume_record = Resume(
            user_id=user_id,
            title=final_title[:120],
            content=final_content,
        )
        db.session.add(resume_record)
        db.session.flush()

    now = _utc_now()
    ttl = _cfg_int("RESUME_BUILDER_SESSION_TTL_SECONDS", 86400)
    locked.resume_id = resume_record.id
    locked.status = "finalized"
    locked.version = int(locked.version or 1) + 1
    locked.updated_at = now
    locked.expires_at = now + timedelta(seconds=ttl)

    db.session.commit()

    return {
        "resume": {
            "id": resume_record.id,
            "title": resume_record.title,
            "content": resume_record.content,
            "created_at": resume_record.created_at.isoformat() if resume_record.created_at else None,
            "updated_at": resume_record.updated_at.isoformat() if resume_record.updated_at else None,
        },
        "session": serialize_session(locked),
    }


def export_session_json(*, session_id: str, user_id: int) -> dict[str, Any]:
    """Export structured session data as JSON without calling the LLM."""
    session = get_session_for_user(session_id, user_id)
    resume_copy = deepcopy(session.structured_data or ResumeSchema().model_dump(mode="json"))
    contact = resume_copy.get("contact_info")
    if isinstance(contact, dict):
        for field, platform in (("linkedin", "linkedin"), ("github", "github")):
            if contact.get(field):
                contact[field] = normalize_profile_url(contact[field], platform)

    gaps = deepcopy(session.gaps or {})
    return {
        "session_id": session.session_id,
        "resume": resume_copy,
        "analysis": gaps,
        "graph": gaps.get("graph"),
        "rendered_text": render_structured_resume_text(resume_copy),
    }


def sanitize_filename_stem(value: str, fallback: str) -> str:
    cleaned = re.sub(r'[\\/:*?"<>|\x00-\x1f]+', "-", (value or "").strip())
    cleaned = re.sub(r"\s+", "-", cleaned).strip("-.")
    return cleaned[:80] or fallback


def export_session_pdf(*, session_id: str, user_id: int) -> tuple[bytes, str, str]:
    """Render PDF bytes directly from stored structured session data without calling the LLM."""
    session = get_session_for_user(session_id, user_id)
    resume_data = session.structured_data or ResumeSchema().model_dump(mode="json")
    pdf_bytes = render_resume_pdf(resume_data)

    safe_session = re.sub(r"[^A-Za-z0-9_-]", "", session.session_id)[:36] or "session"
    ascii_filename = f"resume-{safe_session}.pdf"
    person = full_name(resume_data)
    utf8_stem = sanitize_filename_stem(
        f"رزومه-{person}" if person and person != "رزومه" else ascii_filename[:-4],
        ascii_filename[:-4],
    )
    utf8_filename = f"{utf8_stem}.pdf"
    return pdf_bytes, ascii_filename, utf8_filename


def export_session_docx(*, session_id: str, user_id: int) -> tuple[bytes, str, str]:
    """Render DOCX bytes directly from stored structured session data without calling the LLM."""
    session = get_session_for_user(session_id, user_id)
    resume_data = session.structured_data or ResumeSchema().model_dump(mode="json")
    docx_bytes = render_resume_docx(resume_data)

    safe_session = re.sub(r"[^A-Za-z0-9_-]", "", session.session_id)[:36] or "session"
    ascii_filename = f"resume-{safe_session}.docx"
    person = full_name(resume_data)
    utf8_stem = sanitize_filename_stem(
        f"رزومه-{person}" if person and person != "رزومه" else ascii_filename[:-5],
        ascii_filename[:-5],
    )
    utf8_filename = f"{utf8_stem}.docx"
    return docx_bytes, ascii_filename, utf8_filename


def delete_session(*, session_id: str, user_id: int) -> None:
    session = ResumeBuilderSession.query.filter_by(
        session_id=session_id,
        user_id=user_id,
    ).first()
    if session is None:
        raise SessionNotFoundError("Session not found")
    if _is_session_expired(session):
        db.session.delete(session)
        db.session.commit()
        raise SessionNotFoundError("Session expired")

    db.session.delete(session)
    db.session.commit()

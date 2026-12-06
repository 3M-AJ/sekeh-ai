"""Conversational Resume Builder engine for Chat Mode (mode='resume_builder').

Powered by the complete intelligent-resume-builder pipeline:
- PersianTextNormalizer (Hazm + contact/URL preservation)
- UnifiedResumeAgent (single-turn structured extraction + RFC6902 JSON-pointer edits + memory summary + questioning)
- EntityResolver & smart merging + direct-answer fallbacks
- 5-node weighted GapAnalyzer (personal_info, education, work_experience, projects, interactive_skills)
- Non-repeating QuestionGenerator fallback (up to 8 questions)
- Structured form updates (zero-LLM validation & live coverage recalculation)
- JSON, RTL Persian PDF, and RTL Persian DOCX (Word) exports
- Idempotent finalize/save into Sekeh's 'My Resumes' (resumes table)
"""

from __future__ import annotations

from copy import deepcopy
from datetime import datetime, timezone
import re
from typing import Any

from flask import current_app

from config import Config
from ..extensions import db
from ..models.chat import Chat
from ..models.message import Message
from ..models.resume import Resume
from .draft_service import get_or_create_context
from .qom_llm import qom_chat
from .resume_builder.docx_renderer import render_resume_docx
from .resume_builder.extractor import (
    LLMExtractionError,
    LLMServiceError,
    LLMTimeoutError,
    ResumeLLMExtractor,
)
from .resume_builder.gap_analyzer import analyze_gaps
from .resume_builder.merger import (
    apply_answer_fallback,
    apply_operations,
    merge_dict_preserve,
)
from .resume_builder.normalizer import clean_text
from .resume_builder.pdf_renderer import render_resume_pdf
from .resume_builder.question_generator import (
    normalize_question_key,
    select_next_question,
    update_question_history_on_answer,
)
from .resume_builder.renderer import (
    derive_resume_title,
    full_name,
    normalize_profile_url,
    render_structured_resume_text,
)
from .resume_builder.schemas import ResumeSchema
from .resume_builder.unified_agent import UnifiedResumeAgent


class ResumeInfoIncompleteError(ValueError):
    """Not enough information to save a resume (legacy message: RESUME_INFO_INCOMPLETE)."""

    error_key = "resume.infoIncomplete"

    def __init__(self, message: str = "RESUME_INFO_INCOMPLETE"):
        super().__init__(message)


class ResumeInvalidOutputError(RuntimeError):
    """LLM returned unusable output (legacy message: RESUME_BUILDER_INVALID_OUTPUT)."""

    error_key = "resume.invalidLlmOutput"

    def __init__(self, message: str = "RESUME_BUILDER_INVALID_OUTPUT"):
        super().__init__(message)


def _cfg_int(key: str, default: int) -> int:
    try:
        if key in current_app.config:
            return int(current_app.config[key])
    except RuntimeError:
        pass
    return int(getattr(Config, key, default))


def _default_structured_data() -> dict[str, Any]:
    return ResumeSchema().model_dump(mode="json")


def _has_any_resume_content(structured: dict[str, Any]) -> bool:
    if not isinstance(structured, dict):
        return False
    pi = structured.get("personal_info") or {}
    ci = structured.get("contact_info") or {}
    return any(
        [
            pi.get("full_name"),
            pi.get("first_name"),
            pi.get("last_name"),
            ci.get("email"),
            ci.get("phone"),
            ci.get("city"),
            structured.get("professional_summary"),
            structured.get("career_objective"),
            structured.get("key_strengths"),
            structured.get("work_experiences"),
            structured.get("internships"),
            structured.get("educations"),
            structured.get("skills"),
            structured.get("tools_platforms"),
            structured.get("projects"),
            structured.get("other_projects"),
            structured.get("certificates"),
            structured.get("languages"),
            structured.get("interests"),
        ]
    )


def _first_unblocked_deficiency(
    deficiencies: list[str],
    codes: list[str],
    blocked: set[str],
) -> tuple[str | None, str | None]:
    for idx, deficiency in enumerate(deficiencies):
        code = codes[idx] if idx < len(codes) else None
        if code is None or code not in blocked:
            return deficiency, code
    return None, None


def _build_resume_card(resume: Resume) -> dict[str, Any]:
    return {
        "resume_id": resume.id,
        "title": resume.title,
        "download_url": f"/api/resumes/{resume.id}/download",
        "actions": [
            {
                "type": "download_resume",
                "label": "دانلود رزومه",
                "url": f"/api/resumes/{resume.id}/download",
            },
            {
                "type": "search_jobs_with_resume",
                "label": "جستجوی شغل با این رزومه",
                "resume_id": resume.id,
            },
        ],
    }


def _sanitize_filename_stem(value: str, fallback: str) -> str:
    cleaned = re.sub(r'[\\/:*?"<>|\x00-\x1f]+', "-", (value or "").strip())
    cleaned = re.sub(r"\s+", "-", cleaned).strip("-.")
    return cleaned[:80] or fallback


def build_public_resume_builder_state(chat: Chat) -> dict[str, Any]:
    """Build the frontend-facing Resume Builder state for a chat (coverage, 5-node graph, form data, gaps)."""
    ctx = chat.workflow_context
    state = dict(ctx.resume_builder_state_json or {}) if ctx else {}

    raw_structured = state.get("structured_data")
    if not isinstance(raw_structured, dict) or not raw_structured:
        structured = _default_structured_data()
    else:
        try:
            structured = ResumeSchema.model_validate(raw_structured).model_dump(mode="json")
        except Exception:
            structured = _default_structured_data()

    gaps = state.get("gaps")
    if not isinstance(gaps, dict) or "graph" not in gaps:
        conv_text = str(state.get("conversation_text") or "")
        gaps = analyze_gaps(structured, conv_text, previous_score=0.0)

    deficiencies = list(gaps.get("deficiencies") or [])
    coverage_score = float(gaps.get("coverage_score", 0.0))
    coverage_graph = gaps.get("graph")
    current_q = state.get("current_question")
    next_q_text = (
        current_q.get("text")
        if isinstance(current_q, dict)
        else (str(state.get("next_question") or "").strip() or None)
    )
    qa_history = list(state.get("qa_history") or [])
    max_questions = _cfg_int("RESUME_BUILDER_MAX_QUESTIONS", 8)
    status = chat.workflow_status or state.get("status") or "collecting"

    return {
        "status": status,
        "saved_resume_id": state.get("saved_resume_id"),
        "structured_data": structured,
        "resume_data": structured,
        "gaps": gaps,
        "deficiencies": deficiencies,
        "coverage_score": coverage_score,
        "coverage_graph": coverage_graph,
        "current_question": current_q,
        "next_question": next_q_text,
        "qa_history": qa_history,
        "question_count": int(state.get("question_count", len(qa_history))),
        "max_questions": max_questions,
        "is_complete": status in ("completed", "ready", "awaiting_confirmation") or (
            _has_any_resume_content(structured) and next_q_text is None
        ),
        "has_content": _has_any_resume_content(structured),
        "rendered_preview": render_structured_resume_text(structured) if _has_any_resume_content(structured) else "",
        "conversation_summary": str(state.get("conversation_summary") or ""),
    }


def render_resume_text(resume_data: dict[str, Any]) -> str:
    """Render structured resume fields into clean Persian text."""
    try:
        validated = ResumeSchema.model_validate(
            ResumeLLMExtractor.normalize_common_model_shape(resume_data)
        ).model_dump(mode="json")
        return render_structured_resume_text(validated)
    except Exception:
        return render_structured_resume_text(resume_data or {})


def update_chat_resume_structured_data(
    *,
    chat: Chat,
    user_id: int,
    structured_data: dict[str, Any],
) -> dict[str, Any]:
    """Directly update structured_data from frontend forms, validate, and recalculate coverage without LLM."""
    if not isinstance(structured_data, dict):
        raise ValueError("داده‌های رزومه باید یک شیء JSON معتبر باشد.")

    normalized_shape = ResumeLLMExtractor.normalize_common_model_shape(structured_data)
    validated_schema = ResumeSchema.model_validate(normalized_shape)
    validated_dict = validated_schema.model_dump(mode="json")

    ctx = get_or_create_context(chat)
    state = dict(ctx.resume_builder_state_json or {})

    # Include form-entered company/institution names in provenance text so direct form edits
    # aren't flagged as hallucinations.
    extra_provenance: list[str] = []
    for job in validated_schema.work_experiences:
        if job.company_name:
            extra_provenance.append(job.company_name)
    for edu in validated_schema.educations:
        if edu.institution_name:
            extra_provenance.append(edu.institution_name)

    conv_text = str(state.get("conversation_text") or "")
    for token in extra_provenance:
        if token.casefold() not in conv_text.casefold():
            conv_text = f"{conv_text}\n{token}".strip()

    # Recalculate fresh coverage (allow score to reflect edits accurately, up or down)
    gaps = analyze_gaps(validated_schema, conv_text, previous_score=0.0)

    state["structured_data"] = validated_dict
    state["resume_data"] = validated_dict
    state["gaps"] = gaps
    state["conversation_text"] = conv_text
    ctx.resume_builder_state_json = state

    derived = derive_resume_title(validated_dict)
    if derived and chat.title in ("New Chat", "گفتگوی جدید", "رزومه‌ساز"):
        chat.title = derived[:60]
    chat.updated_at = datetime.now(timezone.utc)
    db.session.commit()

    return build_public_resume_builder_state(chat)


def export_chat_resume_json(*, chat: Chat) -> dict[str, Any]:
    """Export structured chat resume data as JSON (matching intelligent-resume-builder contract)."""
    public_state = build_public_resume_builder_state(chat)
    resume_copy = deepcopy(public_state["structured_data"])
    contact = resume_copy.get("contact_info")
    if isinstance(contact, dict):
        for field, platform in (("linkedin", "linkedin"), ("github", "github")):
            if contact.get(field):
                contact[field] = normalize_profile_url(contact[field], platform)

    gaps = deepcopy(public_state["gaps"] or {})
    return {
        "chat_id": chat.chat_id,
        "resume": resume_copy,
        "analysis": gaps,
        "graph": gaps.get("graph"),
        "rendered_text": render_structured_resume_text(resume_copy),
    }


def export_chat_resume_pdf(*, chat: Chat) -> tuple[bytes, str, str]:
    """Render RTL Persian PDF directly from chat's structured resume data."""
    public_state = build_public_resume_builder_state(chat)
    resume_data = public_state["structured_data"]
    pdf_bytes = render_resume_pdf(resume_data)

    ascii_filename = f"resume-chat-{chat.chat_id}.pdf"
    person = full_name(resume_data)
    utf8_stem = _sanitize_filename_stem(
        f"رزومه-{person}" if person and person != "رزومه" else f"resume-chat-{chat.chat_id}",
        f"resume-chat-{chat.chat_id}",
    )
    return pdf_bytes, ascii_filename, f"{utf8_stem}.pdf"


def export_chat_resume_docx(*, chat: Chat) -> tuple[bytes, str, str]:
    """Render RTL Persian Word (.docx) directly from chat's structured resume data."""
    public_state = build_public_resume_builder_state(chat)
    resume_data = public_state["structured_data"]
    docx_bytes = render_resume_docx(resume_data)

    ascii_filename = f"resume-chat-{chat.chat_id}.docx"
    person = full_name(resume_data)
    utf8_stem = _sanitize_filename_stem(
        f"رزومه-{person}" if person and person != "رزومه" else f"resume-chat-{chat.chat_id}",
        f"resume-chat-{chat.chat_id}",
    )
    return docx_bytes, ascii_filename, f"{utf8_stem}.docx"


def handle_resume_builder_turn(
    *,
    chat: Chat,
    user_id: int,
    action: str,
    content: str,
    edited_resume_data: dict[str, Any] | None = None,
    import_resume_id: int | None = None,
    custom_title: str | None = None,
) -> dict[str, Any]:
    """Execute one turn of the intelligent Resume Builder inside a Sekeh chat."""
    ctx = get_or_create_context(chat)
    state = dict(ctx.resume_builder_state_json or {})

    raw_structured = state.get("structured_data")
    if not isinstance(raw_structured, dict) or not raw_structured:
        current_structured = _default_structured_data()
    else:
        try:
            current_structured = ResumeSchema.model_validate(raw_structured).model_dump(mode="json")
        except Exception:
            current_structured = _default_structured_data()

    # ------------------------------------------------------------
    # Confirm & Save Resume to 'My Resumes' (idempotent)
    # ------------------------------------------------------------
    if action == "confirm_resume":
        existing_resume_id = state.get("saved_resume_id")
        if chat.workflow_status == "ready" and existing_resume_id and not edited_resume_data:
            existing_resume = Resume.query.filter_by(
                id=existing_resume_id, user_id=user_id
            ).first()
            if existing_resume:
                card = _build_resume_card(existing_resume)
                existing_msg = (
                    Message.query.filter_by(chat_id=chat.chat_id, role="assistant")
                    .order_by(Message.message_id.desc())
                    .first()
                )
                return {
                    "replayed": True,
                    "user_message": None,
                    "bot_message": existing_msg,
                    "text": existing_msg.content if existing_msg else "رزومه شما آماده است.",
                    "resume_ready": card,
                    "resume_builder_state": build_public_resume_builder_state(chat),
                    "workflow_status": "ready",
                }

        merged_dict = current_structured
        if edited_resume_data:
            norm_edit = ResumeLLMExtractor.normalize_common_model_shape(edited_resume_data)
            merged_dict = merge_dict_preserve(current_structured, norm_edit, overwrite_scalars=True)
            merged_dict = ResumeSchema.model_validate(merged_dict).model_dump(mode="json")

        if not _has_any_resume_content(merged_dict):
            raise ResumeInfoIncompleteError()

        final_title = derive_resume_title(merged_dict, custom_title=custom_title)
        rendered_content = render_structured_resume_text(merged_dict)
        if not rendered_content.strip():
            raise ResumeInfoIncompleteError()

        user_msg = Message(
            chat_id=chat.chat_id,
            content=content or "تایید و ذخیره رزومه",
            role="user",
        )
        db.session.add(user_msg)

        resume_record: Resume | None = None
        if existing_resume_id:
            resume_record = Resume.query.filter_by(
                id=existing_resume_id, user_id=user_id
            ).first()

        if resume_record is not None:
            resume_record.title = final_title[:120]
            resume_record.content = rendered_content
            resume_record.updated_at = datetime.now(timezone.utc)
        else:
            resume_record = Resume(
                user_id=user_id,
                title=final_title[:120],
                content=rendered_content,
            )
            db.session.add(resume_record)
            db.session.flush()

        card = _build_resume_card(resume_record)
        assistant_text = (
            f"رزومه شما با موفقیت در «رزومه‌های من» ذخیره شد!\n\nعنوان: **{resume_record.title}**\n"
            "می‌توانید فایل PDF، Word یا JSON رزومه را دانلود کنید یا مستقیماً با همین رزومه جستجوی شغل را شروع کنید."
        )
        bot_msg = Message(
            chat_id=chat.chat_id,
            content=assistant_text,
            role="assistant",
            meta_json={
                "resume_card": card,
                "resume_data": merged_dict,
            },
        )
        db.session.add(bot_msg)

        state["structured_data"] = merged_dict
        state["resume_data"] = merged_dict
        state["saved_resume_id"] = resume_record.id
        state["status"] = "ready"
        ctx.resume_builder_state_json = state
        ctx.selected_resume_id = resume_record.id
        chat.workflow_status = "ready"
        if chat.title in ("New Chat", "گفتگوی جدید", "رزومه‌ساز"):
            chat.title = final_title[:60]
        chat.updated_at = datetime.now(timezone.utc)

        db.session.commit()

        return {
            "replayed": False,
            "user_message": user_msg,
            "bot_message": bot_msg,
            "text": assistant_text,
            "resume_ready": card,
            "resume_builder_state": build_public_resume_builder_state(chat),
            "workflow_status": "ready",
        }

    # ------------------------------------------------------------
    # Conversational Intelligent Resume Builder Turn
    # ------------------------------------------------------------
    imported_text = ""
    if import_resume_id is not None:
        owned = Resume.query.filter_by(id=import_resume_id, user_id=user_id).first()
        if owned and owned.content:
            imported_text = owned.content.strip()

    raw_user_text = (content or "").strip()
    if imported_text and raw_user_text:
        combined_raw = f"{imported_text}\n\n{raw_user_text}"
    elif imported_text:
        combined_raw = imported_text
    else:
        combined_raw = raw_user_text

    if not combined_raw:
        raise ValueError("متن پیام نمی‌تواند خالی باشد.")

    normalized = clean_text(combined_raw)
    if not normalized:
        raise ValueError("متن ورودی پس از نرمال‌سازی خالی است.")

    prior_gaps = deepcopy(state.get("gaps") or {})
    prior_question = deepcopy(state.get("current_question"))
    prior_qa_history = deepcopy(state.get("qa_history") or [])
    prior_asked_defs = list(state.get("asked_deficiencies") or [])
    prior_asked_codes = list(state.get("asked_deficiency_codes") or [])
    prior_suppressed = list(state.get("suppressed_facts") or [])
    prior_ops_history = list(state.get("operation_history") or [])
    prior_conv_summary = str(state.get("conversation_summary") or "")
    prior_conv_text = str(state.get("conversation_text") or "")

    recent_db_msgs = (
        Message.query.filter_by(chat_id=chat.chat_id)
        .order_by(Message.created_at.asc(), Message.message_id.asc())
        .all()
    )
    recent_messages = [
        {"role": m.role, "content": m.content}
        for m in recent_db_msgs[-8:]
    ]

    # Release DB read transaction before external LLM call
    db.session.rollback()

    agent = UnifiedResumeAgent(llm_fn=qom_chat)
    try:
        result = agent.invoke(
            user_message=normalized,
            current_resume=current_structured,
            conversation_summary=prior_conv_summary,
            recent_messages=recent_messages,
            previous_questions=prior_qa_history,
            deficiencies=list(prior_gaps.get("deficiencies") or []),
            suppressed_facts=prior_suppressed,
        )
    except (LLMTimeoutError, LLMServiceError, LLMExtractionError) as exc:
        raise ResumeInvalidOutputError(str(exc)) from exc

    # Merge extracted data + apply JSON-pointer operations + answer fallbacks
    base_dict = ResumeSchema.model_validate(current_structured).model_dump(mode="json")
    if result.extracted_resume:
        merged_dict = merge_dict_preserve(base_dict, result.extracted_resume)
        if result.extracted_resume.get("professional_summary"):
            merged_dict["professional_summary"] = result.extracted_resume["professional_summary"]
    else:
        merged_dict = base_dict

    if result.operations:
        merged_dict = apply_operations(merged_dict, result.operations)

    # Re-normalize & validate after operations
    merged_dict = ResumeLLMExtractor.normalize_common_model_shape(merged_dict)
    resume_schema = ResumeSchema.model_validate(merged_dict)
    if prior_question:
        resume_schema = apply_answer_fallback(resume_schema, prior_question, normalized)
    final_structured = resume_schema.model_dump(mode="json")

    updated_conv_text = (
        f"{prior_conv_text}\n{normalized}".strip() if prior_conv_text else normalized
    )
    previous_score = float(prior_gaps.get("coverage_score", 0.0))
    # If user explicitly removed fields via operations, let score recalculate accurately
    has_remove_op = any(
        str(op.get("op", "")).lower() == "remove" for op in result.operations
    )
    gaps = analyze_gaps(
        resume_schema,
        updated_conv_text,
        previous_score=0.0 if has_remove_op else previous_score,
    )

    updated_history = update_question_history_on_answer(
        prior_qa_history,
        prior_question,
        gaps.get("deficiency_codes", []),
        raw_user_text or combined_raw,
    )

    max_questions = _cfg_int("RESUME_BUILDER_MAX_QUESTIONS", 8)
    deficiencies = list(gaps.get("deficiencies") or [])
    deficiency_codes = list(gaps.get("deficiency_codes") or [])

    blocked_codes = set(prior_asked_codes)
    blocked_codes.update(
        str(item["question_code"])
        for item in updated_history
        if item.get("question_code") and not item.get("answered", False)
    )
    seen_texts = {
        normalize_question_key(str(item.get("question_text") or item.get("text") or ""))
        for item in updated_history
        if item.get("question_text") or item.get("text")
    }

    next_q: dict[str, Any] | None = None
    if len(updated_history) < max_questions and deficiencies:
        # Prefer the LLM's contextual next_question if non-duplicate
        if result.next_question and normalize_question_key(result.next_question) not in seen_texts:
            src_def, src_code = _first_unblocked_deficiency(
                deficiencies, deficiency_codes, blocked_codes
            )
            next_q = {
                "text": result.next_question,
                "priority": "medium",
                "source_deficiency": src_def,
                "question_code": src_code,
            }
        else:
            next_q = select_next_question(
                deficiencies,
                deficiency_codes,
                qa_history=updated_history,
                asked_deficiency_codes=prior_asked_codes,
                asked_deficiencies=prior_asked_defs,
                max_questions=max_questions,
            )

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

    # Determine workflow_status
    if chat.workflow_status == "ready" and state.get("saved_resume_id"):
        next_status = "ready"
    elif next_q is None:
        next_status = "awaiting_confirmation"
    elif (
        result.next_question
        and "پیش‌نویس رزومه" in result.next_question
        and _has_any_resume_content(final_structured)
    ):
        next_status = "awaiting_confirmation"
    else:
        next_status = "collecting"

    assistant_text = (
        next_q["text"]
        if next_q
        else "اطلاعاتت ثبت شد؛ رزومه‌ات آماده بررسی، ذخیره در «رزومه‌های من» و دریافت با فرمت‌های PDF، Word و JSON است."
    )

    new_suppressed = prior_suppressed + [
        str(op.get("path"))
        for op in result.operations
        if str(op.get("op", "")).lower() == "remove" and op.get("path")
    ]
    new_ops_history = prior_ops_history + list(result.operations)

    # Re-fetch chat & context in a fresh transaction for atomic commit
    chat = db.session.get(Chat, chat.chat_id)
    ctx = get_or_create_context(chat)

    user_msg = Message(
        chat_id=chat.chat_id,
        content=raw_user_text or "ایمپورت رزومه ذخیره شده",
        role="user",
    )
    db.session.add(user_msg)

    meta_payload: dict[str, Any] = {
        "resume_builder_status": next_status,
        "coverage_score": gaps["coverage_score"],
    }
    if next_status == "awaiting_confirmation" and _has_any_resume_content(final_structured):
        meta_payload["resume_preview"] = {
            "resume_data": final_structured,
            "rendered_text": render_structured_resume_text(final_structured),
        }

    bot_msg = Message(
        chat_id=chat.chat_id,
        content=assistant_text,
        role="assistant",
        meta_json=meta_payload,
    )
    db.session.add(bot_msg)

    new_state = dict(ctx.resume_builder_state_json or {})
    new_state.update(
        {
            "status": next_status,
            "structured_data": final_structured,
            "resume_data": final_structured,
            "gaps": gaps,
            "current_question": next_q,
            "next_question": next_q["text"] if next_q else None,
            "qa_history": updated_history,
            "question_count": len(updated_history),
            "asked_deficiencies": new_asked_defs,
            "asked_deficiency_codes": new_asked_codes,
            "suppressed_facts": new_suppressed,
            "operation_history": new_ops_history,
            "conversation_summary": result.memory_summary or prior_conv_summary,
            "conversation_text": updated_conv_text,
            "normalized_text": normalized,
        }
    )
    ctx.resume_builder_state_json = new_state
    chat.workflow_status = next_status
    derived_title = derive_resume_title(final_structured)
    if (
        derived_title
        and derived_title != "رزومه ساخته‌شده با رزومه‌ساز هوشمند"
        and chat.title in ("New Chat", "گفتگوی جدید", "رزومه‌ساز")
    ):
        chat.title = derived_title[:60]
    chat.updated_at = datetime.now(timezone.utc)

    db.session.commit()

    return {
        "replayed": False,
        "user_message": user_msg,
        "bot_message": bot_msg,
        "text": assistant_text,
        "resume_preview": meta_payload.get("resume_preview"),
        "resume_builder_state": build_public_resume_builder_state(chat),
        "workflow_status": next_status,
    }

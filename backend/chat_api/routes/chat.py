from datetime import datetime, timezone
from flask import Blueprint, request
from flask_jwt_extended import jwt_required
from flasgger import swag_from

from ..extensions import db
from chat_api.models import Chat, CHAT_MODES
from chat_api.models.workflow import WorkflowOperation
from ..service.docs_path import doc
from ..service.draft_service import (
    build_draft_payload,
    get_accessible_job,
    get_or_create_context,
    get_owned_resume,
    validate_source_search_chat,
)
from ..service.idempotency import begin_idempotency, complete_idempotency, fail_idempotency
from ..service.pii_sanitizer import is_usable_resume_text
from ..utils.chat_utils import chat_brief, current_user_id, get_chat_if_owner
from ..utils.response_utils import api_ok, api_error_from_key

chat_bp = Blueprint("chat", __name__)

ALLOWED_CREATE_FIELDS = {
    "general": {"mode", "title"},
    "resume_builder": {"mode", "title"},
    "job_search": {"mode", "title", "resume_id"},
    "interview": {"mode", "title", "job_id", "resume_id", "source_search_chat_id"},
}


def _parse_json_object_optional():
    """
    Parse optional JSON body.
    - Empty body -> ({}, None)
    - Malformed JSON or non-dict JSON -> (None, error_message)
    """
    raw = request.get_data(as_text=True) or ""
    if not raw.strip():
        return {}, None
    parsed = request.get_json(silent=True)
    if parsed is None:
        return None, "malformed JSON request body"
    if not isinstance(parsed, dict):
        return None, "request body must be a JSON object"
    return parsed, None


def _source_chat_error_key(message, status):
    """Map validate_source_search_chat() failures to catalog error keys."""
    if status == 404:
        return "validation.sourceChatNotFound"
    if message and "job_search chat" in message:
        return "validation.sourceChatWrongMode"
    return "validation.jobNotInSourceChat"


def _parse_positive_int(val, field_name: str):
    if isinstance(val, bool) or not isinstance(val, int) or val <= 0:
        return None, f"{field_name} must be a positive integer"
    return val, None


@chat_bp.route("/chats", methods=["GET"])
@swag_from(doc("chat", "get_chats.yml"))
@jwt_required()
def get_chats():
    user_id = current_user_id()

    chats = (
        db.session.query(Chat)
        .filter(Chat.user_id == user_id)
        .order_by(Chat.updated_at.desc(), Chat.chat_id.desc())
        .all()
    )

    data = {"chats": [chat_brief(c) for c in chats]}
    return api_ok(data=data, message="ok", http_status=200)


@chat_bp.route("/chats", methods=["POST"])
@swag_from(doc("chat", "create_chats.yml"))
@jwt_required()
def create_chat():
    user_id = current_user_id()

    body, json_err = _parse_json_object_optional()
    if json_err:
        return api_error_from_key("validation.invalidJson", error=json_err)

    raw_mode = body.get("mode", "general")
    if not isinstance(raw_mode, str) or raw_mode not in CHAT_MODES:
        return api_error_from_key(
            "validation.invalidMode",
            error=f"invalid mode; allowed values: {', '.join(CHAT_MODES)}",
        )
    mode = raw_mode

    # Reject fields incompatible with the selected mode
    allowed_fields = ALLOWED_CREATE_FIELDS[mode]
    extra_fields = [k for k in body.keys() if k not in allowed_fields]
    if extra_fields:
        return api_error_from_key(
            "validation.incompatibleFields",
            error=f"fields not allowed for mode '{mode}': {', '.join(sorted(extra_fields))}",
        )

    # Validate source_search_chat_id requires job_id
    if mode == "interview" and "source_search_chat_id" in body and body.get("source_search_chat_id") is not None:
        if body.get("job_id") is None:
            return api_error_from_key("validation.provenanceRequiresJob")

    # Legacy general chat does not require Idempotency-Key
    if mode == "general":
        title = (body.get("title") or "New Chat").strip() if isinstance(body.get("title"), str) else "New Chat"
        title = (title or "New Chat")[:60]
        chat = Chat(
            user_id=user_id,
            title=title,
            mode="general",
            workflow_status="active",
            draft_version=1,
        )
        db.session.add(chat)
        db.session.commit()
        return api_ok(data={"chat": chat_brief(chat)}, message="chat created", http_status=201)

    # Specialized modes require Idempotency-Key
    idem_key = (request.headers.get("Idempotency-Key") or "").strip()
    if not idem_key:
        return api_error_from_key("validation.idempotencyKeyRequired")
    if len(idem_key) > 128:
        return api_error_from_key("validation.idempotencyKeyTooLong")

    idem_state, idem_rec = begin_idempotency(
        user_id=user_id,
        scope="create_chat",
        scope_target="global",
        idempotency_key=idem_key,
        payload=body,
    )
    if idem_state == "conflict":
        return api_error_from_key("chat.idempotencyConflict")
    if idem_state == "in_progress":
        return api_error_from_key("chat.createInProgress")
    if idem_state == "replay" and idem_rec.response_json:
        return api_ok(
            data=idem_rec.response_json,
            message="chat created",
            http_status=idem_rec.http_status or 201,
        )

    # Validate attachments at creation time (without executing any LLM/embedding/billing side effects)
    selected_resume = None
    selected_job = None
    source_search_chat_id = None

    try:
        if "resume_id" in body and body["resume_id"] is not None:
            rid, err = _parse_positive_int(body["resume_id"], "resume_id")
            if err:
                fail_idempotency(idem_rec, http_status=400)
                return api_error_from_key("validation.invalidResumeId", error=err)
            selected_resume = get_owned_resume(rid, user_id)
            if not selected_resume:
                fail_idempotency(idem_rec, http_status=404)
                return api_error_from_key("chat.resumeNotFound")
            if not is_usable_resume_text(selected_resume.content):
                fail_idempotency(idem_rec, http_status=400)
                return api_error_from_key("chat.unusableResume")

        if "job_id" in body and body["job_id"] is not None:
            jid, err = _parse_positive_int(body["job_id"], "job_id")
            if err:
                fail_idempotency(idem_rec, http_status=400)
                return api_error_from_key("validation.invalidJobId", error=err)
            selected_job = get_accessible_job(jid)
            if not selected_job:
                fail_idempotency(idem_rec, http_status=404)
                return api_error_from_key("chat.jobNotFound")

        if "source_search_chat_id" in body and body["source_search_chat_id"] is not None:
            src_id, err = _parse_positive_int(body["source_search_chat_id"], "source_search_chat_id")
            if err:
                fail_idempotency(idem_rec, http_status=400)
                return api_error_from_key("validation.invalidProvenanceId", error=err)
            ok, prov_err, prov_status = validate_source_search_chat(
                src_id, selected_job.job_id, user_id
            )
            if not ok:
                fail_idempotency(idem_rec, http_status=prov_status)
                return api_error_from_key(
                    _source_chat_error_key(prov_err, prov_status),
                    error=prov_err,
                )
            source_search_chat_id = src_id

        # Derive safe non-PII default title
        custom_title = (body.get("title") or "").strip() if isinstance(body.get("title"), str) else ""
        if custom_title:
            chat_title = custom_title[:60]
        elif mode == "resume_builder":
            chat_title = "رزومه‌ساز"
        elif mode == "job_search":
            chat_title = (
                f"جستجو با {selected_resume.title}"[:60]
                if selected_resume
                else "جستجوی شغل"
            )
        else:  # interview
            chat_title = (
                f"مصاحبه: {selected_job.job_title or 'موقعیت شغلی'}"[:60]
                if selected_job
                else "مصاحبه آزمایشی"
            )

        initial_status = "collecting" if mode == "resume_builder" else "draft"

        chat = Chat(
            user_id=user_id,
            title=chat_title,
            mode=mode,
            workflow_status=initial_status,
            draft_version=1,
        )
        db.session.add(chat)
        db.session.flush()

        ctx = get_or_create_context(chat)
        if selected_resume:
            ctx.selected_resume_id = selected_resume.id
        if selected_job:
            ctx.selected_job_id = selected_job.job_id
            ctx.job_source = "catalog"
        if source_search_chat_id:
            ctx.source_search_chat_id = source_search_chat_id
        if mode == "resume_builder":
            ctx.resume_builder_state_json = {"status": "collecting", "resume_data": {}}

        db.session.flush()

        response_data = {
            "chat": chat_brief(chat),
            "draft": build_draft_payload(chat, user_id),
        }
        complete_idempotency(
            idem_rec,
            http_status=201,
            response_json=response_data,
            commit=False,
        )
        db.session.commit()
        return api_ok(data=response_data, message="chat created", http_status=201)
    except Exception:
        db.session.rollback()
        try:
            fail_idempotency(idem_rec, http_status=500)
        except Exception:
            pass
        return api_error_from_key("chat.createFailed")


@chat_bp.route("/chats/<int:chat_id>/draft", methods=["PATCH"])
@swag_from(doc("chat", "update_draft.yml"))
@jwt_required()
def update_chat_draft(chat_id):
    user_id = current_user_id()
    chat = get_chat_if_owner(chat_id, user_id)
    if not chat:
        return api_error_from_key("chat.notFound")

    mode = chat.mode or "general"
    if mode not in ("job_search", "interview"):
        return api_error_from_key("chat.modeNotDraftable")

    if chat.workflow_status != "draft":
        return api_error_from_key("chat.alreadyStarted")

    active_op = WorkflowOperation.query.filter_by(
        chat_id=chat.chat_id, status="processing"
    ).first()
    if active_op:
        return api_error_from_key("chat.operationInProgress")

    body, json_err = _parse_json_object_optional()
    if json_err or not body:
        return api_error_from_key(
            "validation.invalidJson",
            error=json_err or "request body is required",
        )

    allowed = {"draft_version", "resume_id"} if mode == "job_search" else {"draft_version", "resume_id", "job_id"}
    extra = [k for k in body.keys() if k not in allowed]
    if extra:
        return api_error_from_key(
            "validation.incompatibleFields",
            error=f"fields not allowed in {mode} draft: {', '.join(sorted(extra))}",
        )

    client_version = body.get("draft_version")
    if isinstance(client_version, bool) or not isinstance(client_version, int):
        return api_error_from_key("validation.draftVersionRequired")

    if client_version != (chat.draft_version or 1):
        return api_error_from_key(
            "chat.draftVersionConflict",
            data={"chat": chat_brief(chat), "draft": build_draft_payload(chat, user_id)},
        )

    ctx = get_or_create_context(chat)

    if "resume_id" in body:
        if body["resume_id"] is None:
            ctx.selected_resume_id = None
        else:
            rid, err = _parse_positive_int(body["resume_id"], "resume_id")
            if err:
                return api_error_from_key("validation.invalidResumeId", error=err)
            resume = get_owned_resume(rid, user_id)
            if not resume:
                return api_error_from_key("chat.resumeNotFound")
            if not is_usable_resume_text(resume.content):
                return api_error_from_key("chat.unusableResume")
            ctx.selected_resume_id = resume.id

    if mode == "interview" and "job_id" in body:
        if body["job_id"] is None:
            ctx.selected_job_id = None
            ctx.job_source = None
            ctx.source_search_chat_id = None
        else:
            jid, err = _parse_positive_int(body["job_id"], "job_id")
            if err:
                return api_error_from_key("validation.invalidJobId", error=err)
            job = get_accessible_job(jid)
            if not job:
                return api_error_from_key("chat.jobNotFound")
            if ctx.selected_job_id != job.job_id:
                # Changing the posting clears old card provenance
                ctx.source_search_chat_id = None
            ctx.selected_job_id = job.job_id
            ctx.job_source = "catalog"

    chat.draft_version = (chat.draft_version or 1) + 1
    chat.updated_at = datetime.now(timezone.utc)
    db.session.commit()

    return api_ok(
        data={
            "chat": chat_brief(chat),
            "draft": build_draft_payload(chat, user_id),
        },
        message="draft updated",
        http_status=200,
    )


@chat_bp.route("/chats/<int:chat_id>", methods=["DELETE"])
@swag_from(doc("chat", "delete_chats.yml"))
@jwt_required()
def delete_chat(chat_id):
    user_id = current_user_id()

    chat = get_chat_if_owner(chat_id, user_id)

    if not chat:
        return api_error_from_key("chat.notFound")

    db.session.delete(chat)
    db.session.commit()

    return api_ok(data=None, message="chat deleted", http_status=200)


@chat_bp.route("/chats/<int:chat_id>/title", methods=["PATCH"])
@swag_from(doc("chat", "update_chat_title.yml"))
@jwt_required()
def update_chat_title(chat_id):
    user_id = current_user_id()

    chat = get_chat_if_owner(chat_id, user_id)

    if not chat:
        return api_error_from_key("chat.notFound")

    data = request.get_json(silent=True) or {}
    new_title = (data.get("title") or "").strip()

    if not new_title:
        return api_error_from_key("validation.entryRequired", params={"entry": "title"})
    if len(new_title) > 60:
        return api_error_from_key(
            "validation.entryTooLong", params={"entry": "title", "max": 60}
        )

    chat.title = new_title
    db.session.commit()

    data = {"chat": chat_brief(chat)}
    return api_ok(data=data, message="chat title updated", http_status=200)

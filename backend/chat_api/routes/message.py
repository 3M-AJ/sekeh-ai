from datetime import datetime, timezone
from flask import Blueprint, Response, current_app, request, stream_with_context
from flask_jwt_extended import jwt_required
from flasgger import swag_from

from config import Config
from ..extensions import db
from chat_api.models import Chat, Message
from chat_api.models.job_card import JobCard
from chat_api.models.workflow import WorkflowOperation
from ..service.billing import (
    BillingConfigError,
    InsufficientCoinsError,
    PriceChangedError,
    capture_reservation,
    get_job_search_billing_info,
    release_reservation,
    reserve_coins,
    verify_price_confirmation,
)
from ..service.docs_path import doc
from ..service.draft_service import (
    build_draft_payload,
    get_accessible_job,
    get_or_create_context,
    get_owned_resume,
)
from ..service.idempotency import begin_idempotency, complete_idempotency, fail_idempotency
from ..service.job_search import SearchInfrastructureError, execute_job_search
from ..service.message_stream import stream_bot_reply
from ..service.mock_interview import (
    InterviewModelError,
    build_public_interview_state,
    handle_interview_turn,
    start_interview,
)
from ..service.pii_sanitizer import (
    is_link_only_text,
    is_placeholder_text,
    is_usable_resume_text,
    is_valid_search_input,
    sanitize_contact_pii,
)
from ..service.qom_llm import chunk_text
from ..service.resume_builder import handle_resume_builder_turn
from ..service.title_gen import generate_chat_title
from ..utils.chat_utils import chat_brief, current_user_id, get_chat_if_owner
from ..utils.message_utils import message_dto, sse
from ..utils.response_utils import api_ok, api_error

message_bp = Blueprint("message", __name__)


def _cfg_int(key: str, default: int) -> int:
    try:
        if key in current_app.config:
            return int(current_app.config[key])
    except RuntimeError:
        pass
    return int(getattr(Config, key, default))


def _sse_response(generator):
    return Response(
        stream_with_context(generator),
        mimetype="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no",
        },
    )


def _replay_sse_events(payload: dict):
    """Emit a committed SSE sequence from stored idempotency payload."""
    if payload.get("meta"):
        yield sse("meta", payload["meta"])
    if payload.get("jobs") is not None:
        yield sse("jobs", payload["jobs"])
    if payload.get("interview_state") is not None:
        yield sse("interview_state", payload["interview_state"])
    text_body = payload.get("text") or ""
    for part in chunk_text(text_body, chunk_size=220):
        yield sse("content", {"delta": part})
    if payload.get("resume_ready") is not None:
        yield sse("resume_ready", payload["resume_ready"])
    if payload.get("done"):
        yield sse("done", payload["done"])


def message_dto_list(messages: list) -> list:
    result = []
    for m in messages:
        dto = message_dto(m)
        if m.role == "assistant":
            card_row = JobCard.query.filter_by(message_id=m.message_id).first()
            if card_row:
                dto["job_cards"] = card_row.cards_json
                dto["is_marked"] = card_row.is_marked
            else:
                dto["job_cards"] = None
                dto["is_marked"] = False
        result.append(dto)
    return result


@message_bp.route("/chats/<int:chat_id>/messages", methods=["GET"])
@swag_from(doc("message", "get_messages.yml"))
@jwt_required()
def get_messages(chat_id):
    user_id = current_user_id()
    chat = get_chat_if_owner(chat_id, user_id)
    if not chat:
        return api_error("chat not found", 404, code="CHAT_NOT_FOUND")

    messages = (
        Message.query.filter_by(chat_id=chat_id)
        .order_by(Message.created_at.asc(), Message.message_id.asc())
        .all()
    )

    data = {
        "chat": chat_brief(chat),
        "messages": message_dto_list(messages),
    }

    mode = chat.mode or "general"
    ctx = chat.workflow_context

    if mode != "general":
        if chat.workflow_status in ("draft", "collecting"):
            data["draft"] = build_draft_payload(chat, user_id)
        if mode == "interview" and ctx and ctx.interview_state_json:
            data["interview_state"] = build_public_interview_state(
                ctx.interview_state_json, chat.workflow_status
            )
            if ctx.snapshot_json and ctx.snapshot_json.get("job"):
                data["interview_job"] = {
                    "title": ctx.snapshot_json["job"].get("title"),
                    "company_name": ctx.snapshot_json["job"].get("company_name"),
                    "source": ctx.snapshot_json["job"].get("source"),
                    "job_id": ctx.snapshot_json["job"].get("job_id"),
                }
        if mode == "resume_builder" and ctx and ctx.resume_builder_state_json:
            rb_state = ctx.resume_builder_state_json
            data["resume_builder_state"] = {
                "status": chat.workflow_status,
                "saved_resume_id": rb_state.get("saved_resume_id"),
                "resume_data": rb_state.get("resume_data"),
            }

        latest_op = (
            WorkflowOperation.query.filter_by(chat_id=chat.chat_id)
            .order_by(WorkflowOperation.operation_id.desc())
            .first()
        )
        if latest_op:
            data["latest_operation"] = latest_op.to_dict()

    return api_ok(data=data, message="ok", http_status=200)


@message_bp.route("/chats/<int:chat_id>/messages", methods=["POST"])
@swag_from(doc("message", "create_message.yml"))
@jwt_required()
def create_message(chat_id):
    user_id = current_user_id()
    chat = get_chat_if_owner(chat_id, user_id)
    if not chat:
        return api_error("chat not found", 404, code="CHAT_NOT_FOUND")

    body = request.get_json(silent=True)
    if body is None or not isinstance(body, dict):
        return api_error("request body must be a valid JSON object", 400, code="INVALID_JSON")

    # Enforce global input length limits before mode dispatch
    max_input = _cfg_int("MAX_INPUT_CHARS", 12000)
    max_resume = _cfg_int("MAX_RESUME_TEXT_CHARS", 12000)
    raw_content = body.get("content")
    if raw_content is not None and not isinstance(raw_content, str):
        return api_error("content must be a string", 400, code="INVALID_CONTENT")
    content = (raw_content or "").strip()
    if len(content) > max_input:
        return api_error(f"content exceeds max length ({max_input} chars)", 400, code="INPUT_TOO_LONG")

    raw_resume_text = body.get("resume_text")
    if raw_resume_text is not None and not isinstance(raw_resume_text, str):
        return api_error("resume_text must be a string", 400, code="INVALID_RESUME_TEXT")
    resume_text = (raw_resume_text or "").strip()
    if len(resume_text) > max_resume:
        return api_error(f"resume_text exceeds max length ({max_resume} chars)", 400, code="INPUT_TOO_LONG")

    mode = chat.mode or "general"

    # ============================================================
    # LEGACY GENERAL CHAT (preserves original contract)
    # ============================================================
    if mode == "general":
        if not content:
            return api_error("content is required", 400, code="CONTENT_REQUIRED")

        user_msg = Message(chat_id=chat_id, content=content, role="user")
        db.session.add(user_msg)

        title_changed = False
        if not chat.title or chat.title in ("New Chat", "چت جدید", "گفتگوی جدید"):
            new_title = generate_chat_title(content)
            if new_title and new_title != chat.title:
                chat.title = new_title
                title_changed = True

        db.session.commit()

        return _sse_response(
            stream_bot_reply(chat, user_msg, content, user_id, title_changed)
        )

    # ============================================================
    # SPECIALIZED MODES: Idempotency & concurrency guards
    # ============================================================
    idem_key = (request.headers.get("Idempotency-Key") or "").strip()
    if not idem_key:
        return api_error(
            "Idempotency-Key header is required for specialized chat operations",
            400,
            code="IDEMPOTENCY_KEY_REQUIRED",
        )
    if len(idem_key) > 128:
        return api_error("Idempotency-Key is too long", 400, code="INVALID_IDEMPOTENCY_KEY")

    idem_state, idem_rec = begin_idempotency(
        user_id=user_id,
        scope="chat_message",
        scope_target=str(chat_id),
        idempotency_key=idem_key,
        payload=body,
    )
    if idem_state == "conflict":
        return api_error(
            "Idempotency-Key was already used with a different payload",
            409,
            code="IDEMPOTENCY_CONFLICT",
        )
    if idem_state == "in_progress":
        return api_error(
            "An operation with this Idempotency-Key is currently in progress",
            409,
            data={"recovery_url": f"/api/chats/{chat_id}/messages"},
            code="IN_PROGRESS",
        )
    if idem_state == "replay" and idem_rec.response_json:
        return _sse_response(_replay_sse_events(idem_rec.response_json))
    if idem_state == "failed_retryable":
        return api_error(
            "The previous operation with this Idempotency-Key failed. Submit an explicit retry with a new Idempotency-Key.",
            409,
            data={"recovery_url": f"/api/chats/{chat_id}/messages"},
            code="PREVIOUS_OPERATION_FAILED",
        )

    # Reject overlapping processing operation on the same chat even with a different key
    active_op = WorkflowOperation.query.filter_by(
        chat_id=chat_id, status="processing"
    ).first()
    if active_op:
        fail_idempotency(idem_rec, http_status=409)
        return api_error(
            "Another operation is currently in progress on this chat",
            409,
            data={
                "operation_id": active_op.operation_id,
                "recovery_url": f"/api/chats/{chat_id}/messages",
            },
            code="OPERATION_IN_PROGRESS",
        )

    if mode == "resume_builder":
        return _handle_resume_builder_post(chat, user_id, body, content, idem_key, idem_rec)
    if mode == "job_search":
        return _handle_job_search_post(chat, user_id, body, content, resume_text, idem_key, idem_rec)
    if mode == "interview":
        return _handle_interview_post(chat, user_id, body, content, resume_text, idem_key, idem_rec)

    fail_idempotency(idem_rec, http_status=400)
    return api_error("unsupported chat mode", 400, code="INVALID_MODE")


# ============================================================
# MODE 1: RESUME BUILDER HANDLER
# ============================================================
def _handle_resume_builder_post(chat, user_id, body, content, idem_key, idem_rec):
    action = (body.get("action") or "message").strip()
    if action not in ("message", "confirm_resume"):
        fail_idempotency(idem_rec, http_status=400)
        return api_error("invalid action for resume_builder", 400, code="INVALID_ACTION")

    if action == "message" and not content:
        fail_idempotency(idem_rec, http_status=400)
        return api_error("content is required", 400, code="CONTENT_REQUIRED")

    edited_resume_data = body.get("resume_data")
    if edited_resume_data is not None and not isinstance(edited_resume_data, dict):
        fail_idempotency(idem_rec, http_status=400)
        return api_error("resume_data must be an object", 400, code="INVALID_RESUME_DATA")

    op = WorkflowOperation(
        chat_id=chat.chat_id,
        user_id=user_id,
        mode="resume_builder",
        action=action,
        idempotency_key=idem_key,
        status="processing",
    )
    db.session.add(op)
    db.session.commit()
    op_id = op.operation_id
    chat_id = chat.chat_id
    idem_id = idem_rec.id

    def _gen():
        try:
            c = db.session.get(Chat, chat_id)
            result = handle_resume_builder_turn(
                chat=c,
                user_id=user_id,
                action=action,
                content=content,
                edited_resume_data=edited_resume_data,
            )
            c = db.session.get(Chat, chat_id)
            meta_payload = {
                "chat": chat_brief(c),
                "user_message_id": result["user_message"].message_id if result.get("user_message") else None,
                "type": "resume_builder",
                "workflow_status": result["workflow_status"],
            }
            done_payload = {
                "bot_message_id": result["bot_message"].message_id if result.get("bot_message") else None,
            }
            replay_payload = {
                "meta": meta_payload,
                "text": result["text"],
                "resume_ready": result.get("resume_ready"),
                "done": done_payload,
            }

            op_row = db.session.get(WorkflowOperation, op_id)
            if op_row:
                op_row.status = "succeeded"
                op_row.result_message_id = done_payload["bot_message_id"]
                op_row.result_payload_json = replay_payload
                op_row.finished_at = datetime.now(timezone.utc)

            from chat_api.models.workflow import IdempotencyRecord

            idem_row = db.session.get(IdempotencyRecord, idem_id)
            if idem_row:
                complete_idempotency(
                    idem_row,
                    http_status=200,
                    response_json=replay_payload,
                    operation_id=op_id,
                    commit=False,
                )
            db.session.commit()

            yield from _replay_sse_events(replay_payload)
        except ValueError as exc:
            db.session.rollback()
            _mark_op_failed(op_id, idem_id, str(exc), "اطلاعات کافی برای ذخیره رزومه وجود ندارد.")
            yield sse(
                "error",
                {
                    "code": str(exc),
                    "message": "اطلاعات کافی برای ذخیره رزومه وجود ندارد. لطفاً عنوان شغلی هدف و مهارت‌ها یا سوابق خود را وارد کنید.",
                    "retryable": True,
                },
            )
        except Exception:
            db.session.rollback()
            _mark_op_failed(op_id, idem_id, "RESUME_BUILDER_ERROR", "خطا در پردازش رزومه‌ساز")
            yield sse(
                "error",
                {
                    "code": "RESUME_BUILDER_ERROR",
                    "message": "در حال حاضر امکان پردازش درخواست رزومه‌ساز وجود ندارد. لطفاً دوباره تلاش کنید.",
                    "retryable": True,
                },
            )

    return _sse_response(_gen())


# ============================================================
# MODE 2: JOB SEARCH HANDLER
# ============================================================
def _handle_job_search_post(chat, user_id, body, content, resume_text, idem_key, idem_rec):
    if chat.workflow_status == "completed":
        fail_idempotency(idem_rec, http_status=409)
        return api_error(
            "This job search chat has already completed. Create a new chat to run another search.",
            409,
            code="SEARCH_ALREADY_COMPLETED",
        )

    action = (body.get("action") or "start").strip()
    if action != "start":
        fail_idempotency(idem_rec, http_status=400)
        return api_error("job_search only accepts action='start'", 400, code="INVALID_ACTION")

    client_version = body.get("draft_version")
    if isinstance(client_version, bool) or not isinstance(client_version, int):
        fail_idempotency(idem_rec, http_status=400)
        return api_error("draft_version is required", 400, code="DRAFT_VERSION_REQUIRED")

    if client_version != (chat.draft_version or 1):
        fail_idempotency(idem_rec, http_status=409)
        return api_error(
            "Draft version is stale; reload the draft before sending.",
            409,
            data={"chat": chat_brief(chat), "draft": build_draft_payload(chat, user_id)},
            code="DRAFT_VERSION_CONFLICT",
        )

    ctx = get_or_create_context(chat)
    selected_resume_id = ctx.selected_resume_id

    # Reject simultaneous saved resume attachment and resume_text
    if selected_resume_id is not None and resume_text:
        fail_idempotency(idem_rec, http_status=400)
        return api_error(
            "Cannot use both a selected saved resume and pasted resume_text simultaneously. Remove one before sending.",
            400,
            code="RESUME_INPUT_CONFLICT",
        )

    # Re-verify saved attachment ownership & existence on Send
    selected_resume = None
    if selected_resume_id is not None:
        selected_resume = get_owned_resume(selected_resume_id, user_id)
        if not selected_resume:
            fail_idempotency(idem_rec, http_status=404)
            return api_error(
                "The selected resume was deleted or is no longer available. Remove or replace it before sending.",
                404,
                code="ATTACHMENT_NOT_FOUND",
            )
        if not is_usable_resume_text(selected_resume.content):
            fail_idempotency(idem_rec, http_status=400)
            return api_error("Selected resume content is empty or unusable", 400, code="UNUSABLE_RESUME")

    # Build unified ranking input & validate BEFORE reserving coins
    if selected_resume is not None:
        ranking_input = selected_resume.content
        preferences = "" if is_placeholder_text(content) else content
        rank_basis = "resume_match"
        user_display = content if content else f"جستجوی شغل با رزومه «{selected_resume.title}»"
    elif resume_text:
        if not is_usable_resume_text(resume_text):
            fail_idempotency(idem_rec, http_status=400)
            return api_error(
                "Please provide usable resume text or searchable job criteria.",
                400,
                code="SEARCH_INPUT_REQUIRED",
            )
        ranking_input = resume_text
        preferences = "" if is_placeholder_text(content) else content
        rank_basis = "resume_match"
        user_display = content if content else resume_text[:300]
    else:
        if not is_valid_search_input(content):
            fail_idempotency(idem_rec, http_status=400)
            return api_error(
                "Please provide a resume or a specific target role, skills, or experience to search.",
                400,
                code="SEARCH_INPUT_REQUIRED",
            )
        ranking_input = content
        preferences = ""
        # Detect if free-text content looks like a full resume vs. search query
        rank_basis = "resume_match" if len(content) >= 180 else "search_relevance"
        user_display = content

    # Billing configuration, price confirmation, and atomic reservation BEFORE SSE
    try:
        billing_info = get_job_search_billing_info()
    except BillingConfigError as exc:
        fail_idempotency(idem_rec, http_status=503)
        return api_error(str(exc), 503, code=exc.code)

    if billing_info.get("enabled"):
        try:
            verify_price_confirmation(billing_info, body.get("price_token"))
        except PriceChangedError as exc:
            fail_idempotency(idem_rec, http_status=409)
            return api_error(
                str(exc),
                409,
                data={"billing": exc.billing_info},
                code=exc.code,
            )

    op = WorkflowOperation(
        chat_id=chat.chat_id,
        user_id=user_id,
        mode="job_search",
        action="start",
        idempotency_key=idem_key,
        status="processing",
    )
    db.session.add(op)
    db.session.commit()
    op_id = op.operation_id

    reservation_id = None
    if billing_info.get("enabled"):
        try:
            reservation = reserve_coins(
                user_id=user_id,
                chat_id=chat.chat_id,
                operation_id=op_id,
                idempotency_key=idem_key,
                amount=int(billing_info["cost_coins"]),
            )
            reservation_id = reservation.reservation_id
        except InsufficientCoinsError as exc:
            _mark_op_failed(op_id, idem_rec.id, exc.code, str(exc), http_status=402)
            return api_error(
                "Insufficient coins to run job search.",
                402,
                data={
                    "required_coins": exc.required_coins,
                    "balance_coins": exc.balance_coins,
                },
                code=exc.code,
            )

    chat_id = chat.chat_id
    idem_id = idem_rec.id
    snapshot_resume_title = selected_resume.title if selected_resume else None
    snapshot_resume_id = selected_resume.id if selected_resume else None

    def _gen():
        try:
            search_result = execute_job_search(
                ranking_input_text=ranking_input,
                preferences_text=preferences,
                rank_basis=rank_basis,
                limit=3,
            )
            cards = search_result["cards"]
            summary_text = search_result["summary_text"]

            # Commit result + capture/release reservation in ONE transaction
            c = db.session.get(Chat, chat_id)
            ctx_row = get_or_create_context(c)
            ctx_row.snapshot_json = {
                "rank_basis": rank_basis,
                "resume_id": snapshot_resume_id,
                "resume_title": snapshot_resume_title,
                "sanitized_query_preview": sanitize_contact_pii(ranking_input)[:500],
            }

            user_msg = Message(chat_id=chat_id, content=user_display, role="user")
            db.session.add(user_msg)

            charged = False
            if cards:
                if reservation_id is not None:
                    captured = capture_reservation(reservation_id, commit=False)
                    if not captured:
                        # Reservation expired or was released concurrently; do not commit paid result
                        db.session.rollback()
                        _mark_op_failed(
                            op_id,
                            idem_id,
                            "RESERVATION_NOT_CAPTURABLE",
                            "Coin reservation expired before search could be finalized.",
                        )
                        yield sse(
                            "error",
                            {
                                "code": "RESERVATION_NOT_CAPTURABLE",
                                "message": "رزرو سکه منقضی شد و هزینه‌ای کسر نشد. لطفاً دوباره تلاش کنید.",
                                "retryable": True,
                            },
                        )
                        return
                    charged = True
            else:
                # Empty results must NEVER incur a final charge
                if reservation_id is not None:
                    release_reservation(reservation_id, reason="empty_results", commit=False)

            billing_outcome = {
                "enabled": bool(billing_info.get("enabled")),
                "charged": charged,
                "cost_coins": int(billing_info["cost_coins"]) if charged else 0,
            }

            bot_msg = Message(
                chat_id=chat_id,
                content=summary_text,
                role="assistant",
                meta_json={
                    "rank_basis": rank_basis,
                    "billing": billing_outcome,
                    "summarizer_fallback": search_result["summarizer_fallback"],
                },
            )
            db.session.add(bot_msg)
            db.session.flush()

            if cards:
                db.session.add(
                    JobCard(
                        message_id=bot_msg.message_id,
                        cards_json=cards,
                        is_marked=False,
                    )
                )

            c.workflow_status = "completed"
            c.updated_at = datetime.now(timezone.utc)

            meta_payload = {
                "chat": chat_brief(c),
                "user_message_id": user_msg.message_id,
                "type": "analyze",  # preserve legacy client expectation for job cards
                "rank_basis": rank_basis,
                "billing": billing_outcome,
            }
            done_payload = {
                "bot_message_id": bot_msg.message_id,
                "billing": billing_outcome,
            }
            replay_payload = {
                "meta": meta_payload,
                "jobs": {"items": cards},
                "text": summary_text,
                "done": done_payload,
            }

            op_row = db.session.get(WorkflowOperation, op_id)
            if op_row:
                op_row.status = "succeeded"
                op_row.result_message_id = bot_msg.message_id
                op_row.result_payload_json = replay_payload
                op_row.finished_at = datetime.now(timezone.utc)

            from chat_api.models.workflow import IdempotencyRecord

            idem_row = db.session.get(IdempotencyRecord, idem_id)
            if idem_row:
                complete_idempotency(
                    idem_row,
                    http_status=200,
                    response_json=replay_payload,
                    operation_id=op_id,
                    commit=False,
                )

            db.session.commit()
            yield from _replay_sse_events(replay_payload)

        except SearchInfrastructureError:
            db.session.rollback()
            if reservation_id is not None:
                release_reservation(reservation_id, reason="infrastructure_error", commit=True)
            _mark_op_failed(
                op_id,
                idem_id,
                "SEARCH_INFRASTRUCTURE_ERROR",
                "Search service is temporarily unavailable.",
            )
            yield sse(
                "error",
                {
                    "code": "SEARCH_INFRASTRUCTURE_ERROR",
                    "message": "سرویس جستجوی شغل موقتاً در دسترس نیست. هزینه‌ای کسر نشد؛ لطفاً دوباره تلاش کنید.",
                    "retryable": True,
                },
            )
        except Exception:
            db.session.rollback()
            if reservation_id is not None:
                release_reservation(reservation_id, reason="unexpected_error", commit=True)
            _mark_op_failed(
                op_id,
                idem_id,
                "SEARCH_FAILED",
                "Job search failed unexpectedly.",
            )
            yield sse(
                "error",
                {
                    "code": "SEARCH_FAILED",
                    "message": "خطا در اجرای جستجوی شغل. هزینه‌ای کسر نشد؛ لطفاً دوباره تلاش کنید.",
                    "retryable": True,
                },
            )

    return _sse_response(_gen())


# ============================================================
# MODE 3: MOCK INTERVIEW HANDLER
# ============================================================
def _handle_interview_post(chat, user_id, body, content, resume_text, idem_key, idem_rec):
    if chat.workflow_status == "completed":
        fail_idempotency(idem_rec, http_status=409)
        return api_error(
            "This mock interview is already completed. Create a new chat to practice again.",
            409,
            code="INTERVIEW_ALREADY_COMPLETED",
        )

    # ------------------------------------------------------------
    # Start from draft
    # ------------------------------------------------------------
    if chat.workflow_status == "draft":
        action = (body.get("action") or "start").strip()
        if action != "start":
            fail_idempotency(idem_rec, http_status=400)
            return api_error("interview draft requires action='start'", 400, code="INVALID_ACTION")

        client_version = body.get("draft_version")
        if isinstance(client_version, bool) or not isinstance(client_version, int):
            fail_idempotency(idem_rec, http_status=400)
            return api_error("draft_version is required", 400, code="DRAFT_VERSION_REQUIRED")

        if client_version != (chat.draft_version or 1):
            fail_idempotency(idem_rec, http_status=409)
            return api_error(
                "Draft version is stale; reload the draft before starting.",
                409,
                data={"chat": chat_brief(chat), "draft": build_draft_payload(chat, user_id)},
                code="DRAFT_VERSION_CONFLICT",
            )

        ctx = get_or_create_context(chat)
        manual_job = body.get("manual_job")

        # Validate mutual exclusivity of selected DB job vs manual_job
        if ctx.selected_job_id is not None and manual_job is not None:
            fail_idempotency(idem_rec, http_status=400)
            return api_error(
                "Cannot specify both a selected catalog job and a manual_job. Remove one before starting.",
                400,
                code="JOB_INPUT_CONFLICT",
            )

        if ctx.selected_job_id is None and manual_job is None:
            fail_idempotency(idem_rec, http_status=400)
            return api_error(
                "A job posting is required to start the mock interview.",
                400,
                code="INTERVIEW_JOB_REQUIRED",
            )

        # Resolve job snapshot
        if ctx.selected_job_id is not None:
            job = get_accessible_job(ctx.selected_job_id)
            if not job:
                fail_idempotency(idem_rec, http_status=404)
                return api_error("Selected job posting was not found", 404, code="JOB_NOT_FOUND")
            job_snapshot = {
                "source": "catalog",
                "job_id": int(job.job_id),
                "title": job.job_title or "آگهی شغلی",
                "company_name": job.company_name,
                "location": job.location,
                "description": job.raw_text or "",
            }
        else:
            if not isinstance(manual_job, dict):
                fail_idempotency(idem_rec, http_status=400)
                return api_error("manual_job must be an object with title and description", 400, code="INVALID_MANUAL_JOB")
            m_title = (manual_job.get("title") or "").strip() if isinstance(manual_job.get("title"), str) else ""
            m_desc = (manual_job.get("description") or "").strip() if isinstance(manual_job.get("description"), str) else ""
            max_t = _cfg_int("MAX_MANUAL_JOB_TITLE_CHARS", 200)
            max_d = _cfg_int("MAX_MANUAL_JOB_DESC_CHARS", 8000)

            if not m_title:
                fail_idempotency(idem_rec, http_status=400)
                return api_error("manual_job.title is required", 400, code="INVALID_MANUAL_JOB")
            if len(m_title) > max_t:
                fail_idempotency(idem_rec, http_status=400)
                return api_error(f"manual_job.title exceeds {max_t} chars", 400, code="INPUT_TOO_LONG")
            if not m_desc or is_link_only_text(m_desc):
                fail_idempotency(idem_rec, http_status=400)
                return api_error(
                    "manual_job.description must contain actual job responsibilities or description (a link alone is not sufficient).",
                    400,
                    code="INVALID_MANUAL_JOB",
                )
            if len(m_desc) > max_d:
                fail_idempotency(idem_rec, http_status=400)
                return api_error(f"manual_job.description exceeds {max_d} chars", 400, code="INPUT_TOO_LONG")

            job_snapshot = {
                "source": "manual",
                "job_id": None,
                "title": m_title,
                "company_name": None,
                "location": None,
                "description": m_desc,
            }

        # Resolve optional resume snapshot
        if ctx.selected_resume_id is not None and resume_text:
            fail_idempotency(idem_rec, http_status=400)
            return api_error(
                "Cannot use both a selected saved resume and pasted resume_text simultaneously.",
                400,
                code="RESUME_INPUT_CONFLICT",
            )

        resume_snapshot = None
        if ctx.selected_resume_id is not None:
            res = get_owned_resume(ctx.selected_resume_id, user_id)
            if not res:
                fail_idempotency(idem_rec, http_status=404)
                return api_error("Selected resume not found", 404, code="RESUME_NOT_FOUND")
            resume_snapshot = {
                "source": "saved",
                "resume_id": res.id,
                "title": res.title,
                "text": res.content,
            }
        elif resume_text:
            if not is_usable_resume_text(resume_text):
                fail_idempotency(idem_rec, http_status=400)
                return api_error("Provided resume_text is too short or invalid", 400, code="INVALID_RESUME_TEXT")
            resume_snapshot = {
                "source": "pasted",
                "resume_id": None,
                "title": None,
                "text": resume_text,
            }

        op = WorkflowOperation(
            chat_id=chat.chat_id,
            user_id=user_id,
            mode="interview",
            action="start",
            idempotency_key=idem_key,
            status="processing",
        )
        db.session.add(op)
        db.session.commit()
        op_id = op.operation_id
        chat_id = chat.chat_id
        idem_id = idem_rec.id
        display_msg = content if content else f"شروع مصاحبه آزمایشی برای «{job_snapshot['title']}»"

        def _gen_start():
            try:
                c = db.session.get(Chat, chat_id)
                result = start_interview(
                    chat=c,
                    job_snapshot=job_snapshot,
                    resume_snapshot=resume_snapshot,
                    user_display_content=display_msg,
                )
                c = db.session.get(Chat, chat_id)
                replay_payload = {
                    "meta": {
                        "chat": chat_brief(c),
                        "user_message_id": result["user_message"].message_id,
                        "type": "interview",
                    },
                    "interview_state": result["interview_state"],
                    "text": result["text"],
                    "done": {"bot_message_id": result["bot_message"].message_id},
                }
                _mark_op_succeeded(op_id, idem_id, result["bot_message"].message_id, replay_payload)
                yield from _replay_sse_events(replay_payload)
            except InterviewModelError:
                db.session.rollback()
                _mark_op_failed(op_id, idem_id, "INTERVIEW_MODEL_ERROR", "Failed to generate first interview question.")
                yield sse(
                    "error",
                    {
                        "code": "INTERVIEW_MODEL_ERROR",
                        "message": "در حال حاضر تولید سوال مصاحبه با خطا مواجه شد. لطفاً دوباره تلاش کنید.",
                        "retryable": True,
                    },
                )
            except Exception:
                db.session.rollback()
                _mark_op_failed(op_id, idem_id, "INTERVIEW_ERROR", "Unexpected error starting interview.")
                yield sse(
                    "error",
                    {
                        "code": "INTERVIEW_ERROR",
                        "message": "خطا در شروع مصاحبه آزمایشی. لطفاً دوباره تلاش کنید.",
                        "retryable": True,
                    },
                )

        return _sse_response(_gen_start())

    # ------------------------------------------------------------
    # In-progress interview turn: answer | skip | clarify | finish
    # ------------------------------------------------------------
    action = (body.get("action") or "answer").strip()
    if action not in ("answer", "skip", "clarify", "finish"):
        fail_idempotency(idem_rec, http_status=400)
        return api_error(
            "invalid interview action; allowed: answer, skip, clarify, finish",
            400,
            code="INVALID_ACTION",
        )

    if action == "answer" and not content:
        fail_idempotency(idem_rec, http_status=400)
        return api_error("content is required when action='answer'", 400, code="CONTENT_REQUIRED")

    ctx = chat.workflow_context
    current_qid = (ctx.interview_state_json or {}).get("current_question_id") if ctx else None
    question_id = body.get("question_id")
    if action in ("answer", "skip", "clarify"):
        if not question_id or question_id != current_qid:
            fail_idempotency(idem_rec, http_status=409)
            return api_error(
                "This question is no longer current. Reload the chat to see the active question.",
                409,
                data={
                    "current_question_id": current_qid,
                    "interview_state": build_public_interview_state(
                        ctx.interview_state_json if ctx else None,
                        chat.workflow_status,
                    ),
                },
                code="STALE_QUESTION",
            )

    op = WorkflowOperation(
        chat_id=chat.chat_id,
        user_id=user_id,
        mode="interview",
        action=action,
        idempotency_key=idem_key,
        status="processing",
    )
    db.session.add(op)
    db.session.commit()
    op_id = op.operation_id
    chat_id = chat.chat_id
    idem_id = idem_rec.id

    def _gen_turn():
        try:
            c = db.session.get(Chat, chat_id)
            result = handle_interview_turn(
                chat=c,
                action=action,
                content=content,
                question_id=question_id,
            )
            c = db.session.get(Chat, chat_id)
            replay_payload = {
                "meta": {
                    "chat": chat_brief(c),
                    "user_message_id": result["user_message"].message_id,
                    "type": "interview",
                },
                "interview_state": result["interview_state"],
                "text": result["text"],
                "done": {"bot_message_id": result["bot_message"].message_id},
            }
            _mark_op_succeeded(op_id, idem_id, result["bot_message"].message_id, replay_payload)
            yield from _replay_sse_events(replay_payload)
        except PermissionError:
            db.session.rollback()
            _mark_op_failed(op_id, idem_id, "STALE_QUESTION", "Question is no longer current.")
            yield sse(
                "error",
                {
                    "code": "STALE_QUESTION",
                    "message": "این سوال دیگر فعال نیست. لطفاً صفحه را تازه‌سازی کنید.",
                    "retryable": False,
                },
            )
        except InterviewModelError:
            db.session.rollback()
            _mark_op_failed(op_id, idem_id, "INTERVIEW_MODEL_ERROR", "Model failed to produce a valid interview turn.")
            yield sse(
                "error",
                {
                    "code": "INTERVIEW_MODEL_ERROR",
                    "message": "تولید پاسخ مصاحبه‌گر با خطا مواجه شد. سوال فعلی تغییر نکرده است؛ لطفاً دوباره تلاش کنید.",
                    "retryable": True,
                },
            )
        except Exception:
            db.session.rollback()
            _mark_op_failed(op_id, idem_id, "INTERVIEW_ERROR", "Unexpected interview error.")
            yield sse(
                "error",
                {
                    "code": "INTERVIEW_ERROR",
                    "message": "خطا در پردازش مرحله مصاحبه. لطفاً دوباره تلاش کنید.",
                    "retryable": True,
                },
            )

    return _sse_response(_gen_turn())


def _mark_op_succeeded(op_id: int, idem_id: int, result_message_id: int | None, replay_payload: dict):
    from chat_api.models.workflow import IdempotencyRecord

    op_row = db.session.get(WorkflowOperation, op_id)
    if op_row:
        op_row.status = "succeeded"
        op_row.result_message_id = result_message_id
        op_row.result_payload_json = replay_payload
        op_row.finished_at = datetime.now(timezone.utc)
    idem_row = db.session.get(IdempotencyRecord, idem_id)
    if idem_row:
        complete_idempotency(
            idem_row,
            http_status=200,
            response_json=replay_payload,
            operation_id=op_id,
            commit=False,
        )
    db.session.commit()


def _mark_op_failed(op_id: int, idem_id: int, code: str, message: str, http_status: int | None = None):
    from chat_api.models.workflow import IdempotencyRecord

    op_row = db.session.get(WorkflowOperation, op_id)
    if op_row:
        op_row.status = "failed"
        op_row.error_code = code
        op_row.error_message = message[:500]
        op_row.finished_at = datetime.now(timezone.utc)
    idem_row = db.session.get(IdempotencyRecord, idem_id)
    if idem_row:
        fail_idempotency(
            idem_row,
            http_status=http_status,
            operation_id=op_id,
            commit=False,
        )
    db.session.commit()

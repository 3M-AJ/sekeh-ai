from datetime import datetime, timezone
from urllib.parse import quote
from flask import Blueprint, Response, current_app, request, stream_with_context
from flask_jwt_extended import jwt_required
from flasgger import swag_from
from pydantic import ValidationError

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
    InterviewStateMissingError,
    StaleQuestionError,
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
from ..service.resume_builder import (
    build_public_resume_builder_state,
    export_chat_resume_docx,
    export_chat_resume_json,
    export_chat_resume_pdf,
    handle_resume_builder_turn,
    update_chat_resume_structured_data,
)
from ..service.title_gen import generate_chat_title
from ..utils.chat_utils import chat_brief, current_user_id, get_chat_if_owner
from ..utils.message_utils import message_dto, sse, sse_error_from_key
from ..utils.response_utils import api_ok, api_error_from_key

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
    if payload.get("resume_builder_state") is not None:
        yield sse("resume_builder_state", payload["resume_builder_state"])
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
        return api_error_from_key("chat.notFound")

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
        if mode == "resume_builder":
            data["resume_builder_state"] = build_public_resume_builder_state(chat)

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
        return api_error_from_key("chat.notFound")

    body = request.get_json(silent=True)
    if body is None or not isinstance(body, dict):
        return api_error_from_key("validation.invalidJson")

    # Enforce global input length limits before mode dispatch
    mode = chat.mode or "general"
    max_input = (
        _cfg_int("RESUME_BUILDER_MAX_INPUT_CHARS", 20000)
        if mode == "resume_builder"
        else _cfg_int("MAX_INPUT_CHARS", 12000)
    )
    max_resume = _cfg_int("MAX_RESUME_TEXT_CHARS", 12000)
    raw_content = body.get("content")
    if raw_content is not None and not isinstance(raw_content, str):
        return api_error_from_key("validation.invalidContent")
    content = (raw_content or "").strip()
    if len(content) > max_input:
        return api_error_from_key(
            "validation.entryTooLong",
            params={"entry": "content", "max": max_input},
        )

    raw_resume_text = body.get("resume_text")
    if raw_resume_text is not None and not isinstance(raw_resume_text, str):
        return api_error_from_key("validation.invalidResumeTextType")
    resume_text = (raw_resume_text or "").strip()
    if len(resume_text) > max_resume:
        return api_error_from_key(
            "validation.entryTooLong",
            params={"entry": "resume_text", "max": max_resume},
        )

    # ============================================================
    # LEGACY GENERAL CHAT (preserves original contract)
    # ============================================================
    if mode == "general":
        if not content:
            return api_error_from_key(
                "validation.entryRequired", params={"entry": "content"}
            )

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
        return api_error_from_key("validation.idempotencyKeyRequired")
    if len(idem_key) > 128:
        return api_error_from_key("validation.idempotencyKeyTooLong")

    idem_state, idem_rec = begin_idempotency(
        user_id=user_id,
        scope="chat_message",
        scope_target=str(chat_id),
        idempotency_key=idem_key,
        payload=body,
    )
    if idem_state == "conflict":
        return api_error_from_key("chat.idempotencyConflict")
    if idem_state == "in_progress":
        return api_error_from_key(
            "chat.operationInProgress",
            data={"recovery_url": f"/api/chats/{chat_id}/messages"},
        )
    if idem_state == "replay" and idem_rec.response_json:
        return _sse_response(_replay_sse_events(idem_rec.response_json))
    if idem_state == "failed_retryable":
        return api_error_from_key(
            "chat.previousOperationFailed",
            data={"recovery_url": f"/api/chats/{chat_id}/messages"},
        )

    # Reject overlapping processing operation on the same chat even with a different key
    active_op = WorkflowOperation.query.filter_by(
        chat_id=chat_id, status="processing"
    ).first()
    if active_op:
        fail_idempotency(idem_rec, http_status=409)
        return api_error_from_key(
            "chat.operationInProgress",
            data={
                "operation_id": active_op.operation_id,
                "recovery_url": f"/api/chats/{chat_id}/messages",
            },
        )

    if mode == "resume_builder":
        return _handle_resume_builder_post(chat, user_id, body, content, idem_key, idem_rec)
    if mode == "job_search":
        return _handle_job_search_post(chat, user_id, body, content, resume_text, idem_key, idem_rec)
    if mode == "interview":
        return _handle_interview_post(chat, user_id, body, content, resume_text, idem_key, idem_rec)

    fail_idempotency(idem_rec, http_status=400)
    return api_error_from_key("validation.invalidMode")


# ============================================================
# MODE 1: RESUME BUILDER HANDLER
# ============================================================
def _handle_resume_builder_post(chat, user_id, body, content, idem_key, idem_rec):
    action = (body.get("action") or "message").strip()
    if action not in ("message", "confirm_resume"):
        fail_idempotency(idem_rec, http_status=400)
        return api_error_from_key("resume.invalidAction")

    if action == "message" and not content and not body.get("import_resume_id"):
        fail_idempotency(idem_rec, http_status=400)
        return api_error_from_key("resume.contentRequired")

    edited_resume_data = body.get("resume_data")
    if edited_resume_data is not None and not isinstance(edited_resume_data, dict):
        fail_idempotency(idem_rec, http_status=400)
        return api_error_from_key("resume.invalidResumeData")

    raw_import_id = body.get("import_resume_id")
    import_resume_id = None
    if raw_import_id is not None:
        if isinstance(raw_import_id, bool) or not isinstance(raw_import_id, int) or raw_import_id <= 0:
            fail_idempotency(idem_rec, http_status=400)
            return api_error_from_key("validation.invalidResumeId")
        import_resume_id = raw_import_id

    raw_title = body.get("title")
    custom_title = raw_title.strip()[:120] if isinstance(raw_title, str) and raw_title.strip() else None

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
                import_resume_id=import_resume_id,
                custom_title=custom_title,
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
                "resume_builder_state": result.get("resume_builder_state"),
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
            resume_error_key = (
                getattr(exc, "error_key", None)
                or ("resume.infoIncomplete" if str(exc) == "RESUME_INFO_INCOMPLETE" else "resume.builderError")
            )
            _mark_op_failed(
                op_id,
                idem_id,
                resume_error_key,
                "Resume builder validation failed.",
            )
            yield sse_error_from_key(resume_error_key, retryable=True)
        except Exception:
            db.session.rollback()
            _mark_op_failed(op_id, idem_id, "resume.builderError", "Resume builder processing error.")
            yield sse_error_from_key("resume.builderError", retryable=True)

    return _sse_response(_gen())


# ============================================================
# MODE 2: JOB SEARCH HANDLER
# ============================================================
def _handle_job_search_post(chat, user_id, body, content, resume_text, idem_key, idem_rec):
    if chat.workflow_status == "completed":
        fail_idempotency(idem_rec, http_status=409)
        return api_error_from_key("jobsearch.alreadyCompleted")

    action = (body.get("action") or "start").strip()
    if action != "start":
        fail_idempotency(idem_rec, http_status=400)
        return api_error_from_key("jobsearch.invalidAction")

    client_version = body.get("draft_version")
    if isinstance(client_version, bool) or not isinstance(client_version, int):
        fail_idempotency(idem_rec, http_status=400)
        return api_error_from_key("jobsearch.draftVersionRequired")

    if client_version != (chat.draft_version or 1):
        fail_idempotency(idem_rec, http_status=409)
        return api_error_from_key(
            "jobsearch.draftVersionConflict",
            data={"chat": chat_brief(chat), "draft": build_draft_payload(chat, user_id)},
        )

    ctx = get_or_create_context(chat)
    selected_resume_id = ctx.selected_resume_id

    # Reject simultaneous saved resume attachment and resume_text
    if selected_resume_id is not None and resume_text:
        fail_idempotency(idem_rec, http_status=400)
        return api_error_from_key("jobsearch.resumeInputConflict")

    # Re-verify saved attachment ownership & existence on Send
    selected_resume = None
    if selected_resume_id is not None:
        selected_resume = get_owned_resume(selected_resume_id, user_id)
        if not selected_resume:
            fail_idempotency(idem_rec, http_status=404)
            return api_error_from_key("jobsearch.attachmentNotFound")
        if not is_usable_resume_text(selected_resume.content):
            fail_idempotency(idem_rec, http_status=400)
            return api_error_from_key("jobsearch.unusableResume")

    # Build unified ranking input & validate BEFORE reserving coins
    if selected_resume is not None:
        ranking_input = selected_resume.content
        preferences = "" if is_placeholder_text(content) else content
        rank_basis = "resume_match"
        user_display = content if content else f"جستجوی شغل با رزومه «{selected_resume.title}»"
    elif resume_text:
        if not is_usable_resume_text(resume_text):
            fail_idempotency(idem_rec, http_status=400)
            return api_error_from_key("jobsearch.inputRequired")
        ranking_input = resume_text
        preferences = "" if is_placeholder_text(content) else content
        rank_basis = "resume_match"
        user_display = content if content else resume_text[:300]
    else:
        if not is_valid_search_input(content):
            fail_idempotency(idem_rec, http_status=400)
            return api_error_from_key(
                "jobsearch.inputRequired",
                error="Please provide a resume or a specific target role, skills, or experience to search.",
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
        return api_error_from_key(
            getattr(exc, "error_key", "billing.notConfigured"),
            http_status=503,
        )

    if billing_info.get("enabled"):
        try:
            verify_price_confirmation(billing_info, body.get("price_token"))
        except PriceChangedError as exc:
            fail_idempotency(idem_rec, http_status=409)
            return api_error_from_key(
                getattr(exc, "error_key", "billing.priceChanged"),
                data={"billing": exc.billing_info},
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
            _mark_op_failed(
                op_id,
                idem_rec.id,
                getattr(exc, "error_key", "billing.insufficientCoins"),
                str(exc),
                http_status=402,
            )
            return api_error_from_key(
                getattr(exc, "error_key", "billing.insufficientCoins"),
                data={
                    "required_coins": exc.required_coins,
                    "balance_coins": exc.balance_coins,
                },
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
                            "billing.reservationNotCapturable",
                            "Coin reservation expired before search could be finalized.",
                        )
                        yield sse_error_from_key(
                            "billing.reservationNotCapturable", retryable=True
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

        except SearchInfrastructureError as exc:
            db.session.rollback()
            if reservation_id is not None:
                release_reservation(reservation_id, reason="infrastructure_error", commit=True)
            search_error_key = getattr(
                exc, "error_key", "jobsearch.infrastructureError"
            )
            _mark_op_failed(
                op_id,
                idem_id,
                search_error_key,
                "Search service is temporarily unavailable.",
            )
            yield sse_error_from_key(search_error_key, retryable=True)
        except Exception:
            db.session.rollback()
            if reservation_id is not None:
                release_reservation(reservation_id, reason="unexpected_error", commit=True)
            _mark_op_failed(
                op_id,
                idem_id,
                "jobsearch.failed",
                "Job search failed unexpectedly.",
            )
            yield sse_error_from_key("jobsearch.failed", retryable=True)

    return _sse_response(_gen())


# ============================================================
# MODE 3: MOCK INTERVIEW HANDLER
# ============================================================
def _handle_interview_post(chat, user_id, body, content, resume_text, idem_key, idem_rec):
    if chat.workflow_status == "completed":
        fail_idempotency(idem_rec, http_status=409)
        return api_error_from_key("interview.alreadyCompleted")

    # ------------------------------------------------------------
    # Start from draft
    # ------------------------------------------------------------
    if chat.workflow_status == "draft":
        action = (body.get("action") or "start").strip()
        if action != "start":
            fail_idempotency(idem_rec, http_status=400)
            return api_error_from_key("interview.invalidStartAction")

        client_version = body.get("draft_version")
        if isinstance(client_version, bool) or not isinstance(client_version, int):
            fail_idempotency(idem_rec, http_status=400)
            return api_error_from_key("interview.draftVersionRequired")

        if client_version != (chat.draft_version or 1):
            fail_idempotency(idem_rec, http_status=409)
            return api_error_from_key(
                "interview.draftVersionConflict",
                data={"chat": chat_brief(chat), "draft": build_draft_payload(chat, user_id)},
            )

        ctx = get_or_create_context(chat)
        manual_job = body.get("manual_job")

        # Validate mutual exclusivity of selected DB job vs manual_job
        if ctx.selected_job_id is not None and manual_job is not None:
            fail_idempotency(idem_rec, http_status=400)
            return api_error_from_key("interview.jobInputConflict")

        if ctx.selected_job_id is None and manual_job is None:
            fail_idempotency(idem_rec, http_status=400)
            return api_error_from_key("interview.jobRequired")

        # Resolve job snapshot
        if ctx.selected_job_id is not None:
            job = get_accessible_job(ctx.selected_job_id)
            if not job:
                fail_idempotency(idem_rec, http_status=404)
                return api_error_from_key("interview.jobNotFound")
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
                return api_error_from_key("interview.invalidManualJob")
            m_title = (manual_job.get("title") or "").strip() if isinstance(manual_job.get("title"), str) else ""
            m_desc = (manual_job.get("description") or "").strip() if isinstance(manual_job.get("description"), str) else ""
            max_t = _cfg_int("MAX_MANUAL_JOB_TITLE_CHARS", 200)
            max_d = _cfg_int("MAX_MANUAL_JOB_DESC_CHARS", 8000)

            if not m_title:
                fail_idempotency(idem_rec, http_status=400)
                return api_error_from_key(
                    "validation.entryRequired",
                    params={"entry": "manual_job_title"},
                )
            if len(m_title) > max_t:
                fail_idempotency(idem_rec, http_status=400)
                return api_error_from_key(
                    "validation.entryTooLong",
                    params={"entry": "manual_job_title", "max": max_t},
                )
            if not m_desc or is_link_only_text(m_desc):
                fail_idempotency(idem_rec, http_status=400)
                return api_error_from_key("interview.manualJobDescInvalid")
            if len(m_desc) > max_d:
                fail_idempotency(idem_rec, http_status=400)
                return api_error_from_key(
                    "validation.entryTooLong",
                    params={"entry": "manual_job_description", "max": max_d},
                )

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
            return api_error_from_key("interview.resumeInputConflict")

        resume_snapshot = None
        if ctx.selected_resume_id is not None:
            res = get_owned_resume(ctx.selected_resume_id, user_id)
            if not res:
                fail_idempotency(idem_rec, http_status=404)
                return api_error_from_key("interview.resumeNotFound")
            resume_snapshot = {
                "source": "saved",
                "resume_id": res.id,
                "title": res.title,
                "text": res.content,
            }
        elif resume_text:
            if not is_usable_resume_text(resume_text):
                fail_idempotency(idem_rec, http_status=400)
                return api_error_from_key("interview.invalidResumeText")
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
            except InterviewModelError as exc:
                db.session.rollback()
                interview_error_key = getattr(exc, "error_key", "interview.modelError")
                _mark_op_failed(
                    op_id,
                    idem_id,
                    interview_error_key,
                    "Failed to generate first interview question.",
                )
                yield sse_error_from_key(interview_error_key, retryable=True)
            except Exception:
                db.session.rollback()
                _mark_op_failed(
                    op_id,
                    idem_id,
                    "interview.startError",
                    "Unexpected error starting interview.",
                )
                yield sse_error_from_key("interview.startError", retryable=True)

        return _sse_response(_gen_start())

    # ------------------------------------------------------------
    # In-progress interview turn: answer | skip | clarify | finish
    # ------------------------------------------------------------
    action = (body.get("action") or "answer").strip()
    if action not in ("answer", "skip", "clarify", "finish"):
        fail_idempotency(idem_rec, http_status=400)
        return api_error_from_key("interview.invalidAction")

    if action == "answer" and not content:
        fail_idempotency(idem_rec, http_status=400)
        return api_error_from_key("interview.answerContentRequired")

    ctx = chat.workflow_context
    current_qid = (ctx.interview_state_json or {}).get("current_question_id") if ctx else None
    question_id = body.get("question_id")
    if action in ("answer", "skip", "clarify"):
        if not question_id or question_id != current_qid:
            fail_idempotency(idem_rec, http_status=409)
            return api_error_from_key(
                "interview.staleQuestion",
                data={
                    "current_question_id": current_qid,
                    "interview_state": build_public_interview_state(
                        ctx.interview_state_json if ctx else None,
                        chat.workflow_status,
                    ),
                },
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
        except StaleQuestionError as exc:
            db.session.rollback()
            stale_key = getattr(exc, "error_key", "interview.staleQuestion")
            _mark_op_failed(op_id, idem_id, stale_key, "Question is no longer current.")
            yield sse_error_from_key(stale_key, retryable=False)
        except InterviewStateMissingError as exc:
            db.session.rollback()
            missing_key = getattr(exc, "error_key", "interview.stateMissing")
            _mark_op_failed(op_id, idem_id, missing_key, "Interview state is missing.")
            yield sse_error_from_key(missing_key, retryable=False)
        except InterviewModelError as exc:
            db.session.rollback()
            interview_error_key = getattr(exc, "error_key", "interview.modelError")
            _mark_op_failed(
                op_id,
                idem_id,
                interview_error_key,
                "Model failed to produce a valid interview turn.",
            )
            yield sse_error_from_key(interview_error_key, retryable=True)
        except Exception:
            db.session.rollback()
            _mark_op_failed(
                op_id,
                idem_id,
                "interview.turnError",
                "Unexpected interview error.",
            )
            yield sse_error_from_key("interview.turnError", retryable=True)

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


# ============================================================
# CHAT-SCOPED RESUME BUILDER DIRECT EDIT & EXPORT ENDPOINTS
# ============================================================
@message_bp.route("/chats/<int:chat_id>/resume-builder/data", methods=["PATCH"])
@jwt_required()
def patch_chat_resume_builder_data(chat_id: int):
    user_id = current_user_id()
    chat = get_chat_if_owner(chat_id, user_id)
    if not chat:
        return api_error_from_key("chat.notFound")
    if (chat.mode or "general") != "resume_builder":
        return api_error_from_key("validation.invalidMode")

    body = request.get_json(silent=True)
    if not isinstance(body, dict):
        return api_error_from_key("validation.invalidJson")

    structured = body.get("structured_data") if "structured_data" in body else body
    if not isinstance(structured, dict):
        return api_error_from_key("resume.invalidResumeData")

    try:
        updated_state = update_chat_resume_structured_data(
            chat=chat,
            user_id=user_id,
            structured_data=structured,
        )
        return api_ok(
            data={
                "chat": chat_brief(chat),
                "resume_builder_state": updated_state,
            },
            message="اطلاعات رزومه به‌روزرسانی شد.",
            http_status=200,
        )
    except (ValueError, ValidationError) as exc:
        db.session.rollback()
        return api_error_from_key("resume.invalidResumeData", error=str(exc))


@message_bp.route("/chats/<int:chat_id>/resume-builder/export/json", methods=["GET"])
@jwt_required()
def export_chat_resume_builder_json(chat_id: int):
    user_id = current_user_id()
    chat = get_chat_if_owner(chat_id, user_id)
    if not chat:
        return api_error_from_key("chat.notFound")
    if (chat.mode or "general") != "resume_builder":
        return api_error_from_key("validation.invalidMode")

    payload = export_chat_resume_json(chat=chat)
    resp, status_code = api_ok(data=payload, message="ok", http_status=200)
    resp.headers["Content-Disposition"] = f'attachment; filename="resume-chat-{chat.chat_id}.json"'
    resp.headers["Cache-Control"] = "no-store, max-age=0"
    return resp, status_code


@message_bp.route("/chats/<int:chat_id>/resume-builder/export/pdf", methods=["GET"])
@jwt_required()
def export_chat_resume_builder_pdf(chat_id: int):
    user_id = current_user_id()
    chat = get_chat_if_owner(chat_id, user_id)
    if not chat:
        return api_error_from_key("chat.notFound")
    if (chat.mode or "general") != "resume_builder":
        return api_error_from_key("validation.invalidMode")

    try:
        pdf_bytes, ascii_name, utf8_name = export_chat_resume_pdf(chat=chat)
        encoded_utf8 = quote(utf8_name)
        return Response(
            pdf_bytes,
            status=200,
            mimetype="application/pdf",
            headers={
                "Content-Disposition": f"attachment; filename=\"{ascii_name}\"; filename*=UTF-8''{encoded_utf8}",
                "Cache-Control": "no-store, max-age=0",
                "X-Content-Type-Options": "nosniff",
            },
        )
    except RuntimeError as exc:
        current_app.logger.exception("Chat resume PDF rendering failed for chat %s", chat_id)
        return api_error_from_key("generic.unknown", error=str(exc))


@message_bp.route("/chats/<int:chat_id>/resume-builder/export/docx", methods=["GET"])
@jwt_required()
def export_chat_resume_builder_docx(chat_id: int):
    user_id = current_user_id()
    chat = get_chat_if_owner(chat_id, user_id)
    if not chat:
        return api_error_from_key("chat.notFound")
    if (chat.mode or "general") != "resume_builder":
        return api_error_from_key("validation.invalidMode")

    try:
        docx_bytes, ascii_name, utf8_name = export_chat_resume_docx(chat=chat)
        encoded_utf8 = quote(utf8_name)
        return Response(
            docx_bytes,
            status=200,
            mimetype="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            headers={
                "Content-Disposition": f"attachment; filename=\"{ascii_name}\"; filename*=UTF-8''{encoded_utf8}",
                "Cache-Control": "no-store, max-age=0",
                "X-Content-Type-Options": "nosniff",
            },
        )
    except RuntimeError as exc:
        current_app.logger.exception("Chat resume DOCX rendering failed for chat %s", chat_id)
        return api_error_from_key("generic.unknown", error=str(exc))

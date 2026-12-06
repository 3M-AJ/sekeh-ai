"""Flask Blueprint for the structured Resume Builder workflow (/api/resume-builder/*)."""

from __future__ import annotations

from urllib.parse import quote
from flask import Blueprint, Response, current_app, request
from flask_jwt_extended import jwt_required
from flasgger import swag_from
from pydantic import ValidationError

from ..extensions import db
from ..service.docs_path import doc
from ..service.resume_builder.extractor import (
    LLMExtractionError,
    LLMServiceError,
    LLMTimeoutError,
)
from ..service.resume_builder.schemas import (
    CreateSessionRequest,
    FinalizeSessionRequest,
    SubmitAnswerRequest,
)
from ..service.resume_builder.session_service import (
    ResumeNotOwnedError,
    SessionConflictError,
    SessionNotFoundError,
    create_session,
    delete_session,
    export_session_docx,
    export_session_json,
    export_session_pdf,
    finalize_session,
    get_session_for_user,
    serialize_session,
    submit_answer,
)
from ..utils.chat_utils import current_user_id
from ..utils.response_utils import api_error_from_key, api_ok

resume_builder_bp = Blueprint("resume_builder", __name__)


def api_error(message: str, http_status: int, *, data=None, code: str | None = None):
    """Return the standard API error shape while retaining route-specific details."""
    error_key_by_code = {
        "INVALID_JSON": "validation.invalidJson",
        "RESUME_NOT_FOUND": "resume.notFound",
        "SESSION_NOT_FOUND": "resume.notFound",
        "SESSION_CONFLICT": "chat.operationInProgress",
        "LLM_TIMEOUT": "generic.network",
        "LLM_EXTRACTION_FAILED": "resume.builderError",
        "VALIDATION_ERROR": "validation.invalidJson",
        "PDF_RENDER_ERROR": "generic.unknown",
    }
    key = error_key_by_code.get(code or "", "generic.unknown")
    details = dict(data or {})
    if code:
        details["code"] = code
    return api_error_from_key(
        key,
        http_status=http_status,
        data=details or None,
        error=message,
    )


def _format_validation_error(err: ValidationError) -> list[dict[str, str]]:
    details: list[dict[str, str]] = []
    for item in err.errors():
        loc = ".".join(str(part) for part in item.get("loc", ()))
        details.append(
            {
                "field": loc or "body",
                "message": str(item.get("msg", "مقدار نامعتبر است.")),
            }
        )
    return details


@resume_builder_bp.route("/resume-builder/sessions", methods=["POST"])
@swag_from(doc("resume_builder", "create_session.yml"))
@jwt_required()
def create_resume_builder_session():
    user_id = current_user_id()
    body = request.get_json(silent=True)
    if body is None or not isinstance(body, dict):
        return api_error("بدنه درخواست باید یک JSON معتبر باشد.", 400, code="INVALID_JSON")

    try:
        payload = CreateSessionRequest.model_validate(body)
    except ValidationError as err:
        return api_error(
            "اطلاعات ورودی معتبر نیست.",
            400,
            data={"errors": _format_validation_error(err)},
            code="VALIDATION_ERROR",
        )

    try:
        session_data = create_session(
            user_id=user_id,
            raw_text=payload.raw_text,
            resume_id=payload.resume_id,
        )
        return api_ok(
            data=session_data,
            message="نشست رزومه‌ساز با موفقیت ایجاد شد.",
            http_status=201,
        )
    except ResumeNotOwnedError:
        return api_error("رزومه انتخاب‌شده یافت نشد.", 404, code="RESUME_NOT_FOUND")
    except ValueError as err:
        return api_error(str(err), 400, code="VALIDATION_ERROR")
    except LLMTimeoutError:
        db.session.rollback()
        current_app.logger.exception("LLM timeout while creating resume builder session")
        return api_error(
            "پاسخ سرویس هوش مصنوعی با وقفه زمانی مواجه شد. لطفاً دوباره تلاش کنید.",
            504,
            code="LLM_TIMEOUT",
        )
    except (LLMServiceError, LLMExtractionError):
        db.session.rollback()
        current_app.logger.exception("LLM extraction failure while creating resume builder session")
        return api_error(
            "خطا در استخراج اطلاعات رزومه توسط سرویس هوش مصنوعی. لطفاً دوباره تلاش کنید.",
            502,
            code="LLM_EXTRACTION_FAILED",
        )


@resume_builder_bp.route("/resume-builder/sessions/<string:session_id>", methods=["GET"])
@swag_from(doc("resume_builder", "get_session.yml"))
@jwt_required()
def get_resume_builder_session(session_id: str):
    user_id = current_user_id()
    try:
        session = get_session_for_user(session_id, user_id)
        return api_ok(data=serialize_session(session), message="ok", http_status=200)
    except SessionNotFoundError:
        return api_error("نشست رزومه‌ساز یافت نشد یا منقضی شده است.", 404, code="SESSION_NOT_FOUND")


@resume_builder_bp.route("/resume-builder/sessions/<string:session_id>/answers", methods=["POST"])
@swag_from(doc("resume_builder", "submit_answer.yml"))
@jwt_required()
def submit_resume_builder_answer(session_id: str):
    user_id = current_user_id()
    body = request.get_json(silent=True)
    if body is None or not isinstance(body, dict):
        return api_error("بدنه درخواست باید یک JSON معتبر باشد.", 400, code="INVALID_JSON")

    try:
        payload = SubmitAnswerRequest.model_validate(body)
    except ValidationError as err:
        return api_error(
            "پاسخ ارسالی معتبر نیست.",
            400,
            data={"errors": _format_validation_error(err)},
            code="VALIDATION_ERROR",
        )

    try:
        session_data = submit_answer(
            session_id=session_id,
            user_id=user_id,
            answer=payload.answer,
        )
        return api_ok(
            data=session_data,
            message="پاسخ با موفقیت پردازش شد.",
            http_status=200,
        )
    except SessionNotFoundError:
        return api_error("نشست رزومه‌ساز یافت نشد یا منقضی شده است.", 404, code="SESSION_NOT_FOUND")
    except SessionConflictError:
        return api_error(
            "یک پاسخ هم‌زمان دیگر روی این نشست ثبت شده است. لطفاً وضعیت نشست را بازخوانی کنید.",
            409,
            code="SESSION_CONFLICT",
        )
    except ValueError as err:
        return api_error(str(err), 400, code="VALIDATION_ERROR")
    except LLMTimeoutError:
        db.session.rollback()
        current_app.logger.exception("LLM timeout while processing resume builder answer")
        return api_error(
            "پاسخ سرویس هوش مصنوعی با وقفه زمانی مواجه شد. لطفاً دوباره تلاش کنید.",
            504,
            code="LLM_TIMEOUT",
        )
    except (LLMServiceError, LLMExtractionError):
        db.session.rollback()
        current_app.logger.exception("LLM extraction failure while processing resume builder answer")
        return api_error(
            "خطا در پردازش پاسخ توسط سرویس هوش مصنوعی. لطفاً دوباره تلاش کنید.",
            502,
            code="LLM_EXTRACTION_FAILED",
        )


@resume_builder_bp.route("/resume-builder/sessions/<string:session_id>/finalize", methods=["POST"])
@swag_from(doc("resume_builder", "finalize_session.yml"))
@jwt_required()
def finalize_resume_builder_session(session_id: str):
    user_id = current_user_id()
    body = request.get_json(silent=True)
    if body is None:
        body = {}
    if not isinstance(body, dict):
        return api_error("بدنه درخواست باید یک JSON معتبر باشد.", 400, code="INVALID_JSON")

    try:
        payload = FinalizeSessionRequest.model_validate(body)
    except ValidationError as err:
        return api_error(
            "اطلاعات نهایی‌سازی معتبر نیست.",
            400,
            data={"errors": _format_validation_error(err)},
            code="VALIDATION_ERROR",
        )

    try:
        result = finalize_session(
            session_id=session_id,
            user_id=user_id,
            title=payload.title,
        )
        return api_ok(
            data=result,
            message="رزومه با موفقیت در «رزومه‌های من» ذخیره شد.",
            http_status=200,
        )
    except SessionNotFoundError:
        return api_error("نشست رزومه‌ساز یافت نشد یا منقضی شده است.", 404, code="SESSION_NOT_FOUND")
    except ValueError as err:
        return api_error(str(err), 400, code="VALIDATION_ERROR")


@resume_builder_bp.route("/resume-builder/sessions/<string:session_id>/export/json", methods=["GET"])
@swag_from(doc("resume_builder", "export_json.yml"))
@jwt_required()
def export_resume_builder_json(session_id: str):
    user_id = current_user_id()
    try:
        payload = export_session_json(session_id=session_id, user_id=user_id)
        resp, status_code = api_ok(data=payload, message="ok", http_status=200)
        safe_id = "".join(ch for ch in session_id if ch.isalnum() or ch in ("-", "_"))[:36] or "session"
        resp.headers["Content-Disposition"] = f'attachment; filename="resume-{safe_id}.json"'
        resp.headers["Cache-Control"] = "no-store, max-age=0"
        return resp, status_code
    except SessionNotFoundError:
        return api_error("نشست رزومه‌ساز یافت نشد یا منقضی شده است.", 404, code="SESSION_NOT_FOUND")


@resume_builder_bp.route("/resume-builder/sessions/<string:session_id>/export/pdf", methods=["GET"])
@swag_from(doc("resume_builder", "export_pdf.yml"))
@jwt_required()
def export_resume_builder_pdf(session_id: str):
    user_id = current_user_id()
    try:
        pdf_bytes, ascii_name, utf8_name = export_session_pdf(
            session_id=session_id,
            user_id=user_id,
        )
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
    except SessionNotFoundError:
        return api_error("نشست رزومه‌ساز یافت نشد یا منقضی شده است.", 404, code="SESSION_NOT_FOUND")
    except RuntimeError as err:
        current_app.logger.exception("PDF rendering failed for session %s", session_id)
        return api_error(str(err), 500, code="PDF_RENDER_ERROR")


@resume_builder_bp.route("/resume-builder/sessions/<string:session_id>/export/docx", methods=["GET"])
@jwt_required()
def export_resume_builder_docx(session_id: str):
    user_id = current_user_id()
    try:
        docx_bytes, ascii_name, utf8_name = export_session_docx(
            session_id=session_id,
            user_id=user_id,
        )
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
    except SessionNotFoundError:
        return api_error("نشست رزومه‌ساز یافت نشد یا منقضی شده است.", 404, code="SESSION_NOT_FOUND")
    except RuntimeError as err:
        current_app.logger.exception("DOCX rendering failed for session %s", session_id)
        return api_error(str(err), 500, code="PDF_RENDER_ERROR")


@resume_builder_bp.route("/resume-builder/sessions/<string:session_id>", methods=["DELETE"])
@swag_from(doc("resume_builder", "delete_session.yml"))
@jwt_required()
def delete_resume_builder_session(session_id: str):
    user_id = current_user_id()
    try:
        delete_session(session_id=session_id, user_id=user_id)
        return api_ok(
            data={"session_id": session_id},
            message="نشست رزومه‌ساز حذف شد.",
            http_status=200,
        )
    except SessionNotFoundError:
        return api_error("نشست رزومه‌ساز یافت نشد یا منقضی شده است.", 404, code="SESSION_NOT_FOUND")

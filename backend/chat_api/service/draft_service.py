from ..extensions import db
from ..models.chat import Chat
from ..models.job import Job
from ..models.job_card import JobCard
from ..models.message import Message
from ..models.resume import Resume
from ..models.workflow import ChatWorkflowContext
from .billing import get_job_search_billing_info, BillingConfigError


MODE_GUIDANCE = {
    "resume_builder": {
        "suggested_content": "می‌خواهم یک رزومه حرفه‌ای بسازم.",
        "guidance": "اطلاعات شغلی، عنوان هدف، مهارت‌ها یا سوابق خود را بنویسید تا مرحله‌به‌مرحله رزومه شما را بسازیم.",
    },
    "job_search": {
        "suggested_content": "با استفاده از این رزومه فرصت‌های شغلی مناسب را پیدا کن.",
        "guidance": "رزومه خود را وارد کنید، از «رزومه‌های من» انتخاب کنید، یا عنوان شغلی و مهارت‌های مورد نظرتان را بنویسید.",
        "empty_suggested_content": "",
    },
    "interview": {
        "suggested_content": "مصاحبه آزمایشی برای این موقعیت شغلی را شروع کن.",
        "guidance": "یک آگهی شغلی انتخاب کنید یا عنوان و شرح شغل را به‌صورت دستی وارد کنید. افزودن رزومه اختیاری است.",
        "empty_suggested_content": "",
    },
}


def get_or_create_context(chat: Chat) -> ChatWorkflowContext:
    ctx = chat.workflow_context
    if not ctx:
        ctx = ChatWorkflowContext(chat_id=chat.chat_id)
        db.session.add(ctx)
        chat.workflow_context = ctx
    return ctx


def get_owned_resume(resume_id: int, user_id: int) -> Resume | None:
    return Resume.query.filter_by(id=resume_id, user_id=user_id).first()


def get_accessible_job(job_id: int) -> Job | None:
    return db.session.get(Job, job_id)


def validate_source_search_chat(source_chat_id: int, job_id: int, user_id: int) -> tuple[bool, str | None, int]:
    """
    Verify that source_search_chat_id belongs to user_id, has mode == 'job_search',
    and job_id appears in its persisted JobCard rows.
    Returns (ok, error_message, http_status).
    """
    src_chat = Chat.query.filter_by(chat_id=source_chat_id, user_id=user_id).first()
    if not src_chat:
        return False, "source search chat not found", 404
    if (src_chat.mode or "general") != "job_search":
        return False, "source_search_chat_id must reference a job_search chat", 400

    msg_ids = [
        m.message_id
        for m in Message.query.filter_by(chat_id=src_chat.chat_id, role="assistant").all()
    ]
    if not msg_ids:
        return False, "job_id was not found in the source search chat results", 400

    cards_rows = JobCard.query.filter(JobCard.message_id.in_(msg_ids)).all()
    for row in cards_rows:
        items = row.cards_json if isinstance(row.cards_json, list) else []
        for item in items:
            if isinstance(item, dict) and item.get("job_id") == job_id:
                return True, None, 200

    return False, "job_id was not found in the source search chat results", 400


def build_draft_payload(chat: Chat, user_id: int) -> dict | None:
    mode = chat.mode or "general"
    if mode == "general":
        return None

    ctx = chat.workflow_context
    attachments = []
    missing_attachments = []

    if ctx and ctx.selected_resume_id is not None:
        resume = get_owned_resume(ctx.selected_resume_id, user_id)
        if resume:
            attachments.append({
                "type": "resume",
                "id": resume.id,
                "title": resume.title,
                "preview_endpoint": f"/api/resumes/{resume.id}",
            })
        else:
            missing_attachments.append({
                "type": "resume",
                "id": ctx.selected_resume_id,
                "reason": "deleted_or_unavailable",
            })

    if mode == "interview" and ctx and ctx.selected_job_id is not None:
        job = get_accessible_job(ctx.selected_job_id)
        if job:
            attachments.append({
                "type": "job",
                "id": job.job_id,
                "title": job.job_title or "آگهی شغلی",
                "company_name": job.company_name,
                "location": job.location,
                "source": "catalog",
                "preview_endpoint": f"/api/jobs/{job.job_id}",
            })
        else:
            missing_attachments.append({
                "type": "job",
                "id": ctx.selected_job_id,
                "reason": "deleted_or_unavailable",
            })

    guidance_cfg = MODE_GUIDANCE.get(mode, {})
    has_primary_attachment = (
        any(a["type"] == "resume" for a in attachments)
        if mode == "job_search"
        else any(a["type"] == "job" for a in attachments)
        if mode == "interview"
        else False
    )

    if mode == "resume_builder":
        suggested_content = guidance_cfg.get("suggested_content", "")
    elif has_primary_attachment:
        suggested_content = guidance_cfg.get("suggested_content", "")
    else:
        suggested_content = guidance_cfg.get("empty_suggested_content", "")

    draft = {
        "version": chat.draft_version or 1,
        "suggested_content": suggested_content,
        "guidance": guidance_cfg.get("guidance", ""),
        "attachments": attachments,
    }
    if missing_attachments:
        draft["missing_attachments"] = missing_attachments

    if mode == "job_search":
        try:
            draft["billing"] = get_job_search_billing_info()
        except BillingConfigError as exc:
            from chat_api.errors import get_error

            error_key = getattr(exc, "error_key", "billing.notConfigured")
            entry = get_error(error_key)
            draft["billing"] = {
                "enabled": None,
                "configured": False,
                "errorKey": error_key,
                "errorCode": entry.code,
                "error_code": error_key,
                "message": str(exc),
            }

    if mode == "interview" and ctx and ctx.source_search_chat_id:
        draft["provenance"] = {
            "source_search_chat_id": ctx.source_search_chat_id,
        }

    return draft

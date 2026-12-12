from flasgger import swag_from
from flask import Blueprint, Response, current_app, request
from flask_jwt_extended import jwt_required
from sqlalchemy import func, or_

from chat_api.models import (
    Bookmark,
    Chat,
    ChatWorkflowContext,
    Job,
    Message,
    Resume,
    SupportTicket,
    SystemLog,
    TICKET_CATEGORIES,
    TICKET_PRIORITIES,
    TICKET_STATUSES,
    User,
    UserWallet,
    WalletLedger,
    WalletReservation,
    WorkflowOperation,
)
from chat_api.service.admin_service import (
    build_dashboard_stats,
    build_logs_query,
    export_logs_csv,
)
from chat_api.service.audit_log import record_audit_log
from chat_api.service.auth_validators import (
    normalize_iranian_phone,
    validate_email,
    validate_phone_number,
    validate_username,
)
from chat_api.service.billing import (
    BillingConfigError,
    InsufficientWalletBalanceError,
    admin_adjust_wallet,
    get_job_search_billing_info,
    get_wallet_balance,
    reconcile_expired_reservations,
)
from chat_api.service.docs_path import doc
from chat_api.service.role_validator import require_admin_role
from chat_api.service.support_service import (
    SupportDomainError,
    add_admin_ticket_reply,
)

from ..extensions import db
from ..utils.response_utils import api_error_from_key, api_ok

admin_bp = Blueprint("admin", __name__)


def _require_admin():
    """Verify admin role from DB; returns (admin_user, error_response)."""
    return require_admin_role()


def _parse_pagination(default_per_page: int = 20):
    try:
        page = max(int(request.args.get("page", 1)), 1)
        per_page = min(max(int(request.args.get("per_page", default_per_page)), 1), 100)
        return page, per_page, None
    except (TypeError, ValueError):
        return 1, default_per_page, api_error_from_key("validation.invalidPagination")


def _validation_error_response(err):
    if isinstance(err, tuple):
        return api_error_from_key(err[0], params=err[1])
    return api_error_from_key(err)


# -------------------------
# Dashboard Stats
# -------------------------

@admin_bp.route("/admin/stats", methods=["GET"])
@swag_from(doc("admin", "get_dashboard_stats.yml"))
@jwt_required()
def get_dashboard_stats():
    _, error_response = _require_admin()
    if error_response:
        return error_response

    try:
        stats = build_dashboard_stats()
        return api_ok(data=stats, message="admin stats retrieved", http_status=200)
    except Exception as e:
        current_app.logger.exception("Admin stats error: %s", e)
        return api_error_from_key("admin.statsFailed")


# -------------------------
# Users: list + detail + edit + role + wallet + delete
# -------------------------

@admin_bp.route("/admin/users", methods=["GET"])
@swag_from(doc("admin", "get_users.yml"))
@jwt_required()
def get_users():
    _, error_response = _require_admin()
    if error_response:
        return error_response

    page, per_page, page_err = _parse_pagination(20)
    if page_err:
        return page_err

    try:
        q = (request.args.get("q") or "").strip()
        role_filter = (request.args.get("role") or "").strip().lower()
        provider_filter = (request.args.get("auth_provider") or "").strip().lower()

        query = db.session.query(User)

        if q:
            like = f"%{q}%"
            query = query.filter(
                or_(
                    User.username.ilike(like),
                    User.email.ilike(like),
                    User.phone_number.ilike(like),
                    User.full_name.ilike(like),
                )
            )
        if role_filter:
            query = query.filter(func.lower(User.role) == role_filter)
        if provider_filter:
            query = query.filter(func.lower(User.auth_provider) == provider_filter)

        total = query.count()
        users = (
            query.order_by(User.created_at.desc())
            .offset((page - 1) * per_page)
            .limit(per_page)
            .all()
        )

        user_ids = [u.user_id for u in users]
        wallets_map = {}
        chats_count_map = {}
        resumes_count_map = {}
        tickets_count_map = {}

        if user_ids:
            wallets_map = {
                w.user_id: w.balance
                for w in UserWallet.query.filter(UserWallet.user_id.in_(user_ids)).all()
            }
            chats_count_map = dict(
                db.session.query(Chat.user_id, func.count(Chat.chat_id))
                .filter(Chat.user_id.in_(user_ids))
                .group_by(Chat.user_id)
                .all()
            )
            resumes_count_map = dict(
                db.session.query(Resume.user_id, func.count(Resume.id))
                .filter(Resume.user_id.in_(user_ids))
                .group_by(Resume.user_id)
                .all()
            )
            tickets_count_map = dict(
                db.session.query(SupportTicket.user_id, func.count(SupportTicket.ticket_id))
                .filter(SupportTicket.user_id.in_(user_ids))
                .group_by(SupportTicket.user_id)
                .all()
            )

        users_payload = []
        for u in users:
            item = u.to_dict()
            item["wallet_balance"] = int(wallets_map.get(u.user_id, 0))
            item["chats_count"] = int(chats_count_map.get(u.user_id, 0))
            item["resumes_count"] = int(resumes_count_map.get(u.user_id, 0))
            item["tickets_count"] = int(tickets_count_map.get(u.user_id, 0))
            users_payload.append(item)

        return api_ok(
            data={
                "users": users_payload,
                "total": total,
                "page": page,
                "pages": (total + per_page - 1) // per_page if total else 0,
            },
            message="ok",
            http_status=200,
        )
    except Exception as e:
        current_app.logger.exception("Admin get_users error: %s", e)
        return api_error_from_key("admin.usersFetchFailed")


@admin_bp.route("/admin/users/<int:target_user_id>", methods=["GET"])
@swag_from(doc("admin", "get_user_detail.yml"))
@jwt_required()
def get_user_detail(target_user_id: int):
    _, error_response = _require_admin()
    if error_response:
        return error_response

    target = db.session.get(User, target_user_id)
    if not target:
        return api_error_from_key("admin.userNotFound")

    try:
        chats_count = (
            db.session.query(func.count(Chat.chat_id))
            .filter(Chat.user_id == target_user_id)
            .scalar()
            or 0
        )
        messages_count = (
            db.session.query(func.count(Message.message_id))
            .join(Chat, Chat.chat_id == Message.chat_id)
            .filter(Chat.user_id == target_user_id)
            .scalar()
            or 0
        )
        resumes_count = (
            db.session.query(func.count(Resume.id))
            .filter(Resume.user_id == target_user_id)
            .scalar()
            or 0
        )
        bookmarks_count = (
            db.session.query(func.count(Bookmark.id))
            .filter(Bookmark.user_id == target_user_id)
            .scalar()
            or 0
        )
        tickets_count = (
            db.session.query(func.count(SupportTicket.ticket_id))
            .filter(SupportTicket.user_id == target_user_id)
            .scalar()
            or 0
        )

        ledger_rows = (
            WalletLedger.query.filter_by(user_id=target_user_id)
            .order_by(WalletLedger.created_at.desc(), WalletLedger.ledger_id.desc())
            .limit(10)
            .all()
        )
        recent_chats = (
            Chat.query.filter_by(user_id=target_user_id)
            .order_by(Chat.updated_at.desc())
            .limit(10)
            .all()
        )
        recent_logs = (
            SystemLog.query.filter_by(actor_user_id=target_user_id)
            .order_by(SystemLog.created_at.desc(), SystemLog.log_id.desc())
            .limit(10)
            .all()
        )

        return api_ok(
            data={
                "user": target.to_dict(),
                "wallet_balance": get_wallet_balance(target_user_id),
                "counts": {
                    "chats": int(chats_count),
                    "messages": int(messages_count),
                    "resumes": int(resumes_count),
                    "bookmarks": int(bookmarks_count),
                    "tickets": int(tickets_count),
                },
                "recent_ledger": [
                    {
                        "ledger_id": r.ledger_id,
                        "event_type": r.event_type,
                        "amount_delta": r.amount_delta,
                        "balance_after": r.balance_after,
                        "metadata": r.metadata_json,
                        "created_at": r.created_at.isoformat() if r.created_at else None,
                    }
                    for r in ledger_rows
                ],
                "recent_chats": [c.to_dict() for c in recent_chats],
                "recent_logs": [l.to_dict(include_details=False) for l in recent_logs],
            },
            message="ok",
            http_status=200,
        )
    except Exception as e:
        current_app.logger.exception("Admin get_user_detail error: %s", e)
        return api_error_from_key("admin.usersFetchFailed")


@admin_bp.route("/admin/users/<int:target_user_id>", methods=["PATCH"])
@swag_from(doc("admin", "update_user.yml"))
@jwt_required()
def update_user(target_user_id: int):
    admin, error_response = _require_admin()
    if error_response:
        return error_response

    target = db.session.get(User, target_user_id)
    if not target:
        return api_error_from_key("admin.userNotFound")

    data = request.get_json(silent=True) or {}
    changes = {}

    if "full_name" in data:
        full_name = str(data.get("full_name") or "").strip() or None
        if full_name and len(full_name) > 255:
            return api_error_from_key(
                "validation.entryTooLong", params={"entry": "full_name", "max": 255}
            )
        if target.full_name != full_name:
            changes["full_name"] = {"from": target.full_name, "to": full_name}
            target.full_name = full_name

    if "username" in data:
        raw_username = str(data.get("username") or "").strip().lower()
        err = validate_username(raw_username)
        if err:
            return _validation_error_response(err)
        existing = User.query.filter_by(username=raw_username).first()
        if existing and existing.user_id != target.user_id:
            return api_error_from_key("users.usernameTaken")
        if target.username != raw_username:
            changes["username"] = {"from": target.username, "to": raw_username}
            target.username = raw_username

    if "email" in data:
        raw_email = str(data.get("email") or "").strip().lower() or None
        if raw_email:
            err = validate_email(raw_email)
            if err:
                return _validation_error_response(err)
            existing = User.query.filter(func.lower(User.email) == raw_email).first()
            if existing and existing.user_id != target.user_id:
                return api_error_from_key("users.emailExists")
        if target.email != raw_email:
            changes["email"] = {"from": target.email, "to": raw_email}
            target.email = raw_email

    if "phone_number" in data:
        raw_phone = str(data.get("phone_number") or "").strip()
        if raw_phone:
            err = validate_phone_number(raw_phone)
            if err:
                return _validation_error_response(err)
            normalized_phone = normalize_iranian_phone(raw_phone)
            if not normalized_phone:
                return api_error_from_key("auth.invalidIranianPhone")
            existing = User.query.filter_by(phone_number=normalized_phone).first()
            if existing and existing.user_id != target.user_id:
                return api_error_from_key("users.phoneExists")
        else:
            normalized_phone = None
        if target.phone_number != normalized_phone:
            changes["phone_number"] = {"from": target.phone_number, "to": normalized_phone}
            target.phone_number = normalized_phone

    if not changes:
        return api_error_from_key("validation.noValidFields")

    try:
        db.session.commit()
        record_audit_log(
            action="admin.user.updated",
            category="admin",
            level="info",
            actor=admin,
            target_type="user",
            target_id=target.user_id,
            message=f"Admin updated user {target.username}",
            details={"changes": changes},
        )
        return api_ok(
            data={"user": target.to_dict()},
            message="user updated",
            http_status=200,
        )
    except Exception as e:
        db.session.rollback()
        current_app.logger.exception("Admin update_user error: %s", e)
        return api_error_from_key("admin.userUpdateFailed")


@admin_bp.route("/admin/users/<int:target_user_id>/role", methods=["PATCH"])
@swag_from(doc("admin", "update_user_role.yml"))
@jwt_required()
def update_user_role(target_user_id: int):
    admin, error_response = _require_admin()
    if error_response:
        return error_response

    if admin.user_id == target_user_id:
        return api_error_from_key("admin.cannotChangeOwnRole")

    target = db.session.get(User, target_user_id)
    if not target:
        return api_error_from_key("admin.userNotFound")

    data = request.get_json(silent=True) or {}
    new_role = str(data.get("role") or "").strip().lower()
    if new_role not in ("user", "admin"):
        return api_error_from_key("admin.invalidRole")

    old_role = target.role
    try:
        target.role = new_role
        db.session.commit()
        record_audit_log(
            action="admin.user.role_changed",
            category="admin",
            level="warning" if new_role == "admin" else "info",
            actor=admin,
            target_type="user",
            target_id=target.user_id,
            message=f"Changed role of {target.username}: {old_role} -> {new_role}",
            details={"old_role": old_role, "new_role": new_role},
        )
        return api_ok(data={"user": target.to_dict()}, message="role updated", http_status=200)
    except Exception as e:
        db.session.rollback()
        current_app.logger.exception("Admin update_user_role error: %s", e)
        return api_error_from_key("admin.userUpdateFailed")


@admin_bp.route("/admin/users/<int:target_user_id>/wallet", methods=["POST"])
@swag_from(doc("admin", "adjust_user_wallet.yml"))
@jwt_required()
def adjust_user_wallet(target_user_id: int):
    admin, error_response = _require_admin()
    if error_response:
        return error_response

    target = db.session.get(User, target_user_id)
    if not target:
        return api_error_from_key("admin.userNotFound")

    data = request.get_json(silent=True) or {}
    raw_delta = data.get("amount_delta")
    if isinstance(raw_delta, bool):
        return api_error_from_key("admin.invalidCoinAmount")
    try:
        amount_delta = int(raw_delta)
    except (TypeError, ValueError):
        return api_error_from_key("admin.invalidCoinAmount")

    if amount_delta == 0:
        return api_error_from_key("admin.invalidCoinAmount")

    reason = str(data.get("reason") or "admin_adjustment").strip()[:300]

    try:
        result = admin_adjust_wallet(
            user_id=target_user_id,
            amount_delta=amount_delta,
            reason=reason,
            admin_user_id=admin.user_id,
        )
        record_audit_log(
            action="admin.wallet.adjusted",
            category="billing",
            level="info",
            actor=admin,
            target_type="user",
            target_id=target_user_id,
            message=f"Adjusted wallet for {target.username} by {amount_delta:+d} coins",
            details={**result, "reason": reason},
        )
        return api_ok(data=result, message="wallet updated", http_status=200)
    except InsufficientWalletBalanceError:
        return api_error_from_key("admin.insufficientWalletBalance")
    except Exception as e:
        db.session.rollback()
        current_app.logger.exception("Admin adjust_user_wallet error: %s", e)
        return api_error_from_key("admin.walletAdjustFailed")


@admin_bp.route("/admin/users/<int:target_user_id>", methods=["DELETE"])
@swag_from(doc("admin", "delete_user.yml"))
@jwt_required()
def delete_user(target_user_id):
    admin, error_response = _require_admin()
    if error_response:
        return error_response

    if admin.user_id == target_user_id:
        return api_error_from_key("admin.cannotDeleteSelf")

    target = db.session.get(User, target_user_id)
    if not target:
        return api_error_from_key("admin.userNotFound")

    deleted_username = target.username
    deleted_phone = target.phone_number

    try:
        db.session.delete(target)
        db.session.commit()
        record_audit_log(
            action="admin.user.deleted",
            category="admin",
            level="warning",
            actor=admin,
            target_type="user",
            target_id=target_user_id,
            message=f"Deleted user {deleted_username}",
            details={"username": deleted_username, "phone_number": deleted_phone},
        )
        return api_ok(data=None, message="user deleted", http_status=200)
    except Exception as e:
        db.session.rollback()
        current_app.logger.exception("Admin delete_user error: %s", e)
        return api_error_from_key("admin.userDeleteFailed")


# -------------------------
# Jobs: list + create + detail + update + delete
# -------------------------

@admin_bp.route("/admin/jobs", methods=["GET"])
@swag_from(doc("admin", "get_jobs.yml"))
@jwt_required()
def get_jobs():
    _, error_response = _require_admin()
    if error_response:
        return error_response

    page, per_page, page_err = _parse_pagination(20)
    if page_err:
        return page_err

    try:
        q = (request.args.get("q") or "").strip()
        source_site = (request.args.get("source_site") or "").strip()
        location = (request.args.get("location") or "").strip()
        has_embedding = (request.args.get("has_embedding") or "").strip().lower()

        query = db.session.query(Job)

        if q:
            like = f"%{q}%"
            query = query.filter(
                or_(
                    Job.job_title.ilike(like),
                    Job.company_name.ilike(like),
                    Job.raw_text.ilike(like),
                )
            )

        if source_site:
            query = query.filter(Job.source_site.ilike(f"%{source_site}%"))

        if location:
            query = query.filter(Job.location.ilike(f"%{location}%"))

        if has_embedding == "true":
            query = query.filter(Job.embedding.isnot(None))
        elif has_embedding == "false":
            query = query.filter(Job.embedding.is_(None))

        total = query.count()
        jobs = (
            query.order_by(Job.job_id.desc())
            .offset((page - 1) * per_page)
            .limit(per_page)
            .all()
        )

        jobs_data = [
            {
                "job_id": j.job_id,
                "job_url": j.job_url,
                "source_site": j.source_site,
                "job_title": j.job_title,
                "company_name": j.company_name,
                "location": j.location,
                "paycheck": j.paycheck,
                "requirements": j.requirements,
                "has_embedding": j.embedding is not None,
            }
            for j in jobs
        ]

        return api_ok(
            data={
                "jobs": jobs_data,
                "total": total,
                "page": page,
                "pages": (total + per_page - 1) // per_page if total else 0,
            },
            message="ok",
            http_status=200,
        )
    except Exception as e:
        current_app.logger.exception("Admin get_jobs error: %s", e)
        return api_error_from_key("admin.jobsFetchFailed")


@admin_bp.route("/admin/jobs", methods=["POST"])
@swag_from(doc("admin", "create_job.yml"))
@jwt_required()
def create_job():
    admin, error_response = _require_admin()
    if error_response:
        return error_response

    data = request.get_json(silent=True) or {}
    job_url = str(data.get("job_url") or "").strip()
    job_title = str(data.get("job_title") or "").strip()
    company_name = str(data.get("company_name") or "").strip()
    location = str(data.get("location") or "").strip() or None
    paycheck = str(data.get("paycheck") or "").strip() or None
    source_site = str(data.get("source_site") or "").strip() or None
    raw_text = str(data.get("raw_text") or "").strip()
    requirements = data.get("requirements")

    if not job_url:
        return api_error_from_key("validation.entryRequired", params={"entry": "jobUrl"})
    if not job_title:
        return api_error_from_key("validation.entryRequired", params={"entry": "jobTitle"})
    if not company_name:
        return api_error_from_key("validation.entryRequired", params={"entry": "companyName"})
    if not raw_text:
        return api_error_from_key("validation.entryRequired", params={"entry": "content"})
    if not isinstance(requirements, (list, dict, type(None))):
        return api_error_from_key("validation.requirementsType")

    if Job.query.filter_by(job_url=job_url).first():
        return api_error_from_key("admin.jobUrlExists")

    try:
        job = Job(
            job_url=job_url,
            job_title=job_title,
            company_name=company_name,
            location=location,
            paycheck=paycheck,
            source_site=source_site,
            requirements=requirements,
            raw_text=raw_text,
        )
        db.session.add(job)
        db.session.commit()
        record_audit_log(
            action="admin.job.created",
            category="job",
            level="info",
            actor=admin,
            target_type="job",
            target_id=job.job_id,
            message=f"Created job '{job.job_title}' at {job.company_name}",
        )
        return api_ok(
            data={
                "job_id": job.job_id,
                "job_url": job.job_url,
                "source_site": job.source_site,
                "job_title": job.job_title,
                "company_name": job.company_name,
                "location": job.location,
                "paycheck": job.paycheck,
                "requirements": job.requirements,
                "has_embedding": job.embedding is not None,
            },
            message="job created",
            http_status=201,
        )
    except Exception as e:
        db.session.rollback()
        current_app.logger.exception("Admin create_job error: %s", e)
        return api_error_from_key("admin.jobCreateFailed")


@admin_bp.route("/admin/jobs/<int:job_id>", methods=["GET"])
@swag_from(doc("admin", "get_job.yml"))
@jwt_required()
def get_job(job_id):
    _, error_response = _require_admin()
    if error_response:
        return error_response

    job = db.session.get(Job, job_id)
    if not job:
        return api_error_from_key("admin.jobNotFound")

    return api_ok(
        data={
            "job_id": job.job_id,
            "job_url": job.job_url,
            "source_site": job.source_site,
            "job_title": job.job_title,
            "company_name": job.company_name,
            "location": job.location,
            "paycheck": job.paycheck,
            "requirements": job.requirements,
            "raw_text": job.raw_text,
            "has_embedding": job.embedding is not None,
        },
        message="ok",
        http_status=200,
    )


@admin_bp.route("/admin/jobs/<int:job_id>", methods=["PATCH"])
@swag_from(doc("admin", "update_job.yml"))
@jwt_required()
def update_job(job_id):
    admin, error_response = _require_admin()
    if error_response:
        return error_response

    job = db.session.get(Job, job_id)
    if not job:
        return api_error_from_key("admin.jobNotFound")

    data = request.get_json(silent=True) or {}

    EDITABLE_FIELDS = (
        "job_title",
        "company_name",
        "location",
        "paycheck",
        "requirements",
        "raw_text",
        "source_site",
    )
    updated = False
    updated_fields = []

    for field in EDITABLE_FIELDS:
        if field in data:
            value = data[field]
            if field == "requirements":
                if not isinstance(value, (list, dict, type(None))):
                    return api_error_from_key("validation.requirementsType")
            elif field != "requirements" and value is not None:
                value = str(value).strip()
                if field in ("job_title", "company_name") and not value:
                    return api_error_from_key(
                        "validation.entryEmpty", params={"entry": field}
                    )
            setattr(job, field, value)
            updated = True
            updated_fields.append(field)

    if not updated:
        return api_error_from_key("validation.noValidFields")

    try:
        db.session.commit()
        record_audit_log(
            action="admin.job.updated",
            category="job",
            level="info",
            actor=admin,
            target_type="job",
            target_id=job.job_id,
            message=f"Updated job #{job.job_id}",
            details={"fields": updated_fields},
        )
        return api_ok(
            data={
                "job_id": job.job_id,
                "job_title": job.job_title,
                "company_name": job.company_name,
                "location": job.location,
                "paycheck": job.paycheck,
                "requirements": job.requirements,
                "source_site": job.source_site,
            },
            message="job updated",
            http_status=200,
        )
    except Exception as e:
        db.session.rollback()
        current_app.logger.exception("Admin update_job error: %s", e)
        return api_error_from_key("admin.jobUpdateFailed")


@admin_bp.route("/admin/jobs/<int:job_id>", methods=["DELETE"])
@swag_from(doc("admin", "delete_job.yml"))
@jwt_required()
def delete_job(job_id):
    admin, error_response = _require_admin()
    if error_response:
        return error_response

    job = db.session.get(Job, job_id)
    if not job:
        return api_error_from_key("admin.jobNotFound")

    job_title = job.job_title
    try:
        db.session.delete(job)
        db.session.commit()
        record_audit_log(
            action="admin.job.deleted",
            category="job",
            level="warning",
            actor=admin,
            target_type="job",
            target_id=job_id,
            message=f"Deleted job #{job_id} ({job_title})",
        )
        return api_ok(data=None, message="job deleted", http_status=200)
    except Exception as e:
        db.session.rollback()
        current_app.logger.exception("Admin delete_job error: %s", e)
        return api_error_from_key("admin.jobDeleteFailed")


# -------------------------
# Chats & Workflow Operations
# -------------------------

@admin_bp.route("/admin/chats", methods=["GET"])
@swag_from(doc("admin", "get_chats.yml"))
@jwt_required()
def get_chats():
    _, error_response = _require_admin()
    if error_response:
        return error_response

    page, per_page, page_err = _parse_pagination(20)
    if page_err:
        return page_err

    try:
        q = (request.args.get("q") or "").strip()
        mode = (request.args.get("mode") or "").strip().lower()
        workflow_status = (request.args.get("workflow_status") or "").strip().lower()
        user_id_raw = (request.args.get("user_id") or "").strip()

        query = db.session.query(Chat, User).join(User, Chat.user_id == User.user_id)

        if q:
            like = f"%{q}%"
            query = query.filter(
                or_(
                    Chat.title.ilike(like),
                    User.username.ilike(like),
                    User.phone_number.ilike(like),
                )
            )
        if mode:
            query = query.filter(Chat.mode == mode)
        if workflow_status:
            query = query.filter(Chat.workflow_status == workflow_status)
        if user_id_raw.isdigit():
            query = query.filter(Chat.user_id == int(user_id_raw))

        total = query.count()
        rows = (
            query.order_by(Chat.updated_at.desc(), Chat.chat_id.desc())
            .offset((page - 1) * per_page)
            .limit(per_page)
            .all()
        )

        chat_ids = [c.chat_id for c, _ in rows]
        msg_counts = {}
        if chat_ids:
            msg_counts = dict(
                db.session.query(Message.chat_id, func.count(Message.message_id))
                .filter(Message.chat_id.in_(chat_ids))
                .group_by(Message.chat_id)
                .all()
            )

        chats_data = []
        for chat, owner in rows:
            item = chat.to_dict()
            item["messages_count"] = int(msg_counts.get(chat.chat_id, 0))
            item["user"] = {
                "user_id": owner.user_id,
                "username": owner.username,
                "full_name": owner.full_name,
                "phone_number": owner.phone_number,
            }
            chats_data.append(item)

        return api_ok(
            data={
                "chats": chats_data,
                "total": total,
                "page": page,
                "pages": (total + per_page - 1) // per_page if total else 0,
            },
            message="ok",
            http_status=200,
        )
    except Exception as e:
        current_app.logger.exception("Admin get_chats error: %s", e)
        return api_error_from_key("admin.chatsFetchFailed")


@admin_bp.route("/admin/chats/<int:chat_id>", methods=["GET"])
@swag_from(doc("admin", "get_chat_detail.yml"))
@jwt_required()
def get_chat_detail(chat_id: int):
    _, error_response = _require_admin()
    if error_response:
        return error_response

    chat = db.session.get(Chat, chat_id)
    if not chat:
        return api_error_from_key("admin.chatNotFound")

    try:
        owner = db.session.get(User, chat.user_id)
        ctx = db.session.get(ChatWorkflowContext, chat_id)
        ops = (
            WorkflowOperation.query.filter_by(chat_id=chat_id)
            .order_by(WorkflowOperation.created_at.desc())
            .all()
        )
        return api_ok(
            data={
                "chat": chat.to_dict(include_messages=True),
                "user": owner.to_dict() if owner else None,
                "workflow_context": (
                    {
                        "selected_resume_id": ctx.selected_resume_id,
                        "selected_job_id": ctx.selected_job_id,
                        "source_search_chat_id": ctx.source_search_chat_id,
                        "job_source": ctx.job_source,
                        "snapshot_json": ctx.snapshot_json,
                    }
                    if ctx
                    else None
                ),
                "operations": [op.to_dict() for op in ops],
            },
            message="ok",
            http_status=200,
        )
    except Exception as e:
        current_app.logger.exception("Admin get_chat_detail error: %s", e)
        return api_error_from_key("admin.chatsFetchFailed")


@admin_bp.route("/admin/chats/<int:chat_id>", methods=["DELETE"])
@swag_from(doc("admin", "delete_chat.yml"))
@jwt_required()
def delete_chat(chat_id: int):
    admin, error_response = _require_admin()
    if error_response:
        return error_response

    chat = db.session.get(Chat, chat_id)
    if not chat:
        return api_error_from_key("admin.chatNotFound")

    chat_title = chat.title
    owner_id = chat.user_id
    try:
        db.session.delete(chat)
        db.session.commit()
        record_audit_log(
            action="admin.chat.deleted",
            category="chat",
            level="warning",
            actor=admin,
            target_type="chat",
            target_id=chat_id,
            message=f"Deleted chat #{chat_id} ({chat_title})",
            details={"owner_user_id": owner_id},
        )
        return api_ok(data=None, message="chat deleted", http_status=200)
    except Exception as e:
        db.session.rollback()
        current_app.logger.exception("Admin delete_chat error: %s", e)
        return api_error_from_key("admin.chatDeleteFailed")


@admin_bp.route("/admin/operations", methods=["GET"])
@swag_from(doc("admin", "get_operations.yml"))
@jwt_required()
def get_operations():
    _, error_response = _require_admin()
    if error_response:
        return error_response

    page, per_page, page_err = _parse_pagination(20)
    if page_err:
        return page_err

    try:
        q = (request.args.get("q") or "").strip()
        status = (request.args.get("status") or "").strip().lower()
        mode = (request.args.get("mode") or "").strip().lower()

        query = db.session.query(WorkflowOperation, User).join(
            User, WorkflowOperation.user_id == User.user_id
        )

        if q:
            like = f"%{q}%"
            query = query.filter(
                or_(
                    WorkflowOperation.error_code.ilike(like),
                    WorkflowOperation.error_message.ilike(like),
                    User.username.ilike(like),
                    User.phone_number.ilike(like),
                )
            )
        if status:
            query = query.filter(WorkflowOperation.status == status)
        if mode:
            query = query.filter(WorkflowOperation.mode == mode)

        total = query.count()
        rows = (
            query.order_by(
                WorkflowOperation.created_at.desc(),
                WorkflowOperation.operation_id.desc(),
            )
            .offset((page - 1) * per_page)
            .limit(per_page)
            .all()
        )

        items = []
        for op, owner in rows:
            item = op.to_dict()
            item["user_id"] = owner.user_id
            item["username"] = owner.username
            item["phone_number"] = owner.phone_number
            items.append(item)

        return api_ok(
            data={
                "operations": items,
                "total": total,
                "page": page,
                "pages": (total + per_page - 1) // per_page if total else 0,
            },
            message="ok",
            http_status=200,
        )
    except Exception as e:
        current_app.logger.exception("Admin get_operations error: %s", e)
        return api_error_from_key("admin.chatsFetchFailed")


# -------------------------
# Resumes
# -------------------------

@admin_bp.route("/admin/resumes", methods=["GET"])
@swag_from(doc("admin", "get_resumes.yml"))
@jwt_required()
def get_resumes():
    _, error_response = _require_admin()
    if error_response:
        return error_response

    page, per_page, page_err = _parse_pagination(20)
    if page_err:
        return page_err

    try:
        q = (request.args.get("q") or "").strip()
        user_id_raw = (request.args.get("user_id") or "").strip()

        query = db.session.query(Resume, User).join(User, Resume.user_id == User.user_id)
        if q:
            like = f"%{q}%"
            query = query.filter(
                or_(
                    Resume.title.ilike(like),
                    Resume.content.ilike(like),
                    User.username.ilike(like),
                    User.phone_number.ilike(like),
                )
            )
        if user_id_raw.isdigit():
            query = query.filter(Resume.user_id == int(user_id_raw))

        total = query.count()
        rows = (
            query.order_by(Resume.updated_at.desc(), Resume.id.desc())
            .offset((page - 1) * per_page)
            .limit(per_page)
            .all()
        )

        resumes_data = [
            {
                "id": r.id,
                "user_id": r.user_id,
                "title": r.title,
                "content_preview": (r.content or "")[:220],
                "content_length": len(r.content or ""),
                "created_at": r.created_at.isoformat() if r.created_at else None,
                "updated_at": r.updated_at.isoformat() if r.updated_at else None,
                "user": {
                    "user_id": owner.user_id,
                    "username": owner.username,
                    "full_name": owner.full_name,
                    "phone_number": owner.phone_number,
                },
            }
            for r, owner in rows
        ]

        return api_ok(
            data={
                "resumes": resumes_data,
                "total": total,
                "page": page,
                "pages": (total + per_page - 1) // per_page if total else 0,
            },
            message="ok",
            http_status=200,
        )
    except Exception as e:
        current_app.logger.exception("Admin get_resumes error: %s", e)
        return api_error_from_key("admin.resumesFetchFailed")


@admin_bp.route("/admin/resumes/<int:resume_id>", methods=["GET"])
@swag_from(doc("admin", "get_resume_detail.yml"))
@jwt_required()
def get_resume_detail(resume_id: int):
    _, error_response = _require_admin()
    if error_response:
        return error_response

    resume = db.session.get(Resume, resume_id)
    if not resume:
        return api_error_from_key("admin.resumeNotFound")

    owner = db.session.get(User, resume.user_id)
    return api_ok(
        data={
            "resume": {
                "id": resume.id,
                "user_id": resume.user_id,
                "title": resume.title,
                "content": resume.content,
                "created_at": resume.created_at.isoformat() if resume.created_at else None,
                "updated_at": resume.updated_at.isoformat() if resume.updated_at else None,
                "user": owner.to_dict() if owner else None,
            }
        },
        message="ok",
        http_status=200,
    )


@admin_bp.route("/admin/resumes/<int:resume_id>", methods=["DELETE"])
@swag_from(doc("admin", "delete_resume.yml"))
@jwt_required()
def delete_resume(resume_id: int):
    admin, error_response = _require_admin()
    if error_response:
        return error_response

    resume = db.session.get(Resume, resume_id)
    if not resume:
        return api_error_from_key("admin.resumeNotFound")

    title = resume.title
    owner_id = resume.user_id
    try:
        db.session.delete(resume)
        db.session.commit()
        record_audit_log(
            action="admin.resume.deleted",
            category="resume",
            level="warning",
            actor=admin,
            target_type="resume",
            target_id=resume_id,
            message=f"Deleted resume #{resume_id} ({title})",
            details={"owner_user_id": owner_id},
        )
        return api_ok(data=None, message="resume deleted", http_status=200)
    except Exception as e:
        db.session.rollback()
        current_app.logger.exception("Admin delete_resume error: %s", e)
        return api_error_from_key("admin.resumeDeleteFailed")


# -------------------------
# Billing, Wallets & Reservations
# -------------------------

@admin_bp.route("/admin/billing/overview", methods=["GET"])
@swag_from(doc("admin", "get_billing_overview.yml"))
@jwt_required()
def get_billing_overview():
    _, error_response = _require_admin()
    if error_response:
        return error_response

    try:
        try:
            config_info = get_job_search_billing_info()
        except BillingConfigError:
            config_info = {
                "enabled": False,
                "cost_coins": 0,
                "mode": str(current_app.config.get("BILLING_MODE") or "unconfigured"),
            }

        wallets_count = db.session.query(func.count(UserWallet.user_id)).scalar() or 0
        total_balance = (
            db.session.query(func.coalesce(func.sum(UserWallet.balance), 0)).scalar() or 0
        )
        active_reservations = (
            db.session.query(func.count(WalletReservation.reservation_id))
            .filter(WalletReservation.status == "reserved")
            .scalar()
            or 0
        )
        captured_total = (
            db.session.query(func.coalesce(func.sum(WalletReservation.amount), 0))
            .filter(WalletReservation.status == "captured")
            .scalar()
            or 0
        )
        released_total = (
            db.session.query(func.coalesce(func.sum(WalletReservation.amount), 0))
            .filter(WalletReservation.status.in_(("released", "expired")))
            .scalar()
            or 0
        )

        return api_ok(
            data={
                "mode": config_info.get("mode", "disabled"),
                "enabled": bool(config_info.get("enabled")),
                "job_search_cost_coins": int(config_info.get("cost_coins") or 0),
                "wallets_count": int(wallets_count),
                "total_balance": int(total_balance),
                "active_reservations": int(active_reservations),
                "captured_total": int(captured_total),
                "released_total": int(released_total),
            },
            message="ok",
            http_status=200,
        )
    except Exception as e:
        current_app.logger.exception("Admin get_billing_overview error: %s", e)
        return api_error_from_key("admin.billingFetchFailed")


@admin_bp.route("/admin/billing/ledger", methods=["GET"])
@swag_from(doc("admin", "get_billing_ledger.yml"))
@jwt_required()
def get_billing_ledger():
    _, error_response = _require_admin()
    if error_response:
        return error_response

    page, per_page, page_err = _parse_pagination(20)
    if page_err:
        return page_err

    try:
        q = (request.args.get("q") or "").strip()
        event_type = (request.args.get("event_type") or "").strip().lower()
        user_id_raw = (request.args.get("user_id") or "").strip()

        query = db.session.query(WalletLedger, User).join(
            User, WalletLedger.user_id == User.user_id
        )
        if q:
            like = f"%{q}%"
            query = query.filter(
                or_(
                    User.username.ilike(like),
                    User.phone_number.ilike(like),
                    WalletLedger.event_type.ilike(like),
                )
            )
        if event_type:
            query = query.filter(WalletLedger.event_type == event_type)
        if user_id_raw.isdigit():
            query = query.filter(WalletLedger.user_id == int(user_id_raw))

        total = query.count()
        rows = (
            query.order_by(
                WalletLedger.created_at.desc(),
                WalletLedger.ledger_id.desc(),
            )
            .offset((page - 1) * per_page)
            .limit(per_page)
            .all()
        )

        entries = [
            {
                "ledger_id": entry.ledger_id,
                "user_id": entry.user_id,
                "username": owner.username,
                "phone_number": owner.phone_number,
                "reservation_id": entry.reservation_id,
                "event_type": entry.event_type,
                "amount_delta": entry.amount_delta,
                "balance_after": entry.balance_after,
                "metadata": entry.metadata_json,
                "created_at": entry.created_at.isoformat() if entry.created_at else None,
            }
            for entry, owner in rows
        ]

        return api_ok(
            data={
                "entries": entries,
                "total": total,
                "page": page,
                "pages": (total + per_page - 1) // per_page if total else 0,
            },
            message="ok",
            http_status=200,
        )
    except Exception as e:
        current_app.logger.exception("Admin get_billing_ledger error: %s", e)
        return api_error_from_key("admin.billingFetchFailed")


@admin_bp.route("/admin/billing/reservations", methods=["GET"])
@swag_from(doc("admin", "get_billing_reservations.yml"))
@jwt_required()
def get_billing_reservations():
    _, error_response = _require_admin()
    if error_response:
        return error_response

    page, per_page, page_err = _parse_pagination(20)
    if page_err:
        return page_err

    try:
        status = (request.args.get("status") or "").strip().lower()
        user_id_raw = (request.args.get("user_id") or "").strip()

        query = db.session.query(WalletReservation, User).join(
            User, WalletReservation.user_id == User.user_id
        )
        if status:
            query = query.filter(WalletReservation.status == status)
        if user_id_raw.isdigit():
            query = query.filter(WalletReservation.user_id == int(user_id_raw))

        total = query.count()
        rows = (
            query.order_by(
                WalletReservation.created_at.desc(),
                WalletReservation.reservation_id.desc(),
            )
            .offset((page - 1) * per_page)
            .limit(per_page)
            .all()
        )

        reservations = [
            {
                "reservation_id": res.reservation_id,
                "user_id": res.user_id,
                "username": owner.username,
                "phone_number": owner.phone_number,
                "chat_id": res.chat_id,
                "operation_id": res.operation_id,
                "amount": res.amount,
                "status": res.status,
                "expires_at": res.expires_at.isoformat() if res.expires_at else None,
                "created_at": res.created_at.isoformat() if res.created_at else None,
                "finalized_at": res.finalized_at.isoformat() if res.finalized_at else None,
            }
            for res, owner in rows
        ]

        return api_ok(
            data={
                "reservations": reservations,
                "total": total,
                "page": page,
                "pages": (total + per_page - 1) // per_page if total else 0,
            },
            message="ok",
            http_status=200,
        )
    except Exception as e:
        current_app.logger.exception("Admin get_billing_reservations error: %s", e)
        return api_error_from_key("admin.billingFetchFailed")


@admin_bp.route("/admin/billing/reconcile", methods=["POST"])
@swag_from(doc("admin", "reconcile_billing.yml"))
@jwt_required()
def reconcile_billing():
    admin, error_response = _require_admin()
    if error_response:
        return error_response

    try:
        reconciled_count = reconcile_expired_reservations()
        record_audit_log(
            action="admin.billing.reconciled",
            category="billing",
            level="info",
            actor=admin,
            message=f"Reconciled {reconciled_count} expired coin reservations",
            details={"reconciled_count": reconciled_count},
        )
        return api_ok(
            data={"reconciled_count": reconciled_count},
            message="reconciled",
            http_status=200,
        )
    except Exception as e:
        db.session.rollback()
        current_app.logger.exception("Admin reconcile_billing error: %s", e)
        return api_error_from_key("admin.reconcileFailed")


# -------------------------
# Support Tickets (Admin)
# -------------------------

@admin_bp.route("/admin/tickets", methods=["GET"])
@swag_from(doc("admin", "get_tickets.yml"))
@jwt_required()
def get_admin_tickets():
    _, error_response = _require_admin()
    if error_response:
        return error_response

    page, per_page, page_err = _parse_pagination(20)
    if page_err:
        return page_err

    try:
        q = (request.args.get("q") or "").strip()
        status = (request.args.get("status") or "").strip().lower()
        priority = (request.args.get("priority") or "").strip().lower()
        category = (request.args.get("category") or "").strip().lower()

        if status and status not in TICKET_STATUSES:
            return api_error_from_key("support.invalidStatus")
        if priority and priority not in TICKET_PRIORITIES:
            return api_error_from_key("support.invalidPriority")
        if category and category not in TICKET_CATEGORIES:
            return api_error_from_key("support.invalidCategory")

        query = db.session.query(SupportTicket).join(
            User, SupportTicket.user_id == User.user_id
        )

        if q:
            like = f"%{q}%"
            filters = [
                SupportTicket.subject.ilike(like),
                SupportTicket.contact_email.ilike(like),
                SupportTicket.contact_phone.ilike(like),
                User.username.ilike(like),
                User.phone_number.ilike(like),
                User.email.ilike(like),
            ]
            if q.upper().startswith("TKT-") and q[4:].isdigit():
                filters.append(SupportTicket.ticket_id == int(q[4:]))
            elif q.isdigit():
                filters.append(SupportTicket.ticket_id == int(q))
            query = query.filter(or_(*filters))

        if status:
            query = query.filter(SupportTicket.status == status)
        if priority:
            query = query.filter(SupportTicket.priority == priority)
        if category:
            query = query.filter(SupportTicket.category == category)

        total = query.count()
        tickets = (
            query.order_by(SupportTicket.updated_at.desc(), SupportTicket.ticket_id.desc())
            .offset((page - 1) * per_page)
            .limit(per_page)
            .all()
        )

        counts_rows = (
            db.session.query(SupportTicket.status, func.count(SupportTicket.ticket_id))
            .group_by(SupportTicket.status)
            .all()
        )
        counts_by_status = {"open": 0, "in_progress": 0, "answered": 0, "closed": 0}
        for st, cnt in counts_rows:
            if st:
                counts_by_status[st] = int(cnt or 0)

        return api_ok(
            data={
                "tickets": [
                    t.to_dict(include_messages=False, include_admin_fields=True)
                    for t in tickets
                ],
                "counts_by_status": counts_by_status,
                "total": total,
                "page": page,
                "pages": (total + per_page - 1) // per_page if total else 0,
            },
            message="ok",
            http_status=200,
        )
    except Exception as e:
        current_app.logger.exception("Admin get_admin_tickets error: %s", e)
        return api_error_from_key("support.fetchFailed")


@admin_bp.route("/admin/tickets/<int:ticket_id>", methods=["GET"])
@swag_from(doc("admin", "get_ticket_detail.yml"))
@jwt_required()
def get_admin_ticket_detail(ticket_id: int):
    _, error_response = _require_admin()
    if error_response:
        return error_response

    ticket = db.session.get(SupportTicket, ticket_id)
    if not ticket:
        return api_error_from_key("support.ticketNotFound")

    return api_ok(
        data={"ticket": ticket.to_dict(include_messages=True, include_admin_fields=True)},
        message="ok",
        http_status=200,
    )


@admin_bp.route("/admin/tickets/<int:ticket_id>/reply", methods=["POST"])
@swag_from(doc("admin", "reply_ticket.yml"))
@jwt_required()
def reply_admin_ticket(ticket_id: int):
    admin, error_response = _require_admin()
    if error_response:
        return error_response

    ticket = db.session.get(SupportTicket, ticket_id)
    if not ticket:
        return api_error_from_key("support.ticketNotFound")

    data = request.get_json(silent=True) or {}
    try:
        msg = add_admin_ticket_reply(
            ticket,
            admin,
            data.get("body"),
            new_status=data.get("status"),
        )
        return api_ok(
            data={
                "message": msg.to_dict(),
                "ticket": ticket.to_dict(include_messages=True, include_admin_fields=True),
            },
            message="reply sent",
            http_status=201,
        )
    except SupportDomainError as err:
        return api_error_from_key(err.error_key, params=err.params)
    except Exception as e:
        db.session.rollback()
        current_app.logger.exception("Admin reply_admin_ticket error: %s", e)
        return api_error_from_key("support.replyFailed")


@admin_bp.route("/admin/tickets/<int:ticket_id>", methods=["PATCH"])
@swag_from(doc("admin", "update_ticket.yml"))
@jwt_required()
def update_admin_ticket(ticket_id: int):
    admin, error_response = _require_admin()
    if error_response:
        return error_response

    ticket = db.session.get(SupportTicket, ticket_id)
    if not ticket:
        return api_error_from_key("support.ticketNotFound")

    data = request.get_json(silent=True) or {}
    changes = {}

    if "status" in data:
        status = str(data.get("status") or "").strip().lower()
        if status not in TICKET_STATUSES:
            return api_error_from_key("support.invalidStatus")
        if ticket.status != status:
            changes["status"] = {"from": ticket.status, "to": status}
            ticket.status = status

    if "priority" in data:
        priority = str(data.get("priority") or "").strip().lower()
        if priority not in TICKET_PRIORITIES:
            return api_error_from_key("support.invalidPriority")
        if ticket.priority != priority:
            changes["priority"] = {"from": ticket.priority, "to": priority}
            ticket.priority = priority

    if "category" in data:
        category = str(data.get("category") or "").strip().lower()
        if category not in TICKET_CATEGORIES:
            return api_error_from_key("support.invalidCategory")
        if ticket.category != category:
            changes["category"] = {"from": ticket.category, "to": category}
            ticket.category = category

    if "admin_note" in data:
        note = str(data.get("admin_note") or "").strip() or None
        if ticket.admin_note != note:
            changes["admin_note"] = True
            ticket.admin_note = note

    if not changes:
        return api_error_from_key("validation.noValidFields")

    try:
        ticket.assigned_admin_id = admin.user_id
        db.session.commit()
        record_audit_log(
            action="admin.ticket.updated",
            category="admin",
            level="info",
            actor=admin,
            target_type="support_ticket",
            target_id=ticket.ticket_id,
            message=f"Updated ticket {ticket.ticket_code}",
            details={"changes": changes},
        )
        return api_ok(
            data={"ticket": ticket.to_dict(include_messages=True, include_admin_fields=True)},
            message="ticket updated",
            http_status=200,
        )
    except Exception as e:
        db.session.rollback()
        current_app.logger.exception("Admin update_admin_ticket error: %s", e)
        return api_error_from_key("support.updateFailed")


@admin_bp.route("/admin/tickets/<int:ticket_id>", methods=["DELETE"])
@swag_from(doc("admin", "delete_ticket.yml"))
@jwt_required()
def delete_admin_ticket(ticket_id: int):
    admin, error_response = _require_admin()
    if error_response:
        return error_response

    ticket = db.session.get(SupportTicket, ticket_id)
    if not ticket:
        return api_error_from_key("support.ticketNotFound")

    code = ticket.ticket_code
    subject = ticket.subject
    try:
        db.session.delete(ticket)
        db.session.commit()
        record_audit_log(
            action="admin.ticket.deleted",
            category="admin",
            level="warning",
            actor=admin,
            target_type="support_ticket",
            target_id=ticket_id,
            message=f"Deleted ticket {code} ({subject})",
        )
        return api_ok(data=None, message="ticket deleted", http_status=200)
    except Exception as e:
        db.session.rollback()
        current_app.logger.exception("Admin delete_admin_ticket error: %s", e)
        return api_error_from_key("support.deleteFailed")


# -------------------------
# System & Audit Logs
# -------------------------

@admin_bp.route("/admin/logs", methods=["GET"])
@swag_from(doc("admin", "get_logs.yml"))
@jwt_required()
def get_logs():
    _, error_response = _require_admin()
    if error_response:
        return error_response

    page, per_page, page_err = _parse_pagination(30)
    if page_err:
        return page_err

    try:
        query = build_logs_query(request.args)
        total = query.count()
        logs = (
            query.order_by(SystemLog.created_at.desc(), SystemLog.log_id.desc())
            .offset((page - 1) * per_page)
            .limit(per_page)
            .all()
        )

        errors_count = query.filter(SystemLog.level.in_(("error", "critical"))).count()
        warnings_count = query.filter(SystemLog.level == "warning").count()
        avg_dur = (
            query.filter(SystemLog.duration_ms.isnot(None))
            .with_entities(func.avg(SystemLog.duration_ms))
            .scalar()
        )

        return api_ok(
            data={
                "logs": [log.to_dict(include_details=False) for log in logs],
                "summary": {
                    "total": total,
                    "errors_count": int(errors_count),
                    "warnings_count": int(warnings_count),
                    "avg_duration_ms": round(float(avg_dur), 1) if avg_dur is not None else 0.0,
                },
                "total": total,
                "page": page,
                "pages": (total + per_page - 1) // per_page if total else 0,
            },
            message="ok",
            http_status=200,
        )
    except Exception as e:
        current_app.logger.exception("Admin get_logs error: %s", e)
        return api_error_from_key("admin.logsFetchFailed")


@admin_bp.route("/admin/logs/<int:log_id>", methods=["GET"])
@swag_from(doc("admin", "get_log_detail.yml"))
@jwt_required()
def get_log_detail(log_id: int):
    _, error_response = _require_admin()
    if error_response:
        return error_response

    log = db.session.get(SystemLog, log_id)
    if not log:
        return api_error_from_key("admin.logNotFound")

    return api_ok(
        data={"log": log.to_dict(include_details=True)},
        message="ok",
        http_status=200,
    )


@admin_bp.route("/admin/logs/export", methods=["GET"])
@swag_from(doc("admin", "export_logs.yml"))
@jwt_required()
def export_logs():
    _, error_response = _require_admin()
    if error_response:
        return error_response

    try:
        fmt = (request.args.get("format") or "csv").strip().lower()
        query = build_logs_query(request.args)
        logs = (
            query.order_by(SystemLog.created_at.desc(), SystemLog.log_id.desc())
            .limit(2000)
            .all()
        )

        if fmt == "json":
            import json

            payload = json.dumps(
                [l.to_dict(include_details=True) for l in logs],
                ensure_ascii=False,
                indent=2,
            )
            return Response(
                payload,
                mimetype="application/json; charset=utf-8",
                headers={
                    "Content-Disposition": "attachment; filename=system-logs.json",
                },
            )

        csv_body = export_logs_csv(logs)
        return Response(
            "\ufeff" + csv_body,
            mimetype="text/csv; charset=utf-8",
            headers={
                "Content-Disposition": "attachment; filename=system-logs.csv",
            },
        )
    except Exception as e:
        current_app.logger.exception("Admin export_logs error: %s", e)
        return api_error_from_key("admin.logsFetchFailed")

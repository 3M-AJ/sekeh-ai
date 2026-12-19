"""
Admin analytics, query, and export helpers.

Keeps SQL dialect-independent (works on both PostgreSQL and SQLite).
"""
from __future__ import annotations

import csv
import io
from datetime import datetime, timedelta, timezone

from flask import current_app
from sqlalchemy import func, or_

from ..extensions import db
from ..models import (
    Bookmark,
    Chat,
    Job,
    Message,
    Resume,
    ResumeBuilderSession,
    SupportTicket,
    SystemLog,
    User,
    UserWallet,
    WalletLedger,
    WalletReservation,
    WorkflowOperation,
)
from .billing import BillingConfigError, get_job_search_billing_info


def _utc_date_key(dt: datetime | None) -> str | None:
    if dt is None:
        return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    else:
        dt = dt.astimezone(timezone.utc)
    return dt.date().isoformat()


def build_dashboard_stats() -> dict:
    now = datetime.now(timezone.utc)
    since_24h = now - timedelta(hours=24)
    since_7d = now - timedelta(days=6)
    since_7d_start = datetime(
        since_7d.year, since_7d.month, since_7d.day, tzinfo=timezone.utc
    )

    total_users = db.session.query(func.count(User.user_id)).scalar() or 0
    total_admins = (
        db.session.query(func.count(User.user_id))
        .filter(func.lower(User.role) == "admin")
        .scalar()
        or 0
    )
    users_24h = (
        db.session.query(func.count(User.user_id))
        .filter(User.created_at >= since_24h)
        .scalar()
        or 0
    )
    users_7d_rows = (
        db.session.query(User.created_at)
        .filter(User.created_at >= since_7d_start)
        .all()
    )
    provider_rows = (
        db.session.query(User.auth_provider, func.count(User.user_id))
        .group_by(User.auth_provider)
        .all()
    )
    by_provider = {"phone_otp": 0, "google": 0}
    for prov, cnt in provider_rows:
        key = (prov or "google").lower()
        by_provider[key] = by_provider.get(key, 0) + int(cnt or 0)

    total_jobs = db.session.query(func.count(Job.job_id)).scalar() or 0
    jobs_with_embedding = (
        db.session.query(func.count(Job.job_id))
        .filter(Job.embedding.isnot(None))
        .scalar()
        or 0
    )
    source_rows = (
        db.session.query(Job.source_site, func.count(Job.job_id))
        .group_by(Job.source_site)
        .all()
    )
    by_source = [
        {"source_site": src or "unknown", "count": int(cnt or 0)}
        for src, cnt in source_rows
    ]

    total_chats = db.session.query(func.count(Chat.chat_id)).scalar() or 0
    total_messages = db.session.query(func.count(Message.message_id)).scalar() or 0
    chat_mode_rows = (
        db.session.query(Chat.mode, func.count(Chat.chat_id))
        .group_by(Chat.mode)
        .all()
    )
    by_mode = {"general": 0, "resume_builder": 0, "job_search": 0, "interview": 0}
    for m, cnt in chat_mode_rows:
        key = m or "general"
        by_mode[key] = by_mode.get(key, 0) + int(cnt or 0)

    chats_7d_rows = (
        db.session.query(Chat.created_at)
        .filter(Chat.created_at >= since_7d_start)
        .all()
    )
    messages_7d_rows = (
        db.session.query(Message.created_at)
        .filter(Message.created_at >= since_7d_start)
        .all()
    )

    total_resumes = db.session.query(func.count(Resume.id)).scalar() or 0
    total_builder_sessions = (
        db.session.query(func.count(ResumeBuilderSession.session_id)).scalar() or 0
    )
    total_bookmarks = db.session.query(func.count(Bookmark.id)).scalar() or 0

    ticket_rows = (
        db.session.query(SupportTicket.status, func.count(SupportTicket.ticket_id))
        .group_by(SupportTicket.status)
        .all()
    )
    ticket_counts = {"open": 0, "in_progress": 0, "answered": 0, "closed": 0}
    for st, cnt in ticket_rows:
        if st:
            ticket_counts[st] = int(cnt or 0)
    total_tickets = sum(ticket_counts.values())
    tickets_7d_rows = (
        db.session.query(SupportTicket.created_at)
        .filter(SupportTicket.created_at >= since_7d_start)
        .all()
    )

    # Billing summary
    try:
        billing_info = get_job_search_billing_info()
    except BillingConfigError:
        billing_info = {
            "enabled": False,
            "cost_coins": 0,
            "mode": str(current_app.config.get("BILLING_MODE") or "unconfigured"),
        }

    total_wallet_balance = (
        db.session.query(func.coalesce(func.sum(UserWallet.balance), 0)).scalar() or 0
    )
    active_reservations = (
        db.session.query(func.count(WalletReservation.reservation_id))
        .filter(WalletReservation.status == "reserved")
        .scalar()
        or 0
    )
    total_captured_coins = (
        db.session.query(func.coalesce(func.sum(WalletReservation.amount), 0))
        .filter(WalletReservation.status == "captured")
        .scalar()
        or 0
    )

    # Workflow operations
    op_rows = (
        db.session.query(WorkflowOperation.status, func.count(WorkflowOperation.operation_id))
        .group_by(WorkflowOperation.status)
        .all()
    )
    op_counts = {"succeeded": 0, "processing": 0, "failed": 0}
    for st, cnt in op_rows:
        if st:
            op_counts[st] = int(cnt or 0)
    total_ops = sum(op_counts.values())

    # 24h logs
    logs_total_24h = (
        db.session.query(func.count(SystemLog.log_id))
        .filter(SystemLog.created_at >= since_24h)
        .scalar()
        or 0
    )
    logs_errors_24h = (
        db.session.query(func.count(SystemLog.log_id))
        .filter(
            SystemLog.created_at >= since_24h,
            SystemLog.level.in_(("error", "critical")),
        )
        .scalar()
        or 0
    )
    logs_warnings_24h = (
        db.session.query(func.count(SystemLog.log_id))
        .filter(SystemLog.created_at >= since_24h, SystemLog.level == "warning")
        .scalar()
        or 0
    )
    avg_duration_raw = (
        db.session.query(func.avg(SystemLog.duration_ms))
        .filter(SystemLog.created_at >= since_24h, SystemLog.duration_ms.isnot(None))
        .scalar()
    )
    avg_duration_ms_24h = round(float(avg_duration_raw), 1) if avg_duration_raw is not None else 0.0

    errors_7d_rows = (
        db.session.query(SystemLog.created_at)
        .filter(
            SystemLog.created_at >= since_7d_start,
            SystemLog.level.in_(("error", "critical")),
        )
        .all()
    )

    # 7-day trend buckets
    buckets: dict[str, dict] = {}
    for offset in range(7):
        day = (since_7d_start + timedelta(days=offset)).date().isoformat()
        buckets[day] = {
            "date": day,
            "users": 0,
            "chats": 0,
            "messages": 0,
            "errors": 0,
            "tickets": 0,
        }

    for (ts,) in users_7d_rows:
        k = _utc_date_key(ts)
        if k in buckets:
            buckets[k]["users"] += 1
    for (ts,) in chats_7d_rows:
        k = _utc_date_key(ts)
        if k in buckets:
            buckets[k]["chats"] += 1
    for (ts,) in messages_7d_rows:
        k = _utc_date_key(ts)
        if k in buckets:
            buckets[k]["messages"] += 1
    for (ts,) in errors_7d_rows:
        k = _utc_date_key(ts)
        if k in buckets:
            buckets[k]["errors"] += 1
    for (ts,) in tickets_7d_rows:
        k = _utc_date_key(ts)
        if k in buckets:
            buckets[k]["tickets"] += 1

    recent_tickets = (
        SupportTicket.query.filter(SupportTicket.status.in_(("open", "in_progress")))
        .order_by(SupportTicket.updated_at.desc())
        .limit(5)
        .all()
    )
    recent_logs = (
        SystemLog.query.filter(
            or_(
                SystemLog.level.in_(("warning", "error", "critical")),
                SystemLog.category.in_(("admin", "auth", "support")),
            )
        )
        .order_by(SystemLog.created_at.desc(), SystemLog.log_id.desc())
        .limit(8)
        .all()
    )

    return {
        # Backwards-compatible top-level keys
        "total_users": int(total_users),
        "total_jobs": int(total_jobs),
        "total_chats": int(total_chats),
        "total_messages": int(total_messages),
        # Rich structured breakdowns
        "users": {
            "total": int(total_users),
            "admins": int(total_admins),
            "new_24h": int(users_24h),
            "new_7d": len(users_7d_rows),
            "by_provider": by_provider,
        },
        "jobs": {
            "total": int(total_jobs),
            "with_embedding": int(jobs_with_embedding),
            "without_embedding": int(total_jobs - jobs_with_embedding),
            "by_source": by_source,
        },
        "chats": {
            "total": int(total_chats),
            "messages_total": int(total_messages),
            "by_mode": by_mode,
            "new_7d": len(chats_7d_rows),
        },
        "resumes": {
            "total": int(total_resumes),
            "builder_sessions_total": int(total_builder_sessions),
        },
        "bookmarks": {
            "total": int(total_bookmarks),
        },
        "tickets": {
            "total": int(total_tickets),
            **ticket_counts,
        },
        "billing": {
            "mode": billing_info.get("mode", "disabled"),
            "enabled": bool(billing_info.get("enabled")),
            "job_search_cost_coins": int(billing_info.get("cost_coins") or 0),
            "total_wallet_balance": int(total_wallet_balance),
            "active_reservations": int(active_reservations),
            "total_captured_coins": int(total_captured_coins),
        },
        "operations": {
            "total": int(total_ops),
            **op_counts,
        },
        "logs": {
            "total_24h": int(logs_total_24h),
            "errors_24h": int(logs_errors_24h),
            "warnings_24h": int(logs_warnings_24h),
            "avg_duration_ms_24h": avg_duration_ms_24h,
        },
        "daily_trend": list(buckets.values()),
        "recent_tickets": [t.to_dict(include_messages=False) for t in recent_tickets],
        "recent_logs": [log.to_dict(include_details=False) for log in recent_logs],
    }


def parse_iso_datetime(raw: str | None, *, end_of_day: bool = False) -> datetime | None:
    if not raw:
        return None
    val = str(raw).strip()
    if not val:
        return None
    try:
        if len(val) == 10 and val[4] == "-" and val[7] == "-":
            dt = datetime.fromisoformat(val)
            if end_of_day:
                dt = dt.replace(hour=23, minute=59, second=59, microsecond=999999)
            return dt.replace(tzinfo=timezone.utc)
        dt = datetime.fromisoformat(val.replace("Z", "+00:00"))
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt.astimezone(timezone.utc)
    except ValueError:
        return None


def build_logs_query(args):
    q = (args.get("q") or "").strip()
    level = (args.get("level") or "").strip().lower()
    category = (args.get("category") or "").strip().lower()
    action = (args.get("action") or "").strip()
    http_method = (args.get("http_method") or "").strip().upper()
    status_group = (args.get("status_group") or "").strip().lower()
    request_id = (args.get("request_id") or "").strip()
    actor_user_id = (args.get("actor_user_id") or "").strip()
    date_from = parse_iso_datetime(args.get("date_from"), end_of_day=False)
    date_to = parse_iso_datetime(args.get("date_to"), end_of_day=True)

    query = db.session.query(SystemLog)

    if q:
        like = f"%{q}%"
        query = query.filter(
            or_(
                SystemLog.action.ilike(like),
                SystemLog.message.ilike(like),
                SystemLog.path.ilike(like),
                SystemLog.actor_username.ilike(like),
                SystemLog.error_key.ilike(like),
                SystemLog.ip_address.ilike(like),
                SystemLog.request_id.ilike(like),
            )
        )

    if level:
        query = query.filter(SystemLog.level == level)
    if category:
        query = query.filter(SystemLog.category == category)
    if action:
        query = query.filter(SystemLog.action.ilike(f"%{action}%"))
    if http_method:
        query = query.filter(SystemLog.http_method == http_method)
    if request_id:
        query = query.filter(SystemLog.request_id == request_id)
    if actor_user_id and actor_user_id.isdigit():
        query = query.filter(SystemLog.actor_user_id == int(actor_user_id))

    if status_group == "2xx":
        query = query.filter(SystemLog.status_code >= 200, SystemLog.status_code < 300)
    elif status_group == "3xx":
        query = query.filter(SystemLog.status_code >= 300, SystemLog.status_code < 400)
    elif status_group == "4xx":
        query = query.filter(SystemLog.status_code >= 400, SystemLog.status_code < 500)
    elif status_group == "5xx":
        query = query.filter(SystemLog.status_code >= 500)

    if date_from:
        query = query.filter(SystemLog.created_at >= date_from)
    if date_to:
        query = query.filter(SystemLog.created_at <= date_to)

    return query


def export_logs_csv(logs: list[SystemLog]) -> str:
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(
        [
            "log_id",
            "created_at",
            "level",
            "category",
            "action",
            "actor_user_id",
            "actor_username",
            "actor_role",
            "http_method",
            "path",
            "status_code",
            "duration_ms",
            "ip_address",
            "request_id",
            "error_key",
            "target_type",
            "target_id",
            "message",
        ]
    )
    for row in logs:
        writer.writerow(
            [
                row.log_id,
                row.created_at.isoformat() if row.created_at else "",
                row.level or "",
                row.category or "",
                row.action or "",
                row.actor_user_id or "",
                row.actor_username or "",
                row.actor_role or "",
                row.http_method or "",
                row.path or "",
                row.status_code or "",
                row.duration_ms if row.duration_ms is not None else "",
                row.ip_address or "",
                row.request_id or "",
                row.error_key or "",
                row.target_type or "",
                row.target_id or "",
                row.message or "",
            ]
        )
    return output.getvalue()

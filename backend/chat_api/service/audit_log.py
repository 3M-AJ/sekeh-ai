"""
Structured audit and HTTP request/error logging service.

Records detailed, PII/secret-safe logs in `system_logs` for every API request,
unhandled exception, authentication event, support action, and admin mutation.
"""
from __future__ import annotations

import time
import traceback
from datetime import datetime, timezone
from uuid import uuid4

from flask import current_app, g, has_request_context, request
from flask_jwt_extended import get_jwt_identity, verify_jwt_in_request

from ..extensions import db
from ..models import SystemLog, User

_SENSITIVE_KEY_TOKENS = (
    "password",
    "passwd",
    "secret",
    "token",
    "credential",
    "authorization",
    "api_key",
    "apikey",
    "password_hash",
    "code_hash",
)

_MAX_STR_LEN = 500
_MAX_LIST_LEN = 25
_MAX_DEPTH = 4


def _is_sensitive_key(key: str, *, path: str = "") -> bool:
    lower = (key or "").lower()
    if any(tok in lower for tok in _SENSITIVE_KEY_TOKENS):
        return True
    if lower in ("code", "otp", "otp_code") and "/auth/" in (path or ""):
        return True
    return False


def sanitize_payload(obj, *, depth: int = 0, path: str = ""):
    """Recursively redact sensitive keys and truncate large strings/collections."""
    if depth >= _MAX_DEPTH:
        return "[TRUNCATED]"

    if obj is None or isinstance(obj, (bool, int, float)):
        return obj

    if isinstance(obj, str):
        if len(obj) > _MAX_STR_LEN:
            return obj[:_MAX_STR_LEN] + f"... ({len(obj)} chars)"
        return obj

    if isinstance(obj, dict):
        cleaned = {}
        for idx, (k, v) in enumerate(obj.items()):
            if idx >= 40:
                cleaned["__truncated_keys__"] = len(obj) - 40
                break
            key_str = str(k)
            if _is_sensitive_key(key_str, path=path):
                cleaned[key_str] = "[REDACTED]"
            else:
                cleaned[key_str] = sanitize_payload(v, depth=depth + 1, path=path)
        return cleaned

    if isinstance(obj, (list, tuple)):
        items = [
            sanitize_payload(item, depth=depth + 1, path=path)
            for item in obj[:_MAX_LIST_LEN]
        ]
        if len(obj) > _MAX_LIST_LEN:
            items.append(f"... ({len(obj) - _MAX_LIST_LEN} more items)")
        return items

    return str(obj)[:_MAX_STR_LEN]


def get_client_ip() -> str | None:
    if not has_request_context():
        return None
    forwarded = request.headers.get("X-Forwarded-For", "").strip()
    if forwarded:
        return forwarded.split(",")[0].strip()[:64]
    return (request.remote_addr or "")[:64] or None


def infer_category_from_path(path: str) -> str:
    p = (path or "").lower()
    if p.startswith("/api/auth") or p.startswith("/api/user"):
        return "auth"
    if p.startswith("/api/admin"):
        return "admin"
    if p.startswith("/api/support"):
        return "support"
    if p.startswith("/api/chats") or p.startswith("/api/messages"):
        return "chat"
    if p.startswith("/api/resumes") or p.startswith("/api/resume-builder"):
        return "resume"
    if p.startswith("/api/jobs") or p.startswith("/api/bookmarks"):
        return "job"
    return "http"


def _resolve_actor(actor: User | None = None) -> tuple[int | None, str | None, str | None]:
    if actor is not None:
        return actor.user_id, actor.username, actor.role

    if not has_request_context():
        return None, None, None

    cached = getattr(g, "_audit_actor", None)
    if cached is not None:
        return cached

    try:
        verify_jwt_in_request(optional=True)
        identity = get_jwt_identity()
        if identity:
            user = db.session.get(User, int(identity))
            if user:
                res = (user.user_id, user.username, user.role)
                g._audit_actor = res
                return res
    except Exception:
        pass

    return None, None, None


def record_audit_log(
    *,
    action: str,
    category: str = "system",
    level: str = "info",
    message: str | None = None,
    actor: User | None = None,
    target_type: str | None = None,
    target_id: str | int | None = None,
    error_key: str | None = None,
    details: dict | None = None,
    status_code: int | None = None,
    duration_ms: int | None = None,
    commit: bool = True,
) -> SystemLog | None:
    """Persist a structured SystemLog row defensively without breaking callers."""
    try:
        actor_id, actor_username, actor_role = _resolve_actor(actor)
        req_path = request.path[:512] if has_request_context() and request.path else None
        req_method = request.method[:10] if has_request_context() and request.method else None
        req_qs = (
            request.query_string.decode("utf-8", errors="replace")[:512]
            if has_request_context() and request.query_string
            else None
        )
        req_id = getattr(g, "request_id", None) if has_request_context() else None
        ip_addr = get_client_ip()
        ua = (
            (request.headers.get("User-Agent") or "")[:512] or None
            if has_request_context()
            else None
        )

        sanitized_details = (
            sanitize_payload(details, path=req_path or "")
            if details is not None
            else None
        )

        entry = SystemLog(
            created_at=datetime.now(timezone.utc),
            level=(level or "info")[:16],
            category=(category or "system")[:32],
            action=(action or "unknown")[:128],
            actor_user_id=actor_id,
            actor_username=actor_username,
            actor_role=actor_role,
            target_type=str(target_type)[:64] if target_type is not None else None,
            target_id=str(target_id)[:64] if target_id is not None else None,
            http_method=req_method,
            path=req_path,
            query_string=req_qs,
            status_code=status_code,
            duration_ms=duration_ms,
            ip_address=ip_addr,
            user_agent=ua,
            request_id=req_id,
            error_key=error_key[:128] if error_key else None,
            message=str(message)[:2000] if message is not None else None,
            details_json=sanitized_details,
        )
        db.session.add(entry)
        if commit:
            db.session.commit()
        return entry
    except Exception as exc:
        try:
            db.session.rollback()
        except Exception:
            pass
        try:
            current_app.logger.warning("Audit log write skipped (%s): %s", action, exc)
        except Exception:
            pass
        return None


def _should_skip_http_log(path: str, method: str) -> bool:
    if not path.startswith("/api/"):
        return True
    if method == "OPTIONS":
        return True
    if path == "/api/_debug/cors":
        return True
    # Avoid recursive log flood when admin browses or exports logs
    if method == "GET" and (path == "/api/admin/logs" or path.startswith("/api/admin/logs/")):
        return True
    return False


def init_request_logging(app) -> None:
    """Attach request-ID, HTTP audit logging, and exception logging hooks to Flask."""

    @app.before_request
    def _audit_before_request():
        g.request_id = uuid4().hex[:16]
        g.request_start = time.perf_counter()

    @app.after_request
    def _audit_after_request(response):
        req_id = getattr(g, "request_id", None)
        if req_id:
            response.headers["X-Request-Id"] = req_id

        path = request.path or ""
        method = (request.method or "GET").upper()
        if _should_skip_http_log(path, method):
            return response

        start = getattr(g, "request_start", None)
        duration_ms = int((time.perf_counter() - start) * 1000) if start is not None else None
        status_code = int(response.status_code or 200)

        if status_code >= 500:
            level = "error"
        elif status_code >= 400:
            level = "warning"
        else:
            level = "info"

        error_key = None
        response_message = None
        if status_code >= 400 and not response.is_streamed and (response.mimetype or "") == "application/json":
            payload = response.get_json(silent=True)
            if isinstance(payload, dict):
                error_key = payload.get("errorKey")
                response_message = payload.get("error") or payload.get("message")

        details = {}
        if method in ("POST", "PUT", "PATCH", "DELETE"):
            req_json = request.get_json(silent=True)
            if req_json is not None:
                details["request_body"] = sanitize_payload(req_json, path=path)

        if response_message:
            details["response_error"] = str(response_message)[:400]

        if not details:
            details = None

        category = infer_category_from_path(path)
        action = f"http.{method.lower()}"
        msg = f"{method} {path} -> {status_code}"
        if error_key:
            msg = f"{msg} ({error_key})"

        record_audit_log(
            action=action,
            category=category,
            level=level,
            message=msg,
            error_key=error_key,
            details=details,
            status_code=status_code,
            duration_ms=duration_ms,
            commit=True,
        )
        return response

    @app.teardown_request
    def _audit_teardown_request(exc):
        if exc is None:
            return
        path = request.path or ""
        if not path.startswith("/api/"):
            return
        record_audit_log(
            action="system.unhandled_exception",
            category="system",
            level="error",
            message=f"{type(exc).__name__}: {str(exc)[:300]}",
            status_code=500,
            details={
                "exception_type": type(exc).__name__,
                "exception": str(exc)[:500],
                "traceback": traceback.format_exc(limit=8)[-2000:],
            },
            commit=True,
        )

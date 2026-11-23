import hashlib
import json
from datetime import datetime, timezone
from sqlalchemy.exc import IntegrityError

from ..extensions import db
from ..models.workflow import IdempotencyRecord


def compute_request_hash(payload) -> str:
    canonical = json.dumps(payload, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def begin_idempotency(
    *,
    user_id: int,
    scope: str,
    scope_target: str,
    idempotency_key: str,
    payload,
):
    """
    Begin or look up an idempotency record.
    Returns tuple: (state, record)
      - ("new", record)           -> caller owns execution
      - ("replay", record)        -> already succeeded with same payload
      - ("in_progress", record)   -> same key currently running
      - ("conflict", record)      -> same key used with different payload
      - ("failed_retryable", rec) -> previous run with same key failed
    """
    req_hash = compute_request_hash(payload)

    existing = IdempotencyRecord.query.filter_by(
        user_id=user_id,
        scope=scope,
        scope_target=str(scope_target),
        idempotency_key=idempotency_key,
    ).first()

    if existing:
        if existing.request_hash != req_hash:
            return "conflict", existing
        if existing.status == "succeeded":
            return "replay", existing
        if existing.status == "in_progress":
            return "in_progress", existing
        return "failed_retryable", existing

    record = IdempotencyRecord(
        user_id=user_id,
        scope=scope,
        scope_target=str(scope_target),
        idempotency_key=idempotency_key,
        request_hash=req_hash,
        status="in_progress",
    )
    db.session.add(record)
    try:
        db.session.commit()
        return "new", record
    except IntegrityError:
        db.session.rollback()
        existing = IdempotencyRecord.query.filter_by(
            user_id=user_id,
            scope=scope,
            scope_target=str(scope_target),
            idempotency_key=idempotency_key,
        ).first()
        if not existing:
            raise
        if existing.request_hash != req_hash:
            return "conflict", existing
        if existing.status == "succeeded":
            return "replay", existing
        if existing.status == "in_progress":
            return "in_progress", existing
        return "failed_retryable", existing


def complete_idempotency(
    record: IdempotencyRecord,
    *,
    http_status: int,
    response_json: dict,
    operation_id: int | None = None,
    commit: bool = True,
):
    record.status = "succeeded"
    record.http_status = http_status
    record.response_json = response_json
    if operation_id is not None:
        record.operation_id = operation_id
    record.updated_at = datetime.now(timezone.utc)
    if commit:
        db.session.commit()


def fail_idempotency(
    record: IdempotencyRecord,
    *,
    http_status: int | None = None,
    response_json: dict | None = None,
    operation_id: int | None = None,
    commit: bool = True,
):
    record.status = "failed"
    if http_status is not None:
        record.http_status = http_status
    if response_json is not None:
        record.response_json = response_json
    if operation_id is not None:
        record.operation_id = operation_id
    record.updated_at = datetime.now(timezone.utc)
    if commit:
        db.session.commit()

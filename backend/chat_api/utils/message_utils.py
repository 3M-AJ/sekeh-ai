import json
from chat_api.models import Message


def message_dto(m: Message) -> dict:
    meta = getattr(m, "meta_json", None) or {}
    dto = {
        "message_id": m.message_id,
        "content": m.content,
        "created_at": m.created_at.isoformat() if m.created_at else None,
        "role": m.role,
        "job_cards": None,  # populated by message_dto_list
        "is_marked": None,  # populated by message_dto_list (for assistant messages)
    }
    if meta:
        dto["meta"] = meta
        if "resume_card" in meta:
            dto["resume_card"] = meta["resume_card"]
        if "resume_preview" in meta:
            dto["resume_preview"] = meta["resume_preview"]
        if "interview_state" in meta:
            dto["interview_state"] = meta["interview_state"]
        if "rank_basis" in meta:
            dto["rank_basis"] = meta["rank_basis"]
    return dto


def sse(event: str, payload: dict):
    return f"event: {event}\ndata: {json.dumps(payload, ensure_ascii=False)}\n\n"


def sse_error_from_key(
    error_key: str,
    *,
    message=None,
    retryable=None,
    data=None,
    params=None,
):
    """Emit an SSE error event using the central error catalog."""
    from chat_api.utils.response_utils import error_dict_from_key

    payload, _ = error_dict_from_key(
        error_key,
        data=data,
        error=message,
        retryable=retryable,
        params=params,
    )
    # SSE consumers historically read `message`; keep both for clarity.
    payload["message"] = payload.get("error")
    return sse("error", payload)

from flask import jsonify

from chat_api.errors import build_error_payload


def api_ok(data=None, message="ok", http_status=200):
    payload = {
        "status": http_status,
        "message": message,
        "data": data,
    }
    return jsonify(payload), http_status


def api_error_from_key(error_key, *, http_status=None, data=None, error=None):
    """Return a standardized error response from a catalog errorKey."""
    payload, status = build_error_payload(
        error_key,
        http_status=http_status,
        data=data,
        error=error,
    )
    return jsonify(payload), status


def api_error(message="error", http_status=400, data=None, code=None, error_key=None):
    """
    Backward-compatible wrapper.

    Prefer api_error_from_key(error_key, ...) for new call sites.
    If error_key is provided, catalog fields are used.
    If only a legacy string `code` is passed, it is ignored in favor of
    error_key when both are present; without error_key, falls back to
    generic.unknown while preserving the human message.
    """
    if error_key:
        return api_error_from_key(
            error_key,
            http_status=http_status,
            data=data,
            error=message if message and message != "error" else None,
        )

    payload, status = build_error_payload(
        "generic.unknown",
        http_status=http_status,
        data=data,
        error=message,
    )
    return jsonify(payload), status


def error_dict_from_key(error_key, *, http_status=None, data=None, error=None, retryable=None):
    """Build an error dict (for JWT loaders / SSE) without jsonify."""
    payload, status = build_error_payload(
        error_key,
        http_status=http_status,
        data=data,
        error=error,
    )
    if retryable is not None:
        payload["retryable"] = retryable
    return payload, status


def normalize_username(u: str) -> str:
    return (u or "").strip().lower()

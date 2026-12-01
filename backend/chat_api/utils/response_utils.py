from flask import jsonify

from chat_api.errors import build_error_payload


def api_ok(data=None, message="ok", http_status=200):
    payload = {
        "status": http_status,
        "message": message,
        "data": data,
    }
    return jsonify(payload), http_status


def api_error_from_key(
    error_key,
    *,
    http_status=None,
    data=None,
    error=None,
    params=None,
):
    """Return a standardized error response from a catalog errorKey."""
    # Allow validators to return (error_key, params)
    if isinstance(error_key, tuple):
        key, maybe_params = error_key[0], error_key[1] if len(error_key) > 1 else None
        if params is None:
            params = maybe_params
        error_key = key

    payload, status = build_error_payload(
        error_key,
        http_status=http_status,
        data=data,
        error=error,
        params=params,
    )
    return jsonify(payload), status


def error_dict_from_key(
    error_key,
    *,
    http_status=None,
    data=None,
    error=None,
    retryable=None,
    params=None,
):
    """Build an error dict (for JWT loaders / SSE) without jsonify."""
    payload, status = build_error_payload(
        error_key,
        http_status=http_status,
        data=data,
        error=error,
        params=params,
    )
    if retryable is not None:
        payload["retryable"] = retryable
    return payload, status


def normalize_username(u: str) -> str:
    return (u or "").strip().lower()

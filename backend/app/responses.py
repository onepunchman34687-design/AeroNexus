"""Shared JSON error envelope, so every route reports failures identically."""

from flask import jsonify, request

DEFAULT_LIMIT = 50
MAX_LIMIT = 200


def error_response(message, code, status):
    return jsonify({"success": False, "error": message, "code": code}), status


def pagination(default_limit=DEFAULT_LIMIT, max_limit=MAX_LIMIT):
    """Clamped `limit`/`offset` query parameters for list endpoints.

    Invalid values fall back to the defaults, so a hostile query string cannot
    ask for the whole table or a negative slice.
    """
    try:
        limit = int(request.args.get("limit", default_limit))
    except (TypeError, ValueError):
        limit = default_limit
    try:
        offset = int(request.args.get("offset", 0))
    except (TypeError, ValueError):
        offset = 0
    return max(1, min(limit, max_limit)), max(0, offset)

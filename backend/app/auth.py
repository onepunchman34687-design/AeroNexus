"""Shared access controls for operational write endpoints.

AeroNexus is a local demo by default. In production, every endpoint that
changes operational data requires an ``X-Admin-Token`` header matching the
configured ``ADMIN_TOKEN``. In development (or when no token is configured)
the guard is permissive so local runs and tests keep working.
"""

from hmac import compare_digest

from flask import current_app, request

from app.responses import error_response


def require_write_access():
    """Return None when the request may proceed, or an error response otherwise."""
    admin_token = (current_app.config.get("ADMIN_TOKEN") or "").strip()
    if admin_token:
        supplied = request.headers.get("X-Admin-Token", "")
        if not compare_digest(supplied, admin_token):
            return error_response(
                "A valid X-Admin-Token header is required for this operation.",
                "WRITE_UNAUTHORIZED",
                403,
            )
        return None

    if current_app.config.get("ENVIRONMENT") == "production":
        return error_response(
            "Write access is disabled: ADMIN_TOKEN is not configured.",
            "WRITE_NOT_CONFIGURED",
            403,
        )
    return None

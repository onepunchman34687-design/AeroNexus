"""Operations log endpoints: activity timeline, simulated notifications, reset."""

from flask import Blueprint, current_app, jsonify, request

from app.models import (
    ActivityLog,
    Airport,
    Flight,
    NotificationLog,
    RecoveryPlan,
    db,
)
from app.responses import error_response

ops_bp = Blueprint("ops", __name__)

DEFAULT_LIMIT = 50
MAX_LIMIT = 200


def _limit():
    """Bounded `limit` query parameter; invalid values fall back to the default."""
    try:
        value = int(request.args.get("limit", DEFAULT_LIMIT))
    except (TypeError, ValueError):
        return DEFAULT_LIMIT
    return max(1, min(value, MAX_LIMIT))


@ops_bp.get("/api/activity")
def list_activity():
    """Newest-first activity log - the operations timeline."""
    limit = _limit()
    entries = (
        ActivityLog.query.order_by(ActivityLog.id.desc()).limit(limit).all()
    )
    return jsonify(
        {
            "success": True,
            "data": [entry.to_dict() for entry in entries],
            "total": ActivityLog.query.count(),
        }
    )


@ops_bp.get("/api/notifications")
def list_notifications():
    """Every recorded notification. All of them are simulated."""
    limit = _limit()
    query = NotificationLog.query
    if request.args.get("disruption_id"):
        try:
            disruption_id = int(request.args["disruption_id"])
        except (TypeError, ValueError):
            return error_response(
                "disruption_id must be a number.", "VALIDATION_ERROR", 400
            )
        query = query.filter(NotificationLog.disruption_id == disruption_id)

    notifications = query.order_by(NotificationLog.id.desc()).limit(limit).all()
    return jsonify(
        {
            "success": True,
            "data": [notification.to_dict() for notification in notifications],
            "total": query.count(),
            "message": "[SIMULATED] No real notification was sent.",
        }
    )


@ops_bp.post("/api/admin/reset-seed")
def reset_seed():
    """Drop the database and restore the exact 2025-08-15 demo baseline."""
    if not current_app.config.get("RESET_ALLOWED"):
        return error_response(
            "Resetting demo data is disabled (RESET_ALLOWED=false).",
            "RESET_DISABLED",
            403,
        )

    # Release this request's connection before the tables are dropped.
    db.session.remove()

    from seed import seed  # imported lazily: seed.py imports the app factory

    seed(current_app._get_current_object())

    return jsonify(
        {
            "success": True,
            "data": {
                "airports": Airport.query.count(),
                "flights": Flight.query.count(),
                "disruptions": 0,
                "recovery_plans": RecoveryPlan.query.count(),
                "is_simulated": True,
            },
            "message": (
                "Demo data reset to the baseline: 12 flights, 0 disruptions. "
                "All records are simulated."
            ),
        }
    )

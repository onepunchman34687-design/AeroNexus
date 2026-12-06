"""Dashboard statistics - every number is a live database query."""

from flask import Blueprint, current_app, jsonify
from sqlalchemy import func

from app.models import (
    ActivityLog,
    Airport,
    BaggageTransfer,
    Booking,
    Crew,
    Disruption,
    Flight,
    Gate,
    Passenger,
    RecoveryPlan,
    db,
)
from app.services.clock import now_ist

dashboard_bp = Blueprint("dashboard", __name__)


def dashboard_stats():
    """Build the dashboard payload from real database counts."""
    flights_by_status = dict(
        db.session.query(Flight.status, func.count(Flight.id))
        .group_by(Flight.status)
        .all()
    )

    airports = [
        airport.to_summary()
        for airport in Airport.query.order_by(Airport.airport_code).all()
    ]

    connecting_bookings = Booking.query.filter(
        Booking.connecting_booking_id.isnot(None)
    ).count()

    recent_activity = [
        entry.to_dict()
        for entry in ActivityLog.query.order_by(ActivityLog.id.desc()).limit(8).all()
    ]

    data = {
        "airports": Airport.query.count(),
        "gates": Gate.query.count(),
        "flights": Flight.query.count(),
        "passengers": Passenger.query.count(),
        "bookings": Booking.query.count(),
        "connecting_bookings": connecting_bookings,
        "crew": Crew.query.count(),
        "baggage_transfers": BaggageTransfer.query.count(),
        "disruptions_total": Disruption.query.count(),
        "disruptions_active": Disruption.query.filter(
            Disruption.status == "active"
        ).count(),
        "recovery_plans": RecoveryPlan.query.count(),
        "flights_by_status": flights_by_status,
        "airports_summary": airports,
        "recent_activity": recent_activity,
        "is_simulated": True,
        "generated_at": now_ist().isoformat(timespec="seconds"),
    }

    return data


@dashboard_bp.get("/api/dashboard/stats")
def get_dashboard_stats():
    try:
        data = dashboard_stats()
    except Exception:
        current_app.logger.exception("Failed to build dashboard statistics")
        return (
            jsonify(
                {
                    "success": False,
                    "error": "Could not load dashboard statistics. Please retry.",
                    "code": "DASHBOARD_STATS_FAILED",
                }
            ),
            500,
        )

    return jsonify({"success": True, "data": data})

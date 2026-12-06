"""Delay and cancellation simulation.

Updates the flight, records a disruption row and logs the event. The agents are
not run here: analysis and recovery planning are separate, explicit calls.
"""

from datetime import timedelta

from flask import Blueprint, jsonify, request

from app.models import ActivityLog, Disruption, Flight, db
from app.responses import error_response
from app.services.cascade_service import latest_run, serialize_run
from app.services.recovery_service import latest_plan

disruptions_bp = Blueprint("disruptions", __name__)

MAX_DELAY_MINUTES = 720

def severity_for_delay(minutes):
    """Section 8 Agent 1 thresholds, reused so the record matches the agent."""
    if minutes <= 30:
        return "low"
    if minutes <= 60:
        return "medium"
    if minutes <= 120:
        return "high"
    return "critical"


def current_delay_minutes(flight):
    """Minutes the flight is already pushed back from its schedule."""
    delta = flight.estimated_departure - flight.scheduled_departure
    return max(0, int(delta.total_seconds() // 60))


def _load_flight(payload):
    """Validate flight_id and return (flight, error_response)."""
    flight_id = payload.get("flight_id")
    if flight_id is None:
        return None, error_response(
            "flight_id is required.", "VALIDATION_ERROR", 400
        )
    try:
        flight_id = int(flight_id)
    except (TypeError, ValueError):
        return None, error_response(
            "flight_id must be a number.", "VALIDATION_ERROR", 400
        )

    flight = db.session.get(Flight, flight_id)
    if flight is None:
        return None, error_response("Flight not found.", "FLIGHT_NOT_FOUND", 404)
    return flight, None


@disruptions_bp.post("/api/disruptions/delay")
def simulate_delay():
    payload = request.get_json(silent=True) or {}

    raw_minutes = payload.get("delay_minutes")
    if raw_minutes is None:
        return error_response(
            "delay_minutes is required.", "VALIDATION_ERROR", 400
        )
    try:
        delay_minutes = int(raw_minutes)
    except (TypeError, ValueError):
        return error_response(
            "delay_minutes must be a whole number of minutes.",
            "VALIDATION_ERROR",
            400,
        )
    if not 1 <= delay_minutes <= MAX_DELAY_MINUTES:
        return error_response(
            f"delay_minutes must be between 1 and {MAX_DELAY_MINUTES}.",
            "VALIDATION_ERROR",
            400,
        )

    flight, error = _load_flight(payload)
    if error:
        return error

    if flight.status == "cancelled":
        return error_response(
            "This flight is cancelled. Reseed the demo data to schedule it again.",
            "FLIGHT_CANCELLED",
            400,
        )
    if flight.status in ("departed", "arrived"):
        return error_response(
            f"Cannot delay a flight that has already {flight.status}.",
            "FLIGHT_ALREADY_COMPLETED",
            400,
        )

    # Cumulative delay: delaying twice keeps estimated times consistent with
    # the original schedule instead of drifting.
    total_delay = current_delay_minutes(flight) + delay_minutes
    flight.estimated_departure = flight.scheduled_departure + timedelta(
        minutes=total_delay
    )
    flight.estimated_arrival = flight.scheduled_arrival + timedelta(
        minutes=total_delay
    )
    flight.status = "delayed"

    disruption = Disruption(
        flight_id=flight.id,
        disruption_type="delay",
        description=(
            f"{flight.flight_number} delayed by {total_delay} minutes "
            f"(simulated +{delay_minutes} minutes)."
        ),
        delay_minutes=total_delay,
        severity=severity_for_delay(total_delay),
        status="active",
    )
    db.session.add(disruption)
    db.session.flush()

    db.session.add(
        ActivityLog(
            event_type="flight_delay",
            event_description=(
                f"{flight.flight_number} "
                f"({flight.departure_airport} → {flight.arrival_airport}) delayed "
                f"{delay_minutes} minutes. Estimated departure now "
                f"{flight.estimated_departure.strftime('%H:%M')}."
            ),
            source_agent="Disruption Engine",
            severity="warning",
        )
    )

    db.session.commit()

    return (
        jsonify(
            {
                "success": True,
                "data": {
                    "flight": flight.to_dict(),
                    "disruption": disruption.to_dict(),
                    "applied_delay_minutes": total_delay,
                    "is_simulated": True,
                },
                "message": (
                    f"{flight.flight_number} delayed by {delay_minutes} minutes "
                    f"(disruption #{disruption.id} recorded)."
                ),
            }
        ),
        201,
    )


@disruptions_bp.post("/api/disruptions/cancel")
def simulate_cancellation():
    payload = request.get_json(silent=True) or {}

    flight, error = _load_flight(payload)
    if error:
        return error

    if flight.status == "cancelled":
        return error_response(
            "This flight is already cancelled.",
            "FLIGHT_ALREADY_CANCELLED",
            400,
        )
    if flight.status in ("departed", "arrived"):
        return error_response(
            f"Cannot cancel a flight that has already {flight.status}.",
            "FLIGHT_ALREADY_COMPLETED",
            400,
        )

    already_delayed = current_delay_minutes(flight)
    flight.status = "cancelled"

    disruption = Disruption(
        flight_id=flight.id,
        disruption_type="cancellation",
        description=(
            f"{flight.flight_number} "
            f"({flight.departure_airport} → {flight.arrival_airport}) cancelled "
            f"(simulated)."
        ),
        delay_minutes=already_delayed,
        severity="critical",
        status="active",
    )
    db.session.add(disruption)
    db.session.flush()

    db.session.add(
        ActivityLog(
            event_type="flight_cancellation",
            event_description=(
                f"{flight.flight_number} "
                f"({flight.departure_airport} → {flight.arrival_airport}) "
                f"cancelled in simulation."
            ),
            source_agent="Disruption Engine",
            severity="critical",
        )
    )

    db.session.commit()

    return (
        jsonify(
            {
                "success": True,
                "data": {
                    "flight": flight.to_dict(),
                    "disruption": disruption.to_dict(),
                    "is_simulated": True,
                },
                "message": (
                    f"{flight.flight_number} cancelled "
                    f"(disruption #{disruption.id} recorded)."
                ),
            }
        ),
        201,
    )


@disruptions_bp.get("/api/disruptions")
def list_disruptions():
    disruptions = Disruption.query.order_by(Disruption.id.desc()).all()

    data = []
    for disruption in disruptions:
        item = disruption.to_dict()
        item["findings_count"] = len(disruption.impacts)
        item["has_recovery_plan"] = bool(disruption.recovery_plans)
        data.append(item)

    return jsonify({"success": True, "data": data, "total": len(data)})


@disruptions_bp.get("/api/disruptions/<int:disruption_id>")
def get_disruption(disruption_id):
    disruption = db.session.get(Disruption, disruption_id)
    if disruption is None:
        return error_response("Disruption not found.", "DISRUPTION_NOT_FOUND", 404)

    impacts = sorted(disruption.impacts, key=lambda impact: impact.id)
    latest_impact = impacts[-1].to_dict() if impacts else None
    plan = latest_plan(disruption)
    cascade = latest_run(disruption)

    return jsonify(
        {
            "success": True,
            "data": {
                "disruption": disruption.to_dict(),
                "flight": disruption.flight.to_dict() if disruption.flight else None,
                "impacts": [impact.to_dict() for impact in impacts],
                "analysis": {
                    "analyzed": bool(impacts),
                    "agent_count": len(impacts),
                    "last_run_at": latest_impact["timestamp"] if latest_impact else None,
                },
                "recovery_plan": plan.to_dict() if plan else None,
                "cascade": serialize_run(cascade) if cascade else None,
                "notifications": [
                    notification.to_dict()
                    for notification in disruption.notifications
                ],
            },
        }
    )

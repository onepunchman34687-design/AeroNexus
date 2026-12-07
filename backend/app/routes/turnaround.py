"""Turnaround board and ground-handling milestone updates."""

from flask import Blueprint, jsonify, request

from app.auth import require_write_access
from app.models import ActivityLog, Flight, TurnaroundTask, db
from app.responses import error_response
from app.services import turnaround_service

turnaround_bp = Blueprint("turnaround", __name__)

RISK_FILTERS = ("all", "on_track", "at_risk", "blocked")


@turnaround_bp.get("/api/turnaround")
def turnaround_board():
    """Every departure's checklist progress, with a risk filter."""
    risk = (request.args.get("risk") or "all").strip().lower()
    if risk not in RISK_FILTERS:
        return error_response(
            f"Unknown risk filter '{risk}'. Use one of: {', '.join(RISK_FILTERS)}.",
            "INVALID_RISK_FILTER",
            400,
        )

    flights = (
        Flight.query.filter(Flight.status != "cancelled")
        .order_by(Flight.scheduled_departure, Flight.flight_number)
        .all()
    )
    rows = [turnaround_service.summarise(flight) for flight in flights]
    if risk != "all":
        rows = [row for row in rows if row["risk"] == risk]

    return jsonify(
        {
            "success": True,
            "data": rows,
            "total": len(rows),
            "summary": {
                "flights": len(rows),
                "blocked": sum(1 for row in rows if row["risk"] == "blocked"),
                "at_risk": sum(1 for row in rows if row["risk"] == "at_risk"),
                "on_track": sum(1 for row in rows if row["risk"] == "on_track"),
                "tasks": sum(row["total_tasks"] for row in rows),
                "completed_tasks": sum(row["completed_tasks"] for row in rows),
            },
        }
    )


@turnaround_bp.get("/api/flights/<int:flight_id>/turnaround")
def flight_turnaround(flight_id):
    flight = db.session.get(Flight, flight_id)
    if flight is None:
        return error_response("Flight not found.", "FLIGHT_NOT_FOUND", 404)
    return jsonify({"success": True, "data": turnaround_service.summarise(flight)})


@turnaround_bp.patch("/api/turnaround/tasks/<int:task_id>")
def update_turnaround_task(task_id):
    guard = require_write_access()
    if guard is not None:
        return guard

    task = db.session.get(TurnaroundTask, task_id)
    if task is None:
        return error_response(
            "Turnaround task not found.", "TURNAROUND_TASK_NOT_FOUND", 404
        )

    # Capture old state for the audit log.
    old_status = task.status
    old_actual = task.actual_time.isoformat() if task.actual_time else None
    old_blocker = task.blocker

    error = turnaround_service.apply_update(task, request.get_json(silent=True) or {})
    if error:
        return error_response(error, "VALIDATION_ERROR", 400)

    # Build the response payload before committing so a failure in summarise
    # does not leave the task saved with no response.
    flight = task.flight
    summary = turnaround_service.summarise(flight)
    message = (
        f"{flight.flight_number} · {task.task_name} marked "
        f"{task.status.replace('_', ' ')}."
    )

    db.session.add(
        ActivityLog(
            event_type="turnaround_update",
            event_description=(
                f"{flight.flight_number} · {task.task_name}: "
                f"{old_status} → {task.status}"
                + (f"; blocker: {task.blocker}" if task.blocker else "")
                + f" (owner: {task.owner})"
            ),
            source_agent="Turnaround Board",
            severity="warning" if task.status == "blocked" else "info",
        )
    )

    db.session.commit()

    return jsonify(
        {
            "success": True,
            "data": {
                "task": task.to_dict(),
                "turnaround": summary,
            },
            "message": message,
        }
    )

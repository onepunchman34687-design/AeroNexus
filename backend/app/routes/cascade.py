"""Cascade trace endpoints (V2). Deterministic and Groq-independent."""

from flask import Blueprint, jsonify

from app.models import Disruption, db
from app.responses import error_response
from app.services.cascade_service import latest_run, run_cascade, serialize_run

cascade_bp = Blueprint("cascade", __name__)


@cascade_bp.post("/api/agents/cascade/<int:disruption_id>")
def trace_cascade(disruption_id):
    disruption = db.session.get(Disruption, disruption_id)
    if disruption is None:
        return error_response("Disruption not found.", "DISRUPTION_NOT_FOUND", 404)
    if disruption.flight is None:
        return error_response(
            "This disruption is not linked to a flight.",
            "DISRUPTION_WITHOUT_FLIGHT",
            400,
        )
    if not disruption.impacts:
        return error_response(
            "Run the five analysis agents before tracing a cascade.",
            "ANALYSIS_REQUIRED",
            400,
        )

    run = run_cascade(disruption)
    data = serialize_run(run)
    return jsonify(
        {
            "success": True,
            "data": data,
            "message": (
                f"Cascade traced for {run.root_flight.flight_number}: "
                f"{data['stats']['direct']} direct and "
                f"{data['stats']['indirect']} propagated impacts "
                f"(depth {data['stats']['max_depth_reached']}, "
                f"{data['stats']['pre_existing']} pre-existing)."
            ),
        }
    )


@cascade_bp.get("/api/cascade/<int:disruption_id>")
def get_cascade(disruption_id):
    disruption = db.session.get(Disruption, disruption_id)
    if disruption is None:
        return error_response("Disruption not found.", "DISRUPTION_NOT_FOUND", 404)

    run = latest_run(disruption)
    if run is None:
        return error_response(
            "No cascade trace exists for this disruption.",
            "CASCADE_NOT_FOUND",
            404,
        )
    return jsonify({"success": True, "data": serialize_run(run)})

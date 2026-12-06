"""Run the analysis agents and the Recovery Planning Agent."""

from flask import Blueprint, jsonify

from app.models import Disruption, db
from app.responses import error_response
from app.services.disruption_service import run_analysis
from app.services.recovery_service import generate_recovery_plan, latest_plan

agents_bp = Blueprint("agents", __name__)


@agents_bp.post("/api/agents/run/<int:disruption_id>")
def run_agents(disruption_id):
    disruption = db.session.get(Disruption, disruption_id)
    if disruption is None:
        return error_response("Disruption not found.", "DISRUPTION_NOT_FOUND", 404)
    if disruption.flight is None:
        return error_response(
            "This disruption is not linked to a flight.",
            "DISRUPTION_WITHOUT_FLIGHT",
            400,
        )

    results = run_analysis(disruption)

    return jsonify(
        {
            "success": True,
            "data": {"disruption": disruption.to_dict(), "agents": results},
            "message": f"Agent analysis complete: {len(results)} findings recorded.",
        }
    )


@agents_bp.post("/api/agents/recovery/<int:disruption_id>")
def run_recovery(disruption_id):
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
            "Run the five analysis agents before generating a recovery plan.",
            "ANALYSIS_REQUIRED",
            400,
        )

    plan, envelope = generate_recovery_plan(disruption)

    return jsonify(
        {
            "success": True,
            "data": {
                "disruption": disruption.to_dict(),
                "recovery_plan": plan.to_dict(),
                "recovery_agent": envelope,
            },
            "message": (
                f"Recovery plan #{plan.id} generated via {plan.generation_method} "
                f"with {len(plan.actions)} actions "
                f"({len(disruption.notifications)} simulated notifications)."
            ),
        }
    )


@agents_bp.get("/api/recovery-plans/<int:disruption_id>")
def get_recovery_plan(disruption_id):
    disruption = db.session.get(Disruption, disruption_id)
    if disruption is None:
        return error_response("Disruption not found.", "DISRUPTION_NOT_FOUND", 404)

    plan = latest_plan(disruption)
    if plan is None:
        return error_response(
            "No recovery plan has been generated for this disruption.",
            "RECOVERY_PLAN_NOT_FOUND",
            404,
        )

    return jsonify({"success": True, "data": plan.to_dict()})

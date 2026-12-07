"""Shared resource planning endpoints."""

from flask import Blueprint, jsonify, request

from app.auth import require_write_access
from app.models import Airport, db
from app.responses import error_response
from app.services import resource_service

resources_bp = Blueprint("resources", __name__)


@resources_bp.get("/api/resources")
def resources_board():
    """Resource summary for every airport."""
    return jsonify({"success": True, "data": resource_service.summarise_all()})


@resources_bp.get("/api/airports/<string:airport_code>/resources")
def airport_resources(airport_code):
    airport = Airport.query.filter_by(airport_code=airport_code.upper()).first()
    if airport is None:
        return error_response("Airport not found.", "AIRPORT_NOT_FOUND", 404)
    return jsonify({"success": True, "data": resource_service.summarise_airport(airport)})


@resources_bp.patch("/api/resources/bridges/<int:bridge_id>")
def update_bridge(bridge_id):
    guard = require_write_access()
    if guard is not None:
        return guard
    from app.models import BoardingBridge

    bridge = db.session.get(BoardingBridge, bridge_id)
    if bridge is None:
        return error_response("Boarding bridge not found.", "BRIDGE_NOT_FOUND", 404)
    payload = request.get_json(silent=True) or {}
    status = (payload.get("status") or "").strip().lower()
    if status not in ("available", "occupied", "maintenance", "closed"):
        return error_response("Invalid bridge status.", "VALIDATION_ERROR", 400)
    bridge.status = status
    db.session.commit()
    return jsonify({"success": True, "data": bridge.to_dict()})


@resources_bp.patch("/api/resources/checkin/<int:counter_id>")
def update_counter(counter_id):
    guard = require_write_access()
    if guard is not None:
        return guard
    from app.models import CheckInCounter

    counter = db.session.get(CheckInCounter, counter_id)
    if counter is None:
        return error_response("Check-in counter not found.", "COUNTER_NOT_FOUND", 404)
    payload = request.get_json(silent=True) or {}
    status = (payload.get("status") or "").strip().lower()
    if status not in ("available", "occupied", "maintenance", "closed"):
        return error_response("Invalid counter status.", "VALIDATION_ERROR", 400)
    counter.status = status
    db.session.commit()
    return jsonify({"success": True, "data": counter.to_dict()})


@resources_bp.patch("/api/resources/belts/<int:belt_id>")
def update_belt(belt_id):
    guard = require_write_access()
    if guard is not None:
        return guard
    from app.models import BaggageBelt

    belt = db.session.get(BaggageBelt, belt_id)
    if belt is None:
        return error_response("Baggage belt not found.", "BELT_NOT_FOUND", 404)
    payload = request.get_json(silent=True) or {}
    status = (payload.get("status") or "").strip().lower()
    if status not in ("available", "occupied", "maintenance", "closed"):
        return error_response("Invalid belt status.", "VALIDATION_ERROR", 400)
    belt.status = status
    db.session.commit()
    return jsonify({"success": True, "data": belt.to_dict()})

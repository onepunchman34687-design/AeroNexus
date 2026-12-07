"""Read-only reference endpoints for airports, airlines, delay codes and schedules.

These are additive: every existing endpoint keeps its path and response shape.
"""

from datetime import datetime, timedelta

from flask import Blueprint, jsonify, request
from sqlalchemy import func, or_

from app.models import Aircraft, Airline, Airport, Flight, Gate, db
from app.responses import error_response, pagination
from app.services import delay_codes

network_bp = Blueprint("network", __name__)

FLIGHT_STATUSES = (
    "scheduled",
    "boarding",
    "departed",
    "arrived",
    "delayed",
    "cancelled",
)


@network_bp.get("/api/airlines")
def list_airlines():
    counts = dict(
        db.session.query(Flight.airline_code, func.count(Flight.id))
        .group_by(Flight.airline_code)
        .all()
    )
    aircraft_counts = dict(
        db.session.query(Aircraft.airline_code, func.count(Aircraft.id))
        .group_by(Aircraft.airline_code)
        .all()
    )
    airlines = Airline.query.order_by(Airline.iata_code).all()
    data = [
        {
            **airline.to_dict(),
            "flights": counts.get(airline.iata_code, 0),
            "aircraft": aircraft_counts.get(airline.iata_code, 0),
        }
        for airline in airlines
    ]
    return jsonify({"success": True, "data": data, "total": len(data)})


@network_bp.get("/api/airports/<string:code>")
def get_airport(code):
    airport = Airport.query.filter(
        func.upper(Airport.airport_code) == code.strip().upper()
    ).first()
    if airport is None:
        return error_response("Airport not found.", "AIRPORT_NOT_FOUND", 404)

    flights = Flight.query.filter(
        or_(
            Flight.departure_airport == airport.airport_code,
            Flight.arrival_airport == airport.airport_code,
        )
    ).all()

    carrier_rows = (
        db.session.query(
            Flight.airline_code,
            func.count(Flight.id),
            func.min(Flight.scheduled_departure),
            func.max(Flight.scheduled_departure),
        )
        .filter(
            or_(
                Flight.departure_airport == airport.airport_code,
                Flight.arrival_airport == airport.airport_code,
            )
        )
        .group_by(Flight.airline_code)
        .order_by(Flight.airline_code)
        .all()
    )
    names = {
        airline.iata_code: airline.name
        for airline in Airline.query.filter(
            Airline.iata_code.in_([row[0] for row in carrier_rows])
        ).all()
    }

    data = airport.to_summary()
    data["gate_codes"] = sorted(gate.gate_code for gate in airport.gates)
    data["carriers"] = [
        {
            "airline_code": row[0],
            "airline_name": names.get(row[0]),
            "flights": row[1],
            "first_departure": row[2].isoformat() if row[2] else None,
            "last_departure": row[3].isoformat() if row[3] else None,
        }
        for row in carrier_rows
        if row[0]
    ]
    data["departures"] = sum(
        1 for flight in flights if flight.departure_airport == airport.airport_code
    )
    data["arrivals"] = sum(
        1 for flight in flights if flight.arrival_airport == airport.airport_code
    )
    return jsonify({"success": True, "data": data})


@network_bp.get("/api/delay-codes")
def list_delay_codes():
    codes = delay_codes.all_codes()
    return jsonify(
        {
            "success": True,
            "data": codes,
            "groups": delay_codes.grouped_codes(),
            "total": len(codes),
            "default_code": delay_codes.DEFAULT_DELAY_CODE,
        }
    )


@network_bp.get("/api/cancellation-causes")
def list_cancellation_causes():
    data = delay_codes.CANCELLATION_CAUSES
    return jsonify({"success": True, "data": data, "total": len(data)})


@network_bp.get("/api/schedules")
def list_schedules():
    """The operating-day schedule, filterable by airport, country, carrier and date."""
    search = (request.args.get("search") or "").strip()
    status = (request.args.get("status") or "").strip().lower()
    airport_code = (request.args.get("airport") or "").strip().upper()
    country = (request.args.get("country") or "").strip()
    carrier = (request.args.get("carrier") or "").strip().upper()
    date_text = (request.args.get("date") or "").strip()

    if status and status != "all" and status not in FLIGHT_STATUSES:
        return error_response(
            f"Unknown status '{status}'. Use one of: {', '.join(FLIGHT_STATUSES)}.",
            "INVALID_STATUS",
            400,
        )

    query = Flight.query

    if search:
        pattern = f"%{search}%"
        query = query.filter(
            or_(
                Flight.flight_number.ilike(pattern),
                Flight.airline.ilike(pattern),
                Flight.airline_code.ilike(pattern),
                Flight.departure_airport.ilike(pattern),
                Flight.arrival_airport.ilike(pattern),
            )
        )

    if carrier:
        if Airline.query.filter_by(iata_code=carrier).first() is None:
            return error_response(
                f"Unknown carrier '{carrier}'.", "INVALID_CARRIER", 400
            )
        query = query.filter(Flight.airline_code == carrier)

    if airport_code:
        if Airport.query.filter_by(airport_code=airport_code).first() is None:
            return error_response(
                f"Unknown airport '{airport_code}'.", "INVALID_AIRPORT", 400
            )
        query = query.filter(
            or_(
                Flight.departure_airport == airport_code,
                Flight.arrival_airport == airport_code,
            )
        )

    if country:
        codes = [
            airport.airport_code
            for airport in Airport.query.filter(
                func.lower(Airport.country) == country.lower()
            ).all()
        ]
        if not codes:
            return error_response(
                f"Unknown country '{country}'.", "INVALID_COUNTRY", 400
            )
        query = query.filter(
            or_(
                Flight.departure_airport.in_(codes),
                Flight.arrival_airport.in_(codes),
            )
        )

    if date_text:
        try:
            start = datetime.strptime(date_text, "%Y-%m-%d")
        except ValueError:
            return error_response(
                "date must be YYYY-MM-DD.", "VALIDATION_ERROR", 400
            )
        query = query.filter(
            Flight.scheduled_departure >= start,
            Flight.scheduled_departure < start + timedelta(days=1),
        )

    if status and status != "all":
        query = query.filter(Flight.status == status)

    ordered = query.order_by(Flight.scheduled_departure, Flight.flight_number)
    total = ordered.count()
    limit, offset = pagination()
    flights = ordered.offset(offset).limit(limit).all()

    return jsonify(
        {
            "success": True,
            "data": [flight.to_dict() for flight in flights],
            "total": total,
            "limit": limit,
            "offset": offset,
            "filters": {
                "airport": airport_code or None,
                "country": country or None,
                "carrier": carrier or None,
                "date": date_text or None,
                "status": status or None,
            },
        }
    )

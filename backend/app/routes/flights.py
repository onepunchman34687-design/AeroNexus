"""Airport and flight read endpoints (list, search, status filter, detail)."""

from flask import Blueprint, jsonify, request
from sqlalchemy import or_

from app.models import Airport, BaggageTransfer, Flight, db
from app.responses import error_response

flights_bp = Blueprint("flights", __name__)

FLIGHT_STATUSES = (
    "scheduled",
    "boarding",
    "departed",
    "arrived",
    "delayed",
    "cancelled",
)


@flights_bp.get("/api/airports")
def list_airports():
    airports = Airport.query.order_by(Airport.airport_code).all()

    data = []
    for airport in airports:
        item = airport.to_summary()
        item["gate_codes"] = sorted(gate.gate_code for gate in airport.gates)
        data.append(item)

    return jsonify({"success": True, "data": data, "total": len(data)})


@flights_bp.get("/api/flights")
def list_flights():
    """List flights, optionally filtered by free-text search and status."""
    search = (request.args.get("search") or "").strip()
    status = (request.args.get("status") or "").strip().lower()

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
                Flight.departure_airport.ilike(pattern),
                Flight.arrival_airport.ilike(pattern),
            )
        )

    if status and status != "all":
        query = query.filter(Flight.status == status)

    flights = query.order_by(Flight.scheduled_departure, Flight.flight_number).all()

    return jsonify(
        {
            "success": True,
            "data": [flight.to_dict() for flight in flights],
            "total": len(flights),
        }
    )


@flights_bp.get("/api/flights/<int:flight_id>")
def get_flight(flight_id):
    flight = db.session.get(Flight, flight_id)
    if flight is None:
        return error_response("Flight not found.", "FLIGHT_NOT_FOUND", 404)

    bookings = sorted(flight.bookings, key=lambda booking: booking.booking_reference)

    data = flight.to_dict()
    data["gate"] = flight.gate.to_dict() if flight.gate else None
    data["gate_note"] = (
        None
        if flight.gate
        else "No departure gate. This flight departs from an airport outside the "
        "simulated network (see docs/architecture.md)."
    )
    data["bookings_summary"] = {
        "total": len(bookings),
        "connecting": sum(1 for booking in bookings if booking.connecting_booking_id),
        "records": [
            {
                "booking_reference": booking.booking_reference,
                "passenger_reference": (
                    booking.passenger.passenger_reference
                    if booking.passenger
                    else None
                ),
                "passenger_name": (
                    booking.passenger.passenger_name if booking.passenger else None
                ),
                "seat_number": booking.seat_number,
                "booking_status": booking.booking_status,
                "connecting_flight_number": (
                    booking.connecting_booking.flight.flight_number
                    if booking.connecting_booking
                    and booking.connecting_booking.flight
                    else None
                ),
            }
            for booking in bookings
        ],
    }
    data["crew"] = [
        assignment.to_dict()
        for assignment in sorted(
            flight.crew_assignments,
            key=lambda item: (item.crew.crew_reference if item.crew else ""),
        )
    ]
    data["baggage_transfers"] = [
        transfer.to_dict()
        for transfer in BaggageTransfer.query.filter_by(
            incoming_flight_id=flight.id
        ).all()
    ]
    data["disruptions"] = [
        disruption.to_dict()
        for disruption in sorted(
            flight.disruptions, key=lambda item: item.id, reverse=True
        )
    ]

    return jsonify({"success": True, "data": data})

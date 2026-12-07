"""Cancellation as a flow: cause, affected load, broken rotation, rebooking.

A cancellation is not just ``flights.status = 'cancelled'``. This module records
the BTS cause category, the passengers and bags carried, the remainder of the
airframe's rotation (which cannot operate) and later services that could take the
displaced load. Nothing here sends a real notification or rebooks anyone. The
rebooking rows are unverified candidates: the schedule is filtered by route and
time, but seat availability and connection feasibility are not checked, and the
rows say so explicitly.
"""

import json
from datetime import timedelta

from sqlalchemy import or_

from app.models import BaggageTransfer, Cancellation, Flight, db
from app.services import delay_codes


def _leg_row(flight, disposition):
    return {
        "flight_id": flight.id,
        "flight_number": flight.flight_number,
        "route": f"{flight.departure_airport} → {flight.arrival_airport}",
        "scheduled_departure": flight.scheduled_departure.isoformat(),
        "scheduled_arrival": flight.scheduled_arrival.isoformat(),
        "aircraft_type": (
            flight.aircraft.aircraft_type if flight.aircraft else None
        ),
        "disposition": disposition,
    }


# Minimum connection time (minutes) for a passenger to reach a rebooking.
MIN_CONNECTION_MINUTES = 45


def _later_services(departure_airport, arrival_airport, after, exclude_id):
    # Filter out services that depart before a passenger could reach them.
    earliest = after + timedelta(minutes=MIN_CONNECTION_MINUTES)
    return (
        Flight.query.filter(
            Flight.departure_airport == departure_airport,
            Flight.arrival_airport == arrival_airport,
            Flight.id != exclude_id,
            Flight.scheduled_departure > earliest,
            Flight.status != "cancelled",
        )
        .order_by(Flight.scheduled_departure)
        .limit(4)
        .all()
    )


def _rebooking_rows(flight):
    """Later services for the cancelled route and for every broken connection."""
    demand = {}
    demand[(flight.departure_airport, flight.arrival_airport)] = (
        demand.get((flight.departure_airport, flight.arrival_airport), 0)
        + max(1, int(flight.passenger_count or 0))
    )

    connecting = 0
    for booking in flight.bookings:
        onward = booking.connecting_booking
        if onward is None or onward.flight is None:
            continue
        connecting += 1
        key = (onward.flight.departure_airport, onward.flight.arrival_airport)
        demand[key] = demand.get(key, 0) + 1

    rows = []
    for (departure_airport, arrival_airport), passengers in sorted(demand.items()):
        options = _later_services(
            departure_airport, arrival_airport, flight.scheduled_departure, flight.id
        )
        rows.append(
            {
                "route": f"{departure_airport} → {arrival_airport}",
                "affected_passengers": passengers,
                "options": [
                    {
                        "flight_id": option.id,
                        "flight_number": option.flight_number,
                        "airline_code": option.airline_code,
                        "scheduled_departure": option.scheduled_departure.isoformat(),
                        "scheduled_arrival": option.scheduled_arrival.isoformat(),
                        "aircraft_type": (
                            option.aircraft.aircraft_type
                            if option.aircraft
                            else None
                        ),
                    }
                    for option in options
                ],
                "status": "candidate",
                "capacity_checked": False,
                "connection_checked": True,
                "note": (
                    None
                    if options
                    else "No later service on this route in the simulated window."
                ),
            }
        )
    return rows, connecting


def build_cancellation(flight):
    """Compute the operational consequences of cancelling ``flight``."""
    broken_rotation = []
    if flight.aircraft is not None:
        for leg in sorted(
            flight.aircraft.flights, key=lambda item: item.scheduled_departure
        ):
            if leg.id == flight.id:
                continue
            if leg.scheduled_departure > flight.scheduled_departure:
                broken_rotation.append(
                    _leg_row(
                        leg,
                        "inbound aircraft unavailable — replacement airframe or re-timing required",
                    )
                )

    transfers = (
        BaggageTransfer.query.filter(
            or_(
                BaggageTransfer.incoming_flight_id == flight.id,
                BaggageTransfer.connecting_flight_id == flight.id,
            )
        ).all()
    )
    rebooking, connecting = _rebooking_rows(flight)

    return {
        "cause_category": delay_codes.DEFAULT_CANCELLATION_CAUSE,
        "broken_rotation": broken_rotation,
        "rebooking": rebooking,
        "affected_passengers": int(flight.passenger_count or 0),
        "identified_passengers": len(flight.bookings),
        "connecting_passengers": connecting,
        "affected_bags": len(transfers),
        "rebooking_verified": False,
        "rebooking_note": (
            "Candidate services only: seat availability and onward connection "
            "feasibility are not checked."
        ),
    }


def record_cancellation(flight, disruption, cause_category, cause_code=None):
    """Persist the cancellation flow for a disruption and return the row."""
    details = build_cancellation(flight)
    cause_code = cause_code or delay_codes.cause_code_for(cause_category) or "A"

    flight.cancellation_cause = cause_category
    cancellation = Cancellation(
        disruption_id=disruption.id,
        flight_id=flight.id,
        cause_category=cause_category,
        cause_code=cause_code,
        affected_passengers=details["affected_passengers"],
        identified_passengers=details["identified_passengers"],
        affected_bags=details["affected_bags"],
        broken_rotation_json=json.dumps(details["broken_rotation"], sort_keys=True),
        rebooking_json=json.dumps(details["rebooking"], sort_keys=True),
    )
    db.session.add(cancellation)
    db.session.flush()
    return cancellation, details

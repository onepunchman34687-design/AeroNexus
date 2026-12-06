"""Agent 2 - Passenger Impact Agent (Section 8, Agent 2).

Reports two distinct numbers and never conflates them:
  * identified_in_sample   - passengers found in the booking records
  * estimated_total_onboard - the flight's estimated passenger_count
"""

from datetime import timedelta

from app.agents.base import agent_result, iso

MIN_CONNECTION_MINUTES = 30


def analyze(flight, disruption, delay_minutes):
    cancelled = disruption.disruption_type == "cancellation"
    bookings = list(flight.bookings)
    identified = len(bookings)
    connecting = [booking for booking in bookings if booking.connecting_booking_id]

    at_risk_passengers = set()
    at_risk_flights = set()
    cutoff = flight.estimated_arrival + timedelta(minutes=MIN_CONNECTION_MINUTES)

    for booking in connecting:
        onward = booking.connecting_booking
        if onward is None or onward.flight is None:
            continue
        # A cancelled inbound flight misses every connection.
        if cancelled or onward.flight.estimated_departure < cutoff:
            at_risk_passengers.add(booking.passenger_id)
            at_risk_flights.add(onward.flight.flight_number)

    at_risk = len(at_risk_passengers)

    if at_risk and cancelled:
        status, severity = "CRITICAL", "critical"
    elif at_risk:
        status, severity = "WARNING", "high"
    else:
        status, severity = "NORMAL", "low"

    finding = (
        f"{at_risk} of {identified} identified passengers at risk of missing connections"
        if at_risk
        else f"No connection risk for the {identified} passengers identified in sample bookings"
    )

    details = {
        "identified_in_sample": identified,
        "connecting_at_risk": at_risk,
        "estimated_total_onboard": flight.passenger_count,
        "at_risk_connecting_flights": sorted(at_risk_flights),
        "updated_arrival_time": iso(flight.estimated_arrival),
        "minimum_connection_minutes": MIN_CONNECTION_MINUTES,
        "note": (
            f"{identified} passengers identified in sample booking data. "
            f"{flight.flight_number} carries an estimated "
            f"{flight.passenger_count} total passengers."
        ),
    }

    return agent_result(
        "Passenger Impact Agent",
        status,
        finding,
        details,
        severity,
        "bookings table + flights.passenger_count",
    )

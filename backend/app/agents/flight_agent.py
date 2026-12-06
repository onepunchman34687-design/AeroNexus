"""Agent 1 - Flight Monitoring Agent (Section 8, Agent 1)."""

from app.agents.base import agent_result, iso


def analyze(flight, disruption, delay_minutes):
    cancelled = disruption.disruption_type == "cancellation"

    if cancelled:
        status, severity = "CRITICAL", "critical"
        finding = f"Flight {flight.flight_number} cancelled"
    elif delay_minutes <= 30:
        status, severity = "WARNING", "low"
        finding = f"Flight {flight.flight_number} delayed by {delay_minutes} minutes"
    elif delay_minutes <= 60:
        status, severity = "WARNING", "medium"
        finding = f"Flight {flight.flight_number} delayed by {delay_minutes} minutes"
    elif delay_minutes <= 120:
        status, severity = "CRITICAL", "high"
        finding = f"Flight {flight.flight_number} delayed by {delay_minutes} minutes"
    else:
        status, severity = "CRITICAL", "critical"
        finding = f"Flight {flight.flight_number} delayed by {delay_minutes} minutes"

    details = {
        "flight_number": flight.flight_number,
        "route": f"{flight.departure_airport} → {flight.arrival_airport}",
        "delay_minutes": delay_minutes,
        "original_departure": iso(flight.scheduled_departure),
        "updated_departure": iso(flight.estimated_departure),
        "original_arrival": iso(flight.scheduled_arrival),
        "updated_arrival": iso(flight.estimated_arrival),
    }

    return agent_result(
        "Flight Monitoring Agent",
        status,
        finding,
        details,
        severity,
        "flights table",
    )

"""Agent 3 - Gate Management Agent (Section 8, Agent 3).

Occupancy window = estimated departure - 30 min  ->  estimated departure + 15 min.
Two flights conflict when their windows overlap.
"""

from datetime import timedelta

from app.agents.base import agent_result, hhmm
from app.models import Flight

WINDOW_BEFORE_MINUTES = 30
WINDOW_AFTER_MINUTES = 15


def occupancy_window(flight):
    start = flight.estimated_departure - timedelta(minutes=WINDOW_BEFORE_MINUTES)
    end = flight.estimated_departure + timedelta(minutes=WINDOW_AFTER_MINUTES)
    return start, end


def find_free_gate(flight):
    """First available gate at the departure airport that no other flight uses."""
    airport = flight.airport
    if airport is None:
        return None

    taken_gate_ids = {
        other.gate_id
        for other in Flight.query.filter(
            Flight.airport_id == airport.id, Flight.id != flight.id
        ).all()
        if other.gate_id
    }

    for gate in sorted(airport.gates, key=lambda item: item.gate_code):
        if (
            gate.status == "available"
            and gate.id != flight.gate_id
            and gate.id not in taken_gate_ids
        ):
            return gate
    return None


def analyze(flight, disruption, delay_minutes):
    if flight.gate is None:
        return agent_result(
            "Gate Management Agent",
            "NORMAL",
            f"No departure gate is assigned to {flight.flight_number}",
            {
                "current_gate": None,
                "note": (
                    "Gate conflict analysis skipped: this flight departs from an "
                    "airport outside the simulated network."
                ),
            },
            "low",
            "gates table + flights table",
        )

    start, end = occupancy_window(flight)
    flight_date = flight.scheduled_departure.date()

    conflict = None
    for other in flight.gate.flights:
        if other.id == flight.id or other.scheduled_departure.date() != flight_date:
            continue
        other_start, other_end = occupancy_window(other)
        overlap = int(
            (min(end, other_end) - max(start, other_start)).total_seconds() // 60
        )
        if overlap > 0 and (conflict is None or overlap > conflict["overlap"]):
            conflict = {
                "flight": other,
                "overlap": overlap,
                "start": other_start,
                "end": other_end,
            }

    details = {
        "current_gate": flight.gate.gate_code,
        "disrupted_flight_window": f"{hhmm(start)} — {hhmm(end)}",
        "conflicting_flight": conflict["flight"].flight_number if conflict else None,
        "conflicting_flight_window": (
            f"{hhmm(conflict['start'])} — {hhmm(conflict['end'])}" if conflict else None
        ),
        "overlap_minutes": conflict["overlap"] if conflict else 0,
        "suggested_alternative": None,
        "alternative_available": False,
    }

    if conflict is None:
        return agent_result(
            "Gate Management Agent",
            "NORMAL",
            f"No gate conflict for {flight.flight_number} at Gate {details['current_gate']}",
            details,
            "low",
            "gates table + flights table",
        )

    alternative = find_free_gate(flight)
    if alternative is not None:
        details["suggested_alternative"] = alternative.gate_code
        details["alternative_available"] = True

    finding = (
        f"Gate conflict: {flight.flight_number} and {details['conflicting_flight']} "
        f"both require Gate {details['current_gate']}"
    )

    return agent_result(
        "Gate Management Agent",
        "CRITICAL",
        finding,
        details,
        "high",
        "gates table + flights table",
    )

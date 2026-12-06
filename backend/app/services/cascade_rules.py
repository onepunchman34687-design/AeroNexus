"""Deterministic rules for the cascading impact engine (V2).

Every threshold is imported from the analysis agent that already owns it, so the
cascade can never drift from the MVP's arithmetic. Nothing here calls Groq, and
nothing here mutates a flight, booking, baggage or crew record.
"""

from datetime import timedelta

from app.agents.baggage_agent import AT_RISK_THRESHOLD_MINUTES
from app.agents.crew_agent import DUTY_LIMIT_HOURS
from app.agents.gate_agent import WINDOW_AFTER_MINUTES, WINDOW_BEFORE_MINUTES
from app.agents.passenger_agent import MIN_CONNECTION_MINUTES

ENGINE_VERSION = "cascade-1.0"

DEFAULT_MAX_DEPTH = 3
HARD_MAX_DEPTH = 5
DEFAULT_MAX_NODES = 200
HARD_MAX_NODES = 500

# A crew member needs this much time on the ground before operating a later flight.
CREW_REPORT_BUFFER_MINUTES = 15

SEVERITY_ORDER = {"low": 0, "medium": 1, "high": 2, "critical": 3}

RELATIONSHIP_LABELS = {
    "disruption_root": "Disruption",
    "gate_assignment": "Gate assignment",
    "gate_conflict": "Gate conflict",
    "passenger_connection": "Passenger connection",
    "baggage_transfer": "Baggage transfer",
    "crew_duty": "Crew duty",
    "crew_rotation": "Crew rotation",
    "aircraft_assignment": "Aircraft assignment",
    "aircraft_rotation": "Aircraft rotation",
}

# Stable presentation/tie-break order; never rely on set or dict order.
RELATIONSHIP_ORDER = {
    name: index for index, name in enumerate(RELATIONSHIP_LABELS)
}


def clamp_depth(value):
    """Clamp any configured depth to a safe 1..HARD_MAX_DEPTH range."""
    try:
        depth = int(value)
    except (TypeError, ValueError):
        depth = DEFAULT_MAX_DEPTH
    return max(1, min(depth, HARD_MAX_DEPTH))


def clamp_nodes(value):
    try:
        nodes = int(value)
    except (TypeError, ValueError):
        nodes = DEFAULT_MAX_NODES
    return max(1, min(nodes, HARD_MAX_NODES))


def hhmm(value):
    return value.strftime("%H:%M") if value else "—"


def minutes_between(start, end):
    """Whole minutes from start to end; negative when end is earlier."""
    return int((end - start).total_seconds() // 60)


def occupancy_window(departure):
    """The same gate window the Gate Management Agent uses."""
    return (
        departure - timedelta(minutes=WINDOW_BEFORE_MINUTES),
        departure + timedelta(minutes=WINDOW_AFTER_MINUTES),
    )


def overlap_minutes(a_start, a_end, b_start, b_end):
    return max(0, int((min(a_end, b_end) - max(a_start, b_start)).total_seconds() // 60))


def connection_available_minutes(arrival, onward_departure):
    """Minutes a connecting passenger has between arrival and onward departure."""
    return minutes_between(arrival, onward_departure)


def connection_shortfall_minutes(arrival, onward_departure):
    """How many minutes short of the minimum connection time the itinerary is."""
    required = arrival + timedelta(minutes=MIN_CONNECTION_MINUTES)
    return max(0, minutes_between(onward_departure, required))


def baggage_remaining_minutes(scheduled_transfer, delay_minutes):
    return scheduled_transfer - max(0, int(delay_minutes))


def turnaround_slip_minutes(projected_arrival, scheduled_departure, min_turnaround):
    """Minutes the outbound departure must slip to protect the turnaround."""
    required = projected_arrival + timedelta(minutes=int(min_turnaround))
    return max(0, minutes_between(scheduled_departure, required))


def duty_hours(start, end):
    return round((end - start).total_seconds() / 3600, 2)


def severity_max(first, second):
    return first if SEVERITY_ORDER.get(first, 0) >= SEVERITY_ORDER.get(second, 0) else second


def gate_severity(overlap):
    if overlap >= 60:
        return "critical"
    if overlap >= 30:
        return "high"
    if overlap >= 15:
        return "medium"
    return "low"


def connection_severity(shortfall):
    return "high" if shortfall > 0 else "low"


def baggage_severity(remaining, impossible):
    if impossible:
        return "high"
    return "medium" if remaining < AT_RISK_THRESHOLD_MINUTES else "low"


def turnaround_severity(slip):
    if slip >= 45:
        return "high"
    if slip >= 20:
        return "medium"
    return "low"


def crew_severity(hours):
    if hours > DUTY_LIMIT_HOURS + 2:
        return "critical"
    if hours > DUTY_LIMIT_HOURS:
        return "high"
    return "low"


def gate_explanation(parent_label, other_label, gate_code, parent_window, other_window, overlap):
    return (
        f"{parent_label} now needs Gate {gate_code} from {hhmm(parent_window[0])} "
        f"to {hhmm(parent_window[1])}; {other_label} needs it from "
        f"{hhmm(other_window[0])} to {hhmm(other_window[1])}. The windows overlap "
        f"by {overlap} minutes."
    )


def connection_explanation(incoming_label, onward_label, count, arrival, departure):
    available = connection_available_minutes(arrival, departure)
    return (
        f"{count} passenger(s) connect from {incoming_label} to {onward_label} at "
        f"{hhmm(departure)}. {incoming_label} is estimated to arrive at "
        f"{hhmm(arrival)}, leaving {available} minutes against the "
        f"{MIN_CONNECTION_MINUTES}-minute minimum."
    )


def baggage_explanation(count, scheduled, delay, remaining, onward_label):
    return (
        f"{count} baggage transfer(s) to {onward_label} have {scheduled} minutes "
        f"scheduled. {delay} minutes of delay leaves {remaining} minutes against "
        f"the {AT_RISK_THRESHOLD_MINUTES}-minute threshold."
    )


def rotation_explanation(
    parent_label, tail, next_label, arrival, min_turnaround, projected_departure, slip
):
    return (
        f"{parent_label} is estimated to arrive at {hhmm(arrival)}. {tail} needs "
        f"{min_turnaround} minutes before {next_label}, so {next_label} is "
        f"projected to depart at {hhmm(projected_departure)} ({slip} minutes late)."
    )


def unavailable_rotation_explanation(parent_label, tail, next_label):
    return (
        f"{parent_label} is cancelled. {tail} cannot arrive to operate {next_label}, "
        "so the rotation is unavailable and a replacement airframe is required."
    )


def crew_rotation_explanation(crew_label, parent_label, next_label, arrival, departure):
    return (
        f"{crew_label} is scheduled on {next_label}, which departs at "
        f"{hhmm(departure)}, but {parent_label} is projected to arrive at "
        f"{hhmm(arrival)}. The {CREW_REPORT_BUFFER_MINUTES}-minute report buffer "
        "cannot be met."
    )

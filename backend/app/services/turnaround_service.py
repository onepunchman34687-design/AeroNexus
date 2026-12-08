"""Turnaround milestones for a departure.

A flight's turnaround is a short checklist of ground-handling tasks (cleaning,
catering, fuelling, baggage, boarding, pushback). Each task has an owner, a
target time and an actual completion. A blocked task, or a late completion, is
used to project a departure delay without silently changing the published
schedule.
"""

from datetime import datetime, timedelta

from app.models import TurnaroundTask
from app.services.clock import IST, now_ist

# (code, name, owner, minutes before STD, delay if blocked)
TASK_TEMPLATE = [
    ("cleaning", "Cabin cleaning", "Cabin Services", 45, 15),
    ("catering", "Catering loading", "Catering", 40, 15),
    ("fueling", "Refuelling", "Fuel Services", 35, 20),
    ("baggage", "Baggage loading", "Ramp", 30, 20),
    ("boarding", "Passenger boarding", "Gate Team", 25, 10),
    ("pushback", "Pushback and dispatch", "Ramp", 5, 5),
]

TASK_CODES = {item[0] for item in TASK_TEMPLATE}
TASK_STATUSES = ("pending", "in_progress", "completed", "blocked")


def _to_ist_naive(value: datetime) -> datetime:
    """Convert an offset-aware or naive datetime to naive IST wall-clock time.

    AeroNexus stores all datetimes naive in IST (UTC+05:30) matching the
    demo date 2025-08-15. Offset-aware timestamps from clients are converted
    to IST and the tzinfo is stripped so comparison with target times works.
    """
    if value is None:
        return None
    if value.tzinfo is not None:
        # Convert to IST then strip tzinfo.
        ist = value.astimezone(IST)
        return datetime(ist.year, ist.month, ist.day, ist.hour, ist.minute, ist.second)
    # Naive: assume it is already IST wall-clock.
    return value


def build_tasks(flight):
    """Create the checklist rows for a flight (not yet persisted)."""
    tasks = []
    for code, name, owner, before, impact in TASK_TEMPLATE:
        tasks.append(
            TurnaroundTask(
                flight_id=flight.id,
                task_code=code,
                task_name=name,
                owner=owner,
                target_time=flight.scheduled_departure - timedelta(minutes=before),
                status="pending",
                impact_minutes=impact,
            )
        )
    return tasks


def projected_delay_minutes(flight):
    """Worst observed milestone slip, in minutes, for the departure."""
    delay = 0
    now = now_ist()
    for task in flight.turnaround_tasks:
        if task.status == "blocked":
            delay = max(delay, task.impact_minutes)
        elif task.status == "completed" and task.actual_time:
            late = int(
                (task.actual_time - task.target_time).total_seconds() // 60
            )
            delay = max(delay, late)
        elif task.status in ("pending", "in_progress") and task.target_time:
            # An in-progress or pending task past its target time contributes to
            # the delay projection, capped at the milestone's modelled impact: a
            # task stalled for hours cannot cost more than the delay it causes.
            if now > task.target_time:
                late = int((now - task.target_time).total_seconds() // 60)
                delay = max(delay, min(late, task.impact_minutes))
    return max(0, delay)


def summarise(flight):
    """Turnaround state plus the projected departure for one flight."""
    tasks = sorted(flight.turnaround_tasks, key=lambda item: item.target_time)
    turnaround_delay = projected_delay_minutes(flight)
    # Combine with any delay already applied to the flight's estimate.
    flight_estimated = flight.estimated_departure or flight.scheduled_departure
    combined_delay = max(turnaround_delay,
                         int((flight_estimated - flight.scheduled_departure).total_seconds() // 60))
    delay = max(0, combined_delay)
    completed = sum(1 for task in tasks if task.status == "completed")
    blocked = sum(1 for task in tasks if task.status == "blocked")
    total = len(tasks)
    # Derive risk from the combined projection.
    if blocked:
        risk = "blocked"
    elif combined_delay > 0:
        risk = "at_risk"
    else:
        risk = "on_track"
    return {
        "flight_id": flight.id,
        "flight_number": flight.flight_number,
        "airline_code": flight.airline_code,
        "route": f"{flight.departure_airport} → {flight.arrival_airport}",
        "gate_code": flight.gate.gate_code if flight.gate else None,
        "aircraft_tail": flight.aircraft.tail_number if flight.aircraft else None,
        "scheduled_departure": flight.scheduled_departure.isoformat(),
        "estimated_departure": flight.estimated_departure.isoformat(),
        "projected_departure": max(
            flight.scheduled_departure + timedelta(minutes=turnaround_delay),
            flight_estimated,
        ).isoformat(),
        "projected_delay_minutes": delay,
        "total_tasks": total,
        "completed_tasks": completed,
        "blocked_tasks": blocked,
        "progress": round((completed / total) * 100) if total else 0,
        "risk": risk,
        "flight_status": flight.status,
        "tasks": [task.to_dict() for task in tasks],
    }


def parse_actual_time(value):
    """Parse an ISO timestamp from a request, or return None.

    Offset-aware timestamps are converted to naive IST wall-clock time so they
    can be safely compared with the naive target times stored in the database.
    """
    if not value:
        return None
    try:
        parsed = datetime.fromisoformat(str(value))
        return _to_ist_naive(parsed)
    except (TypeError, ValueError):
        return None


def apply_update(task, payload):
    """Apply a validated status change to a task. Returns an error message."""
    status = (payload.get("status") or "").strip().lower()
    if status not in TASK_STATUSES:
        return (
            f"Unknown turnaround status '{status}'. Use one of: "
            f"{', '.join(TASK_STATUSES)}."
        )

    if status == "blocked":
        blocker = (payload.get("blocker") or "").strip()
        if len(blocker) < 3:
            return "A blocker reason of at least 3 characters is required."
        task.status = "blocked"
        task.blocker = blocker[:200]
        task.actual_time = None
        return None

    if status == "completed":
        actual = parse_actual_time(payload.get("actual_time"))
        if payload.get("actual_time") and actual is None:
            return "actual_time must be an ISO timestamp."
        task.status = "completed"
        # No timestamp supplied means "completed on plan" in this simulation.
        task.actual_time = actual or task.target_time
        task.blocker = None
        return None

    task.status = status
    task.actual_time = None
    task.blocker = None
    return None

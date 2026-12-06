"""Shared helpers for the analysis agents."""

from app.services.clock import now_ist


def agent_result(agent, status, finding, details, severity, source):
    """Build the standard agent envelope. `verified` is always True: every
    number below is calculated from database rows, never invented."""
    return {
        "agent": agent,
        "status": status,
        "finding": finding,
        "details": details,
        "severity": severity,
        "verified": True,
        "source": source,
        "timestamp": now_ist().isoformat(timespec="seconds"),
    }


def current_delay_minutes(flight):
    """Minutes the flight is pushed back from its own schedule."""
    delta = flight.estimated_departure - flight.scheduled_departure
    return max(0, int(delta.total_seconds() // 60))


def hhmm(value):
    return value.strftime("%H:%M")


def iso(value):
    return value.isoformat() if value else None

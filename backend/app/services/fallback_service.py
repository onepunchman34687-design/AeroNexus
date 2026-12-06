"""Deterministic recovery planner, used when Groq is unavailable.

Every action is derived from a finding the analysis agents already persisted.
Counts, gates, windows, remaining transfer time and crew references are read out
of the agent details - nothing is invented, and no sample plan is copied.
"""

from app.agents.base import hhmm

SEVERITY_ORDER = {"critical": 0, "high": 1, "medium": 2, "low": 3}


def _add(candidates, findings_index, agent, description, reason, department):
    finding = findings_index.get(agent)
    if finding is None:
        return
    candidates.append(
        {
            "severity": finding.get("severity") or "low",
            "slot": len(candidates),
            "action_description": description,
            "reason": reason,
            "department": department,
        }
    )


def _window_start(details):
    window = details.get("disrupted_flight_window") or ""
    return window.split(" — ")[0].strip() or "the revised departure"


def _gate_action(flight, details, candidates, index):
    conflict = details.get("conflicting_flight")
    if not conflict:
        return
    current = details.get("current_gate")
    alternative = details.get("suggested_alternative")
    start = _window_start(details)
    overlap = details.get("overlap_minutes")

    if alternative:
        description = (
            f"Move {flight.flight_number} from Gate {current} to Gate {alternative} "
            f"before {start}, so its occupancy window no longer overlaps "
            f"{conflict}'s."
        )
    else:
        description = (
            f"Resolve the Gate {current} overlap between {flight.flight_number} and "
            f"{conflict} before {start}; no free gate was identified, so an "
            "alternative stand has to be coordinated manually."
        )
    _add(
        candidates,
        index,
        "Gate Management Agent",
        description,
        f"Gate Management reported {overlap} minutes of overlap with {conflict}.",
        "Gate Operations",
    )


def _passenger_action(flight, details, candidates, index):
    at_risk = details.get("connecting_at_risk") or 0
    if not at_risk:
        return
    onward = ", ".join(details.get("at_risk_connecting_flights") or []) or "the onward flights"
    minimum = details.get("minimum_connection_minutes")
    _add(
        candidates,
        index,
        "Passenger Impact Agent",
        (
            f"Re-accommodate the {at_risk} connecting passengers from "
            f"{flight.flight_number} onto later {onward} departures; the current "
            f"booking no longer meets the {minimum}-minute minimum connection window."
        ),
        f"Passenger Impact flagged {at_risk} of "
        f"{details.get('identified_in_sample')} identified passengers as at risk.",
        "Passenger Services",
    )


def _baggage_action(flight, details, candidates, index):
    at_risk = details.get("at_risk_count") or 0
    if not at_risk:
        return
    impossible = details.get("impossible_count") or 0
    onward = details.get("affected_connecting_flight") or "the onward flight"
    description = (
        f"Expedite the {at_risk} baggage transfers from {flight.flight_number} to "
        f"{onward}; only {details.get('minimum_remaining_time_minutes')} minutes "
        f"remain against the {details.get('threshold_minutes')}-minute threshold."
    )
    if impossible:
        description += (
            f" Flag the {impossible} transfer(s) that cannot be made for reflighting; "
            "none is treated as lost."
        )
    _add(
        candidates,
        index,
        "Baggage Management Agent",
        description,
        f"Baggage Management flagged {at_risk} transfers at risk "
        f"({impossible} impossible).",
        "Baggage Handling",
    )


def _crew_action(details, candidates, index):
    conflicts = details.get("affected_crew") or []
    if not conflicts:
        return
    references = ", ".join(
        item.get("crew_reference", "?") for item in conflicts
    )
    hours = max(item.get("total_duty_hours") or 0 for item in conflicts)
    limit = conflicts[0].get("limit_hours") or 12
    _add(
        candidates,
        index,
        "Crew Management Agent",
        (
            f"Replace or extend the duty for {references} "
            f"(projected {hours:g} h against the {limit:g} h limit) with reserve "
            "crew before the flight departs."
        ),
        f"Crew Management projected {len(conflicts)} duty-limit breach(es).",
        "Crew Control",
    )


def _flight_action(flight, disruption, candidates, index):
    if disruption.disruption_type == "cancellation":
        description = (
            f"Publish the cancellation of {flight.flight_number} and release its "
            "gate and departure slot for reassignment."
        )
    else:
        description = (
            f"Confirm the revised departure slot for {flight.flight_number} at "
            f"{hhmm(flight.estimated_departure)} and publish the new time to the "
            "operation."
        )
    _add(
        candidates,
        index,
        "Flight Monitoring Agent",
        description,
        "Flight Monitoring reported the revised schedule for this flight.",
        "Operations Control",
    )


def build_plan(flight, disruption, findings):
    """Return {"summary", "actions"} built only from the persisted findings."""
    index = {finding["agent_type"]: finding for finding in findings}
    details = {
        agent: index[agent].get("details") or {}
        for agent in index
    }

    candidates = []
    _gate_action(flight, details.get("Gate Management Agent", {}), candidates, index)
    _passenger_action(
        flight, details.get("Passenger Impact Agent", {}), candidates, index
    )
    _baggage_action(
        flight, details.get("Baggage Management Agent", {}), candidates, index
    )
    _crew_action(details.get("Crew Management Agent", {}), candidates, index)
    _flight_action(flight, disruption, candidates, index)

    if not candidates:
        return {
            "summary": (
                f"Deterministic fallback plan for {flight.flight_number}: every "
                "analysis agent reported NORMAL, so no intervention is required. "
                "Keep the flight under observation."
            ),
            "actions": [
                {
                    "action_description": (
                        f"Continue monitoring {flight.flight_number}; no agent flagged "
                        "an impact that needs intervention."
                    ),
                    "reason": "All five analysis agents returned NORMAL.",
                    "department": "Operations Control",
                    "priority": 1,
                }
            ],
        }

    ordered = sorted(
        candidates,
        key=lambda item: (SEVERITY_ORDER.get(item["severity"], 9), item["slot"]),
    )
    actions = [
        {
            "action_description": item["action_description"],
            "reason": item["reason"],
            "department": item["department"],
            "priority": priority,
        }
        for priority, item in enumerate(ordered, start=1)
    ]

    delay_note = (
        "cancelled"
        if disruption.disruption_type == "cancellation"
        else f"{max(0, int((flight.estimated_departure - flight.scheduled_departure).total_seconds() // 60))} minutes behind schedule"
    )
    departments = len({action["department"] for action in actions})
    summary = (
        f"Deterministic fallback plan for {flight.flight_number} "
        f"({flight.departure_airport} → {flight.arrival_airport}), {delay_note}: "
        f"{len(actions)} prioritized actions across {departments} departments, built "
        f"only from the {len(findings)} recorded agent findings."
    )
    return {"summary": summary, "actions": actions}

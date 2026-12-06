"""Run the analysis agents for a disruption and persist their findings.

Re-running is safe: the previous impacts for that disruption are replaced, so a
second analysis never duplicates rows or double-counts findings.
"""

import json

from app.agents import (
    baggage_agent,
    crew_agent,
    flight_agent,
    gate_agent,
    passenger_agent,
)
from app.agents.base import current_delay_minutes
from app.models import ActivityLog, DisruptionImpact, db

# Execution order required by Section 9 of the specification.
ANALYSIS_AGENTS = (
    flight_agent,
    passenger_agent,
    gate_agent,
    baggage_agent,
    crew_agent,
)

SEVERITY_TO_EVENT_LEVEL = {
    "low": "info",
    "medium": "warning",
    "high": "warning",
    "critical": "critical",
}


def affected_entity(agent_name, flight):
    """What each agent's finding is about, for disruption_impacts."""
    if agent_name == "Flight Monitoring Agent":
        return "flight", flight.id
    if agent_name == "Gate Management Agent":
        return "gate", flight.gate_id
    if agent_name == "Passenger Impact Agent":
        return "passenger", None
    if agent_name == "Baggage Management Agent":
        return "baggage_transfer", None
    if agent_name == "Crew Management Agent":
        return "crew", None
    return None, None


def run_analysis(disruption):
    """Run the five agents in order, persist impacts + activity, return results."""
    flight = disruption.flight
    if flight is None:
        raise ValueError("Disruption is not linked to a flight.")

    delay_minutes = current_delay_minutes(flight)
    results = [
        module.analyze(flight, disruption, delay_minutes)
        for module in ANALYSIS_AGENTS
    ]

    DisruptionImpact.query.filter_by(disruption_id=disruption.id).delete(
        synchronize_session=False
    )

    for result in results:
        entity_type, entity_id = affected_entity(result["agent"], flight)
        db.session.add(
            DisruptionImpact(
                disruption_id=disruption.id,
                agent_type=result["agent"],
                affected_entity_type=entity_type,
                affected_entity_id=entity_id,
                impact_description=result["finding"],
                severity=result["severity"],
                verified=result["verified"],
                details_json=json.dumps(
                    {
                        "agent": result["agent"],
                        "status": result["status"],
                        "details": result["details"],
                        "source": result["source"],
                        "timestamp": result["timestamp"],
                    }
                ),
            )
        )
        db.session.add(
            ActivityLog(
                event_type="agent_analysis",
                event_description=f"{result['agent']}: {result['finding']}",
                source_agent=result["agent"],
                severity=SEVERITY_TO_EVENT_LEVEL.get(result["severity"], "info"),
            )
        )

    db.session.commit()
    return results

"""Agent 5 - Crew Management Agent (Section 8, Agent 5).

A delay extends duty_end; anything above 12 duty hours is a conflict.
"""

from datetime import timedelta

from app.agents.base import agent_result, iso
from app.models import CrewAssignment

DUTY_LIMIT_HOURS = 12


def count_overlapping_assignments(assignment, recalculated_end):
    others = CrewAssignment.query.filter(
        CrewAssignment.crew_id == assignment.crew_id,
        CrewAssignment.flight_id != assignment.flight_id,
        CrewAssignment.assignment_status == "active",
    ).all()
    return sum(
        1
        for other in others
        if other.duty_start < recalculated_end and other.duty_end > assignment.duty_start
    )


def analyze(flight, disruption, delay_minutes):
    assignments = list(flight.crew_assignments)

    if not assignments:
        return agent_result(
            "Crew Management Agent",
            "NORMAL",
            f"No crew assignments recorded for {flight.flight_number}",
            {
                "total_crew_assigned": 0,
                "duty_conflicts": 0,
                "affected_crew": [],
                "overlapping_assignments": 0,
                "unavailable_crew": [],
            },
            "low",
            "crew_assignments table + crew table",
        )

    affected = []
    overlapping = 0
    unavailable = [
        assignment.crew.crew_reference
        for assignment in assignments
        if assignment.crew.availability_status != "available"
    ]

    for assignment in assignments:
        recalculated_end = assignment.duty_end + timedelta(minutes=delay_minutes)
        total_hours = (
            recalculated_end - assignment.duty_start
        ).total_seconds() / 3600
        overlapping += count_overlapping_assignments(assignment, recalculated_end)

        if total_hours > DUTY_LIMIT_HOURS:
            affected.append(
                {
                    "crew_reference": assignment.crew.crew_reference,
                    "name": assignment.crew.crew_name,
                    "duty_start": iso(assignment.duty_start),
                    "original_duty_end": iso(assignment.duty_end),
                    "recalculated_duty_end": iso(recalculated_end),
                    "total_duty_hours": round(total_hours, 2),
                    "limit_hours": DUTY_LIMIT_HOURS,
                }
            )

    details = {
        "total_crew_assigned": len(assignments),
        "duty_conflicts": len(affected),
        "affected_crew": affected,
        "overlapping_assignments": overlapping,
        "unavailable_crew": unavailable,
    }

    if affected:
        finding = (
            f"{len(affected)} crew members will exceed {DUTY_LIMIT_HOURS}-hour "
            f"duty limit after delay"
        )
        status, severity = "WARNING", "high"
    else:
        finding = f"No duty limit conflicts for {flight.flight_number}'s crew"
        status, severity = "NORMAL", "low"

    return agent_result(
        "Crew Management Agent",
        status,
        finding,
        details,
        severity,
        "crew_assignments table + crew table",
    )

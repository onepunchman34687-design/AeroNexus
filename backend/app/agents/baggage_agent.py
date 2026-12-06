"""Agent 4 - Baggage Management Agent (Section 8, Agent 4).

Never claims a bag is lost: a transfer is "at risk" or "impossible".
"""

from app.agents.base import agent_result
from app.models import BaggageTransfer

AT_RISK_THRESHOLD_MINUTES = 30


def analyze(flight, disruption, delay_minutes):
    transfers = BaggageTransfer.query.filter_by(incoming_flight_id=flight.id).all()

    if not transfers:
        return agent_result(
            "Baggage Management Agent",
            "NORMAL",
            f"No baggage transfers recorded for {flight.flight_number}",
            {
                "total_transfers_checked": 0,
                "at_risk_count": 0,
                "impossible_count": 0,
                "minimum_remaining_time_minutes": None,
                "threshold_minutes": AT_RISK_THRESHOLD_MINUTES,
                "affected_connecting_flight": None,
                "note": "No transfer may fail - nothing to move for this flight.",
            },
            "low",
            "baggage_transfers table",
        )

    connecting_flight = transfers[0].connecting_flight
    connecting_number = (
        connecting_flight.flight_number if connecting_flight else None
    )
    cancelled = disruption.disruption_type == "cancellation"

    if cancelled:
        remaining_minutes = 0
        at_risk_count = len(transfers)
        impossible_count = len(transfers)
        status, severity = "CRITICAL", "high"
        finding = (
            f"All {len(transfers)} baggage transfers cannot be made: "
            f"{flight.flight_number} is cancelled"
        )
        note = "Transfer cannot be made - not confirmed lost."
    else:
        remaining = [
            transfer.scheduled_transfer_time - delay_minutes
            for transfer in transfers
        ]
        remaining_minutes = min(remaining)
        at_risk_count = sum(
            1 for value in remaining if value < AT_RISK_THRESHOLD_MINUTES
        )
        impossible_count = sum(1 for value in remaining if value <= 0)
        status = "WARNING" if at_risk_count else "NORMAL"
        severity = "high" if impossible_count else ("medium" if at_risk_count else "low")
        finding = (
            f"{at_risk_count} baggage transfers at risk — insufficient transfer time"
            if at_risk_count
            else f"No baggage transfers at risk for {flight.flight_number}"
        )
        note = "Transfer may fail — not confirmed lost."

    details = {
        "total_transfers_checked": len(transfers),
        "at_risk_count": at_risk_count,
        "impossible_count": impossible_count,
        "minimum_remaining_time_minutes": remaining_minutes,
        "threshold_minutes": AT_RISK_THRESHOLD_MINUTES,
        "affected_connecting_flight": connecting_number,
        "note": note,
    }

    return agent_result(
        "Baggage Management Agent",
        status,
        finding,
        details,
        severity,
        "baggage_transfers table",
    )

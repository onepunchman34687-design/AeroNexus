"""Recovery Planning Agent: Groq first, deterministic fallback, always persisted.

A re-run replaces the disruption's previous plan and its simulated notifications
instead of stacking duplicates, while the activity log keeps one audit entry per
generation.
"""

from app.models import (
    ActivityLog,
    NotificationLog,
    RecoveryAction,
    RecoveryPlan,
    db,
)
from app.services import fallback_service, llm_service

RECOVERY_AGENT = "Recovery Planning Agent"
MAX_MESSAGE_ACTIONS = 3


def latest_plan(disruption):
    if not disruption.recovery_plans:
        return None
    return max(disruption.recovery_plans, key=lambda plan: plan.id)


def _notification_message(department, actions):
    parts = [
        f"P{action.priority}: {action.action_description}"
        for action in actions[:MAX_MESSAGE_ACTIONS]
    ]
    remaining = len(actions) - len(parts)
    if remaining > 0:
        parts.append(f"and {remaining} more action(s)")
    return f"[SIMULATED] {department}: " + " ".join(parts)


def generate_recovery_plan(disruption):
    """Build, save and return (plan, agent envelope) for one disruption."""
    flight = disruption.flight
    if flight is None:
        raise ValueError("Disruption is not linked to a flight.")

    findings = [impact.to_dict() for impact in disruption.impacts]
    if not findings:
        raise ValueError(
            "Run the five analysis agents before generating a recovery plan."
        )

    generated = llm_service.call_groq(flight, disruption, findings)
    if generated is not None:
        plan_data = generated
        method = "groq_llm"
        model = generated.get("model")
    else:
        plan_data = fallback_service.build_plan(flight, disruption, findings)
        method = "deterministic_fallback"
        model = None

    # Replace, never duplicate: the previous plan cascades to its actions.
    for previous in list(disruption.recovery_plans):
        db.session.delete(previous)
    NotificationLog.query.filter_by(disruption_id=disruption.id).delete(
        synchronize_session=False
    )
    db.session.flush()

    plan = RecoveryPlan(
        disruption_id=disruption.id,
        summary=plan_data["summary"],
        generation_method=method,
        status="generated",
    )
    db.session.add(plan)

    actions = []
    for position, item in enumerate(plan_data["actions"], start=1):
        action = RecoveryAction(
            plan=plan,
            action_description=item["action_description"],
            # The LLM returns actions most-urgent-first without priorities; the
            # fallback already numbers them. Either way, persist 1..n in order.
            priority=item.get("priority") or position,
            reason=item.get("reason"),
            department=item.get("department"),
            execution_status="recommended",
        )
        db.session.add(action)
        actions.append(action)
    actions.sort(key=lambda action: action.priority)

    grouped = {}
    for action in actions:
        grouped.setdefault(action.department or "Operations Control", []).append(action)

    notifications = []
    for department, department_actions in grouped.items():
        notification = NotificationLog(
            disruption_id=disruption.id,
            recipient_department=department,
            message=_notification_message(department, department_actions),
            delivery_status="simulated",
        )
        db.session.add(notification)
        notifications.append(notification)

    has_critical = any(
        finding.get("severity") == "critical" for finding in findings
    )
    db.session.add(
        ActivityLog(
            event_type="recovery_plan",
            event_description=(
                f"Recovery plan generated for {flight.flight_number} via {method}: "
                f"{len(actions)} actions, {len(notifications)} [SIMULATED] "
                "notifications."
            ),
            source_agent=RECOVERY_AGENT,
            severity="warning" if has_critical else "info",
        )
    )

    db.session.commit()

    envelope = {
        "agent": RECOVERY_AGENT,
        "status": "GENERATED",
        "finding": plan.summary,
        "details": {
            "generation_method": method,
            "model": model,
            "actions": len(actions),
            "notifications": len(notifications),
            "departments": sorted(grouped),
        },
        # The fallback is arithmetic over stored rows; LLM prose is not verified.
        "verified": method == "deterministic_fallback",
        "source": (
            f"Groq ({model})" if method == "groq_llm" else "recovery_actions table"
        ),
        "timestamp": plan.created_at.isoformat(timespec="seconds"),
        "note": "[SIMULATED] No real notification was sent.",
    }
    return plan, envelope

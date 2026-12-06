"""Groq access for the Recovery Planning Agent.

Exactly one optional call. Every failure - no key, rejected key, unknown model,
timeout, network error, malformed reply - returns None so the deterministic
planner takes over. Nothing in this module may raise into an API route, and the
API key never appears in a response or a log line.
"""

import json
import logging
import os

from groq import Groq

DEFAULT_MODEL = "llama-3.3-70b-versatile"
REQUEST_TIMEOUT_SECONDS = 15
MAX_ACTIONS = 5
MAX_SUMMARY_CHARS = 1500
MAX_FIELD_CHARS = 500

logger = logging.getLogger(__name__)

SYSTEM_PROMPT = (
    "You are the Recovery Planning Agent in an airport disruption demo. "
    "Use only the facts given in the user message: never invent counts, times, "
    "gates, flight numbers or crew references. Reply with JSON only, shaped as "
    '{"summary": string, "actions": [{"action_description": string, '
    '"reason": string, "department": string}]}. '
    "Give 3 to 5 actions, most urgent first. The summary must be one or two "
    "sentences. Each reason must cite the agent finding it addresses. "
    "Departments must be one of: Operations Control, Passenger Services, "
    "Gate Operations, Baggage Handling, Crew Control."
)


def api_key():
    return os.getenv("GROQ_API_KEY", "").strip()


def model_name():
    return os.getenv("GROQ_MODEL", "").strip() or DEFAULT_MODEL


def is_configured():
    return bool(api_key())


def build_findings_brief(findings):
    """Compact, bounded view of the persisted agent envelopes for the prompt.

    Returns a list, not a truncated JSON string: slicing JSON text would leave
    invalid JSON and turn every call into a silent fallback.
    """
    return [
        {
            "agent": finding.get("agent_type"),
            "status": finding.get("status"),
            "severity": finding.get("severity"),
            "finding": str(finding.get("impact_description") or "")[
                :MAX_FIELD_CHARS
            ],
            "details": finding.get("details") or {},
        }
        for finding in findings
    ]


def build_prompt(flight, disruption, findings):
    delay_minutes = max(
        0,
        int(
            (flight.estimated_departure - flight.scheduled_departure).total_seconds()
            // 60
        ),
    )
    context = {
        "flight": {
            "flight_number": flight.flight_number,
            "route": f"{flight.departure_airport} → {flight.arrival_airport}",
            "scheduled_departure": flight.scheduled_departure.strftime("%H:%M"),
            "estimated_departure": flight.estimated_departure.strftime("%H:%M"),
            "estimated_arrival": flight.estimated_arrival.strftime("%H:%M"),
            "gate": flight.gate.gate_code if flight.gate else None,
            "delay_minutes": delay_minutes,
            "passenger_count_estimated": flight.passenger_count,
        },
        "disruption": {
            "type": disruption.disruption_type,
            "severity": disruption.severity,
            "description": disruption.description,
        },
        "agent_findings": build_findings_brief(findings),
    }
    return json.dumps(context, ensure_ascii=False)


def parse_plan(raw_text):
    """Turn a Groq reply into our plan shape, or None if it is unusable."""
    try:
        payload = json.loads(raw_text)
    except (TypeError, ValueError):
        return None
    if not isinstance(payload, dict):
        return None

    summary = str(payload.get("summary") or "").strip()
    raw_actions = payload.get("actions")
    if not summary or not isinstance(raw_actions, list):
        return None

    actions = []
    for item in raw_actions:
        if not isinstance(item, dict):
            continue
        description = str(item.get("action_description") or "").strip()
        if not description:
            continue
        actions.append(
            {
                "action_description": description[:MAX_FIELD_CHARS],
                "reason": str(item.get("reason") or "").strip()[:MAX_FIELD_CHARS]
                or None,
                "department": str(item.get("department") or "").strip()[:100]
                or "Operations Control",
            }
        )
        if len(actions) == MAX_ACTIONS:
            break

    if not actions:
        return None

    return {"summary": summary[:MAX_SUMMARY_CHARS], "actions": actions}


def call_groq(flight, disruption, findings):
    """Ask the configured Groq model for a plan. Returns None on any failure."""
    key = api_key()
    if not key:
        return None

    model = model_name()
    try:
        client = Groq(
            api_key=key, timeout=REQUEST_TIMEOUT_SECONDS, max_retries=0
        )
        completion = client.chat.completions.create(
            model=model,
            temperature=0.2,
            max_tokens=900,
            response_format={"type": "json_object"},
            messages=[
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": build_prompt(flight, disruption, findings)},
            ],
        )
        raw = completion.choices[0].message.content
    except Exception as error:  # noqa: BLE001 - every failure means fallback
        logger.warning(
            "Groq recovery plan unavailable (%s): %s",
            type(error).__name__,
            str(error)[:200],
        )
        return None

    plan = parse_plan(raw)
    if plan is None:
        logger.warning("Groq reply was not a usable recovery plan; using fallback.")
        return None

    plan["model"] = model
    logger.info("Recovery plan generated by Groq model %s", model)
    return plan

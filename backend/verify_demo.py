"""End-to-end acceptance run for the whole AeroNexus demo.

Run against a live backend:  cd backend && ./venv/Scripts/python.exe verify_demo.py
It exercises every phase, checks the Groq failure/stub paths in-process, then
resets the database to the 2025-08-15 baseline so the demo starts clean.
"""

import json
import os
import sys
import urllib.error
import urllib.request
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

BASE = "http://127.0.0.1:5000"
PASS, FAIL = [], []


def check(label, condition, detail=""):
    (PASS if condition else FAIL).append(label)
    print(("PASS  " if condition else "FAIL  ") + label + (f"  -> {detail}" if detail else ""))


def call(method, path, body=None):
    data = None if body is None else json.dumps(body).encode()
    req = urllib.request.Request(
        BASE + path, data=data, method=method,
        headers={"Content-Type": "application/json"},
    )
    try:
        with urllib.request.urlopen(req, timeout=30) as response:
            return response.status, json.loads(response.read() or b"{}")
    except urllib.error.HTTPError as error:
        return error.code, json.loads(error.read() or b"{}")


# ---------------------------------------------------------------- Phase 1-2
status, _ = call("GET", "/api/health")
check("health 200", status == 200, str(status))

status, dash = call("GET", "/api/dashboard/stats")
check("dashboard 200", status == 200)
check("baseline 12 flights", dash["data"]["flights"] == 12, str(dash["data"]["flights"]))
check("baseline 3 airports", dash["data"]["airports"] == 3)
check("baseline 0 disruptions", dash["data"]["disruptions_total"] == 0,
      str(dash["data"]["disruptions_total"]))

status, flights = call("GET", "/api/flights?search=AI101")
check("flight search AI101", flights["total"] == 1)
check("AI101 gate B4", flights["data"][0]["gate_code"] == "B4", flights["data"][0]["gate_code"])
ai101 = flights["data"][0]
check("AI101 departs 10:00", ai101["scheduled_departure"].endswith("10:00:00"))
check("AI101 150 estimated passengers", ai101["passenger_count"] == 150)

status, bad = call("GET", "/api/flights?status=nonsense")
check("invalid status -> 400", status == 400, bad.get("code"))

# ---------------------------------------------------------------- Phase 3
status, delayed = call("POST", "/api/disruptions/delay",
                       {"flight_id": 1, "delay_minutes": 45})
check("delay AI101 +45", status == 201, delayed.get("message", status))
did = delayed["data"]["disruption"]["id"]
check("delay reported as simulated", delayed["data"]["is_simulated"] is True)
check("estimated departure 10:45",
      delayed["data"]["flight"]["estimated_departure"].endswith("10:45:00"),
      delayed["data"]["flight"]["estimated_departure"])

status, before = call("GET", f"/api/disruptions/{did}")
check("detail before analysis: no impacts", before["data"]["impacts"] == [])
check("detail before analysis: no plan", before["data"]["recovery_plan"] is None)
check("detail before analysis: not analyzed", before["data"]["analysis"]["analyzed"] is False)

status, payload = call("POST", f"/api/agents/recovery/{did}")
check("recovery before analysis -> 400", status == 400, payload.get("code"))
check("  code ANALYSIS_REQUIRED", payload.get("code") == "ANALYSIS_REQUIRED")

status, payload = call("POST", f"/api/agents/run/{did}")
check("run 5 agents", status == 200 and len(payload["data"]["agents"]) == 5,
      payload.get("message", status))
agents = {a["agent"]: a for a in payload["data"]["agents"]}
check("gate agent CRITICAL", agents["Gate Management Agent"]["status"] == "CRITICAL")
check("passenger agent 5 at risk",
      agents["Passenger Impact Agent"]["details"]["connecting_at_risk"] == 5)
check("baggage 5 at risk / 0 impossible",
      agents["Baggage Management Agent"]["details"]["at_risk_count"] == 5
      and agents["Baggage Management Agent"]["details"]["impossible_count"] == 0)
check("crew 2 duty conflicts",
      agents["Crew Management Agent"]["details"]["duty_conflicts"] == 2)
check("agent timestamps on demo date",
      all(a["timestamp"].startswith("2025-08-15") for a in agents.values()))

# ---------------------------------------------------------------- Phase 4
status, payload = call("POST", f"/api/agents/recovery/{did}")
check("recovery 200", status == 200, payload.get("message", status))
plan = payload["data"]["recovery_plan"]
envelope = payload["data"]["recovery_agent"]
check("fallback method (no key)",
      plan["generation_method"] == "deterministic_fallback",
      plan["generation_method"])
check("5 prioritized actions", len(plan["actions"]) == 5)
check("priorities 1..n", [a["priority"] for a in plan["actions"]] == [1, 2, 3, 4, 5])
check("urgency order", [a["department"] for a in plan["actions"]] == [
    "Gate Operations", "Passenger Services", "Crew Control",
    "Baggage Handling", "Operations Control"],
    str([a["department"] for a in plan["actions"]]))
check("every action cites a finding",
      all(a["reason"] and a["action_description"] for a in plan["actions"]))
check("envelope GENERATED", envelope["status"] == "GENERATED")
check("fallback marked verified", envelope["verified"] is True)
check("envelope note simulated", "[SIMULATED]" in envelope["note"])

status, detail = call("GET", f"/api/disruptions/{did}")
check("GET plan 200", call("GET", f"/api/recovery-plans/{did}")[0] == 200)
check("detail carries the plan", detail["data"]["recovery_plan"]["id"] == plan["id"])
notifications = detail["data"]["notifications"]
check("5 notifications", len(notifications) == 5)
check("all simulated", all(n["delivery_status"] == "simulated" for n in notifications))
check("all labelled [SIMULATED]",
      all(n["message"].startswith("[SIMULATED] ") for n in notifications))
check("notifications on demo date",
      all(n["created_at"].startswith("2025-08-15") for n in notifications))
check("5 departments notified",
      len({n["recipient_department"] for n in notifications}) == 5)

status, again = call("POST", f"/api/agents/recovery/{did}")
check("re-run 200", status == 200, again.get("message", status))
status, detail2 = call("GET", f"/api/disruptions/{did}")
check("re-run keeps exactly 5 notifications",
      len(detail2["data"]["notifications"]) == 5)

# ------------------------------------------------------- Phase 4 LLM paths
os.environ.pop("GROQ_API_KEY", None)
from app import create_app  # noqa: E402
from app.models import (  # noqa: E402
    ActivityLog,
    Disruption,
    NotificationLog,
    RecoveryPlan,
    db,
)
from app.services import llm_service, recovery_service  # noqa: E402

app = create_app()

with app.app_context():
    disruption = db.session.get(Disruption, did)
    findings = [impact.to_dict() for impact in disruption.impacts]

    check("exactly one plan after re-run",
          RecoveryPlan.query.filter_by(disruption_id=did).count() == 1)
    check("exactly 5 notifications after re-run",
          NotificationLog.query.filter_by(disruption_id=did).count() == 5)
    check("activity logs every generation",
          ActivityLog.query.filter_by(event_type="recovery_plan").count() >= 2)

    check("no key -> call_groq None",
          llm_service.call_groq(disruption.flight, disruption, findings) is None)
    check("is_configured false without key", llm_service.is_configured() is False)

    os.environ["GROQ_API_KEY"] = "test-key-not-real"

    def failing_client(*args, **kwargs):
        raise RuntimeError("simulated network failure")

    with mock.patch.object(llm_service, "Groq", failing_client):
        check("failing Groq -> None",
              llm_service.call_groq(disruption.flight, disruption, findings) is None)

    class FakeMessage:
        content = json.dumps({
            "summary": "Stubbed Groq summary for the demo.",
            "actions": [
                {"action_description": "Swap to B5 before 10:30.",
                 "reason": "Gate overlap with AI102.", "department": "Gate Operations"},
                {"action_description": "Rebook the 5 at-risk passengers.",
                 "reason": "Connection below minimum.", "department": "Passenger Services"},
            ],
        })

    class FakeCompletions:
        def create(self, **kwargs):
            assert kwargs["response_format"] == {"type": "json_object"}
            return type("C", (), {"choices": [
                type("Ch", (), {"message": FakeMessage()})()]})()

    class FakeClient:
        def __init__(self, **kwargs):
            assert kwargs["max_retries"] == 0
            self.chat = type("Chat", (), {"completions": FakeCompletions()})()

    with mock.patch.object(llm_service, "Groq", FakeClient):
        generated = llm_service.call_groq(disruption.flight, disruption, findings)
    check("valid Groq reply parsed",
          generated is not None and len(generated["actions"]) == 2)
    check("model recorded", bool(generated and generated.get("model")))

    bad = type("Bad", (), {"choices": [type("C", (), {"message": type(
        "M", (), {"content": "not json"})()})()]})()
    with mock.patch.object(llm_service, "Groq", lambda **k: type(
            "Cl", (), {"chat": type("Ch", (), {"completions": type(
                "Co", (), {"create": lambda self, **kw: bad})()})()})()):
        check("malformed reply -> None",
              llm_service.call_groq(disruption.flight, disruption, findings) is None)

    with mock.patch.object(llm_service, "Groq", FakeClient):
        plan3, envelope3 = recovery_service.generate_recovery_plan(disruption)
    check("stubbed Groq saved as groq_llm",
          plan3.generation_method == "groq_llm", plan3.generation_method)
    check("Groq prose not marked verified", envelope3["verified"] is False)
    check("Groq actions persisted", len(plan3.actions) == 2)

    os.environ.pop("GROQ_API_KEY", None)
    plan4, _ = recovery_service.generate_recovery_plan(disruption)
    check("back to fallback after key removal",
          plan4.generation_method == "deterministic_fallback")

# ---------------------------------------- Phase V2.3 cascading impact engine
status, missing = call("GET", f"/api/cascade/{did}")
check("cascade before trace -> 404", status == 404, missing.get("code"))
check("  code CASCADE_NOT_FOUND", missing.get("code") == "CASCADE_NOT_FOUND")

status, flights_before_cascade = call("GET", "/api/flights?limit=20")
flights_snapshot = {
    f["flight_number"]: (f["scheduled_departure"], f["estimated_departure"],
                         f["estimated_arrival"], f["status"], f["gate_code"],
                         f["aircraft_tail"])
    for f in flights_before_cascade["data"]
}

status, traced = call("POST", f"/api/agents/cascade/{did}")
check("cascade trace 200", status == 200, traced.get("message", status))
cascade = traced["data"]
stats = cascade["stats"]
check("cascade root is AI101",
      cascade["impacts"][0]["entity_key"] == "flight:1"
      and cascade["impacts"][0]["depth"] == 0)
check("cascade 9 merged nodes", stats["nodes"] == 9, str(stats["nodes"]))
check("cascade 5 direct impacts", stats["direct"] == 5, str(stats["direct"]))
check("cascade 3 indirect impacts", stats["indirect"] == 3, str(stats["indirect"]))
check("cascade depth 2", stats["max_depth_reached"] == 2,
      str(stats["max_depth_reached"]))
check("cascade not truncated", stats["truncated"] is False)
check("cascade finds no pre-existing condition", stats["pre_existing"] == 0)
check("cascade engine version", cascade["engine_version"] == "cascade-1.0")
check("cascade root delay 45", cascade["root_delay_minutes"] == 45,
      str(cascade["root_delay_minutes"]))
check("cascade snapshot not stale", cascade["stale"] is False)

impacts = {impact["entity_key"]: impact for impact in cascade["impacts"]}
check("no duplicate cascade entity",
      len(impacts) == len(cascade["impacts"]))
check("gate B4 direct at depth 1",
      impacts["gate:4"]["kind"] == "direct"
      and impacts["gate:4"]["depth"] == 1)
check("aircraft assignment indirect",
      impacts["aircraft:1"]["kind"] == "indirect"
      and impacts["aircraft:1"]["depth"] == 1)
check("AI102 reached through the shared gate",
      impacts["flight:2"]["kind"] == "indirect"
      and impacts["flight:2"]["depth"] == 2)
check("cascade on demo date",
      cascade["impacts"][0]["projected_departure"].startswith("2025-08-15"))

ai201 = impacts["flight:5"]
check("AI201 one merged node",
      sum(1 for i in cascade["impacts"] if i["entity_key"] == "flight:5") == 1)
check("AI201 has 3 causes", len(ai201["causes"]) == 3, str(len(ai201["causes"])))
check("AI201 causes are distinct",
      sorted(c["relationship"] for c in ai201["causes"]) == [
          "aircraft_rotation", "baggage_transfer", "passenger_connection"])
check("AI201 projected departure 13:00",
      ai201["projected_departure"].endswith("13:00:00"),
      ai201["projected_departure"])
check("AI201 projected arrival 15:00",
      ai201["projected_arrival"].endswith("15:00:00"),
      ai201["projected_arrival"])
check("AI201 severity is the max cause",
      ai201["severity"] == "high", ai201["severity"])
check("AI201 caused by the disruption",
      ai201["caused_by_disruption"] is True and ai201["pre_existing"] is False)
check("merged explanation counts extra causes",
      ai201["explanation"].endswith("(+2 more causes)"),
      ai201["explanation"][-40:])
check("cascade edges deduplicated",
      len(cascade["edges"]) == len({(e["from"], e["to"], e["relationship"])
                                    for e in cascade["edges"]}))
check("cascade serialises rotation edge",
      any(e["relationship"] == "aircraft_rotation"
          and e["to"] == "flight:5" for e in cascade["edges"]))

status, fetched = call("GET", f"/api/cascade/{did}")
check("GET cascade 200", status == 200)
check("GET cascade returns stored run", fetched["data"]["id"] == cascade["id"])
status, detail_c = call("GET", f"/api/disruptions/{did}")
check("detail carries cascade",
      detail_c["data"]["cascade"]
      and detail_c["data"]["cascade"]["id"] == cascade["id"])

status, rerun = call("POST", f"/api/agents/cascade/{did}")
check("cascade re-run 200", status == 200, rerun.get("message", status))
check("cascade re-run is idempotent",
      [(i["entity_key"], i["depth"], i["severity"]) for i in rerun["data"]["impacts"]]
      == [(i["entity_key"], i["depth"], i["severity"]) for i in cascade["impacts"]],
      "node list changed between runs")
check("cascade re-run keeps one snapshot",
      len([i for i in rerun["data"]["impacts"] if i["depth"] == 0]) == 1)

status, after_cascade = call("GET", "/api/flights?limit=20")
flights_after = {
    f["flight_number"]: (f["scheduled_departure"], f["estimated_departure"],
                         f["estimated_arrival"], f["status"], f["gate_code"],
                         f["aircraft_tail"])
    for f in after_cascade["data"]
}
check("cascade never mutates flights", flights_after == flights_snapshot)

status, logs = call("GET", "/api/activity?limit=100")
check("cascade writes an activity entry",
      any(e["event_type"] == "cascade_analysis" for e in logs["data"]))

status, no_analysis = call("POST", "/api/disruptions/delay",
                           {"flight_id": 4, "delay_minutes": 15})
spare_id = no_analysis["data"]["disruption"]["id"]
status, refused = call("POST", f"/api/agents/cascade/{spare_id}")
check("cascade before analysis -> 400", status == 400, refused.get("code"))
check("  code ANALYSIS_REQUIRED", refused.get("code") == "ANALYSIS_REQUIRED")
status, unknown = call("POST", "/api/agents/cascade/9999")
check("cascade unknown disruption -> 404", status == 404, unknown.get("code"))

from app.models import CascadeImpact, CascadeRun  # noqa: E402

with app.app_context():
    check("exactly one cascade run persisted",
          CascadeRun.query.filter_by(disruption_id=did).count() == 1)
    check("cascade impacts persisted",
          CascadeImpact.query.count() == 9, str(CascadeImpact.query.count()))

# ------------------------------------------------ Priority 3: baggage scan / recovery (in-process)
from app.models import BaggageScan, BaggageRecovery  # noqa: E402

# ------------------------------------------------ Priority 1 & 2: turnaround, resources, airline (in-process)
from app.models import (  # noqa: E402
    Airline,
    BaggageBelt,
    BoardingBridge,
    CheckInCounter,
    TurnaroundTask,
)

with app.app_context():
    check("airline seeded", Airline.query.count() >= 1, str(Airline.query.count()))
    check("boarding bridges seeded >= 15",
          BoardingBridge.query.count() >= 15, str(BoardingBridge.query.count()))
    check("check-in counters seeded >= 6",
          CheckInCounter.query.count() >= 6, str(CheckInCounter.query.count()))
    check("baggage belts seeded >= 6",
          BaggageBelt.query.count() >= 6, str(BaggageBelt.query.count()))
    check("turnaround tasks seeded >= 72",
          TurnaroundTask.query.count() >= 72, str(TurnaroundTask.query.count()))
    check("turnaround tasks have flight_id",
          TurnaroundTask.query.filter(TurnaroundTask.flight_id.isnot(None)).count() == TurnaroundTask.query.count())
    check("scan belt_id references baggage_belt",
          db.session.query(BaggageScan).filter(BaggageScan.belt_id.isnot(None)).count() >= 1)

with app.app_context():
    check("baggage scans seeded >= 20",
          BaggageScan.query.count() >= 20, str(BaggageScan.query.count()))
    check("5 unique bags tracked",
          len({s.bag_tag for s in BaggageScan.query.all()}) == 5,
          str(len({s.bag_tag for s in BaggageScan.query.all()})))
    check("scan locations include check_in",
          BaggageScan.query.filter_by(scan_location="check_in").count() >= 5)
    check("scan locations include loaded",
          BaggageScan.query.filter_by(scan_location="loaded").count() >= 5)
    check("baggage recovery seeded",
          BaggageRecovery.query.count() >= 1, str(BaggageRecovery.query.count()))
    check("recovery pending at baseline",
          BaggageRecovery.query.filter_by(recovery_status="pending").count() >= 1)
    check("recovery bag tag matches",
          BaggageRecovery.query.first().bag_tag == "BAG-PAX003")
    check("recovery has assigned staff",
          BaggageRecovery.query.first().assigned_staff is not None)

# ---------------------------------------------------------------- Phase 5
status, activity = call("GET", "/api/activity?limit=100")
check("activity 200", status == 200)
check("activity newest first",
      activity["data"][0]["id"] > activity["data"][-1]["id"]
      if len(activity["data"]) > 1 else True)
check("activity includes agent runs",
      any(e["event_type"] == "agent_analysis" for e in activity["data"]),
      str(sorted({e["event_type"] for e in activity["data"]})))
status, capped = call("GET", "/api/activity?limit=1")
check("limit honoured", len(capped["data"]) == 1)
check("total reported", capped["total"] == activity["total"])

status, notes = call("GET", "/api/notifications")
check("notifications 200", status == 200)
check("notifications all simulated",
      all(n["delivery_status"] == "simulated" for n in notes["data"]))
check("notifications carry the simulated notice", "[SIMULATED]" in notes["message"])
status, filtered = call("GET", f"/api/notifications?disruption_id={did}")
check("notifications filter by disruption", filtered["total"] == 5,
      str(filtered["total"]))
status, badid = call("GET", "/api/notifications?disruption_id=abc")
check("bad disruption filter -> 400", status == 400, badid.get("code"))

status, listed = call("GET", "/api/disruptions")
check("list flags the plan",
      any(d["has_recovery_plan"] for d in listed["data"]))
check("list counts findings",
      all(d["findings_count"] == 5 for d in listed["data"] if d["id"] == did))

# ------------------------------------------------ cancellation path (AI103)
# AI301 is the first leg of the VT-ANA rotation, so its cancellation must
# reach AI101 and everything AI101 touches.
status, cancelled = call("POST", "/api/disruptions/cancel", {"flight_id": 9})
check("cancel AI301", status in (200, 201), cancelled.get("message", status))
cid = cancelled["data"]["disruption"]["id"]
call("POST", f"/api/agents/run/{cid}")
status, cplan = call("POST", f"/api/agents/recovery/{cid}")
check("cancellation plan 200", status == 200, cplan.get("message", status))
first = cplan["data"]["recovery_plan"]["actions"][0]["action_description"]
check("cancellation action mentions cancellation", "cancel" in first.lower(), first)

status, ccascade = call("POST", f"/api/agents/cascade/{cid}")
check("cancellation cascade 200", status == 200, ccascade.get("message", status))
ccascade_data = ccascade["data"]
check("cancellation cascade has indirect impacts",
      ccascade_data["stats"]["indirect"] >= 1,
      str(ccascade_data["stats"]))
check("cancellation cascade marks a critical node",
      any(i["severity"] == "critical" for i in ccascade_data["impacts"]))
check("cancellation cascade still reports no lost bags",
      all("lost" not in i["explanation"].lower()
          for i in ccascade_data["impacts"]))

# ---------------------------------------------------------------- Phase 6
from config import Config  # noqa: E402


class ResetDisabledConfig(Config):
    RESET_ALLOWED = False


disabled_app = create_app(ResetDisabledConfig)
with disabled_app.test_client() as client:
    response = client.post("/api/admin/reset-seed")
check("reset disabled -> 403", response.status_code == 403,
      str(response.status_code))
check("  code RESET_DISABLED",
      (response.get_json() or {}).get("code") == "RESET_DISABLED")

status, reset = call("POST", "/api/admin/reset-seed", {})
check("reset 200", status == 200, reset.get("message", status))
check("reset restores 12 flights", reset["data"]["flights"] == 12,
      str(reset["data"]["flights"]))
check("reset leaves 0 disruptions", reset["data"]["disruptions"] == 0)
check("reset leaves 0 plans", reset["data"]["recovery_plans"] == 0)

status, empty = call("GET", "/api/disruptions")
check("no disruptions after reset", empty["total"] == 0)
status, clean = call("GET", "/api/dashboard/stats")
check("dashboard baseline after reset",
      clean["data"]["disruptions_total"] == 0 and clean["data"]["flights"] == 12)
status, seed_activity = call("GET", "/api/activity?limit=5")
check("seed activity entry present",
      any("seeded" in e["event_description"].lower()
          for e in seed_activity["data"]))

print("\n" + "=" * 60)
print(f"{len(PASS)} passed, {len(FAIL)} failed")
if FAIL:
    for label in FAIL:
        print("  FAILED:", label)
sys.exit(1 if FAIL else 0)

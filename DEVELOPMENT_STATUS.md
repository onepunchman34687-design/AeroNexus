# AeroNexus — Development Status

Last updated: **V2 cascading engine complete** (2026-12-06). MVP phases 1–6 remain
complete and unchanged.

## Phase overview

| Phase | Scope | Status |
| --- | --- | --- |
| 1 | Foundation and database | ✅ Complete |
| 2 | Dashboard and flights (list, search, filters, detail, delay/cancel simulation) | ✅ Complete |
| 3 | Disruption engine + 5 analysis agents | ✅ Complete |
| 4 | Recovery planning (Groq + deterministic fallback, persistence, notifications) | ✅ Complete |
| 5 | UI integration and polish (agent cards, recovery plan, timeline, reset) | ✅ Complete |
| 6 | Testing and demo preparation | ✅ Complete |
| V2.1 | Aircraft rotations, corrected seed, cascade schema | ✅ Complete |
| V2.2 | Deterministic cascading impact engine | ✅ Complete |
| V2.3 | Cascade API + acceptance checks | ✅ Complete |
| V2.4 | Cascade UI and documentation | ✅ Complete |

---

## Phase 4 — what exists now

### Backend

* `app/services/llm_service.py` — one optional Groq call
  (`llama-3.3-70b-versatile` by default, `GROQ_MODEL` overrides it, 15 s timeout,
  `max_retries=0`, JSON-object response format). Every failure — no key, rejected
  key, unknown model, timeout, network error, malformed reply — returns `None`
  and is logged by exception type only. The key never leaves this module and
  never appears in a response.
* `app/services/fallback_service.py` — builds the plan only from the persisted
  agent findings. One builder per agent reads the stored numbers (gate windows,
  connecting passengers, transfer minutes, crew duty hours); nothing is invented
  and no sample plan is copied. Actions are sorted critical → high → medium →
  low, with declaration order breaking ties, then numbered 1..n.
* `app/services/recovery_service.py` — deletes the disruption's previous plan
  (cascading to actions) and notifications, saves the new plan, its actions and
  one `notification_log` row per department, and appends one `activity_log`
  entry. Notification messages begin `[SIMULATED] {department}: P1: …`.
* `POST /api/agents/recovery/<id>` — 404 `DISRUPTION_NOT_FOUND`, 400
  `DISRUPTION_WITHOUT_FLIGHT`, 400 `ANALYSIS_REQUIRED`, else 200 with the plan
  and the recovery-agent envelope.
* `GET /api/recovery-plans/<id>` — latest plan, or 404 `RECOVERY_PLAN_NOT_FOUND`
  when the disruption exists but has no plan.
* `GET /api/disruptions/<id>` returns the latest plan and all notifications.

### Plan for the demo (AI101 delayed 45 min) — deterministic fallback

| P | Department | Action (derived from) |
| --- | --- | --- |
| 1 | Gate Operations | Move AI101 from B4 to B5 before 10:15 (gate finding, 30 min overlap with AI102) |
| 2 | Passenger Services | Re-accommodate the 5 connecting passengers onto later AI201 departures (passenger finding) |
| 3 | Crew Control | Replace or extend CR001/CR002 duty at 12.75 h against the 12 h limit (crew finding) |
| 4 | Baggage Handling | Expedite 5 transfers with 10 min left against the 30 min threshold (baggage finding) |
| 5 | Operations Control | Confirm the 10:45 slot and publish the new time (flight finding) |

Five departments → five `notification_log` rows, all `delivery_status =
simulated`.

### Frontend

* Recovery Planning card: `GENERATED` + `FALLBACK` (or `AI SUGGESTED`), generation
  method, action and notification counts, ordered action list.
* Generate / Regenerate button, disabled until the analysis exists.
* **Fixed:** the pending card passed both `status="PENDING"` and `badge="PENDING"`,
  so the badge rendered twice. The pending card now passes only `status`.
* **Fixed:** notification rows repeated the label (`[SIMULATED] [SIMULATED] …`)
  because the stored message already carries it. The row renders the stored
  message once.
* Fallback envelopes are marked `verified: true` (arithmetic over stored rows);
  Groq prose is `verified: false` and labelled `AI SUGGESTED`.

---

## Phase 5 — what exists now

* `GET /api/activity?limit=<n>` — newest-first activity log (limit 1–200,
  default 50) with the total count.
* `GET /api/notifications?disruption_id=<id>&limit=<n>` — every notification,
  always marked simulated; bad ids return 400.
* `POST /api/admin/reset-seed` — drops and reseeds the demo dataset; 403
  `RESET_DISABLED` when `RESET_ALLOWED=false`.
* **Timeline** page (`/activity`) — activity log with severity dots plus the
  simulated-notification list.
* **Reset demo data** button in the header, behind a confirmation dialog; it
  reloads the dashboard on success so every page refetches the baseline.
* Disruptions list gained a **Recovery** column (`Plan ready` / `—`).

---

## Phase 6 — verification

`backend/verify_demo.py` is the acceptance run (**124 checks, all passing**)
against a live API. The original 79 MVP checks are unchanged; 45 cascade checks
were added. It covers:

| Area | Checks |
| --- | --- |
| Baseline | health, dashboard, 12 flights, 3 airports, 0 disruptions, AI101 gate B4 and 10:00 |
| Flight API | search, invalid status 400 |
| Disruption | 45 min delay, 10:45 estimate, empty analysis, `ANALYSIS_REQUIRED` |
| Agents | five findings, gate CRITICAL, 5 passengers at risk, 5 baggage / 0 impossible, 2 crew conflicts, demo-date timestamps |
| Recovery | fallback method, 5 actions in urgency order, `GENERATED`, verified, `[SIMULATED]` note, 5 notifications across 5 departments, re-run keeps 1 plan / 5 notifications |
| Groq | no key → `None`, network failure → `None`, malformed JSON → `None`, stubbed valid reply → `groq_llm` with priorities 1..n, back to fallback |
| Ops | activity ordering/limit/total, notification filtering, list flags, cancellation path |
| Cascade | 404 before trace, 9 nodes / 5 direct / 3 indirect / depth 2, no duplicates, AI201 merged with 3 causes at 13:00, gate and aircraft edges, idempotent re-run, flights unchanged, activity entry, 400 before analysis, 404 unknown |
| Reset | 403 when disabled, baseline restore, empty disruption list |

`backend/test_cascade.py` is a second, offline suite (19 tests, in-memory SQLite,
no server and no Groq): direct/indirect classification, one merged node per
entity, 13:00 projection, no operational mutation, pre-existing detection,
cancellation, depth/node caps, cycle termination, rerun idempotency, stale flag,
route 400/404 and the rule arithmetic.

Browser checks: six cards, cascade panel, recovery plan card, Timeline page,
single `[SIMULATED]` label per notification, single PENDING badge, reset dialog →
dashboard baseline.

**Not verified:** a live Groq call, because no real `GROQ_API_KEY` is available.
The key-absent, failure, malformed and stubbed-success paths are covered in-process.

---

## V2 — Cascading Disruption Impact Engine

### V2.1 data foundation

* `aircraft` table (`tail_number`, `aircraft_type`, `min_turnaround_minutes`) and
  `flights.aircraft_id`; VT-ANA operates AI301 → AI101 → AI201 (45 min turns),
  VT-ANB AI102, VT-ANC AI103.
* `cascade_runs` (unique per disruption) and `cascade_impacts` (unique per
  `run_id` + `entity_key`). Predictions live only here.
* Seed corrected: AI102 10:45–13:15, AI201 12:30–14:30, baggage transfer derived
  from the timetable (60 min on AI101 → AI201). `verify_seed_data()` asserts 44
  invariants, including gate ownership, rotation turnaround and baseline duty.
* Backup taken before the schema change: `backend/backups/aeronexus-pre-v2-*.db`.

### V2.2 engine

* `cascade_rules.py` imports the agents' thresholds (`MIN_CONNECTION_MINUTES`,
  `AT_RISK_THRESHOLD_MINUTES`, gate windows, `DUTY_LIMIT_HOURS`) instead of
  duplicating them, and clamps depth to 1–5 and nodes to 1–500.
* `graph_builder.py` loads one bounded snapshot and exposes typed edges: gate
  assignment/conflict, passenger connection, baggage transfer, crew duty and
  rotation, aircraft assignment and rotation.
* `cascade_service.py` runs BFS from the root with a visited set, a depth limit
  and a node cap. Duplicate entities merge into one node: severity = max, depth =
  min, `pre_existing` = AND of the causes, all causes retained. The strongest
  cause (severity, then relationship order, then source key) becomes the summary.
  Root re-entry is ignored, so cycles terminate.
* Direct nodes are the five persisted agent findings (baseline re-evaluated, so
  pre-existing conditions are marked); the aircraft-assignment node and
  everything reached through it are indirect.
* `run_cascade` deletes the previous run and writes one `cascade_runs` row plus
  one `cascade_impacts` row per node and one `activity_log` entry. It never
  touches `flights`, `bookings`, `baggage_transfers` or `crew_assignments`.

### V2.3 API

* `POST /api/agents/cascade/<id>` and `GET /api/cascade/<id>`; the disruption
  detail response now carries `cascade`.
* Demo result: AI101 +45 → 9 nodes (root, 5 direct, 3 indirect). AI201 is one
  node with passenger + baggage + aircraft-rotation causes, projected
  13:00–15:00; AI102 is reached at depth 2 through Gate B4.

### V2.4 UI

* `CascadePanel.jsx` + `CascadeNode.jsx`: trace/re-trace button, stats, stale and
  truncation notices, depth-indented nodes, severity, pre-existing badges,
  projected times, expandable causes and skipped rules.

### V2 limitations

* The cascade is advisory. It models schedule-driven propagation only; it does
  not simulate downstream rebooking, crew replacement or aircraft swaps.
* Crew rotation is dormant in the demo because no crew has two active assignments;
  the rule exists and is exercised by the shared engine path.
* Node cap 500 and depth cap 5 are hard safety limits; the demo never approaches
  them.

### Files added in Phases 4–6

```
backend/app/services/llm_service.py, fallback_service.py, recovery_service.py
backend/app/routes/ops.py
backend/verify_demo.py
frontend/src/pages/Timeline.jsx
DEMO.md
```

Modified: `backend/app/routes/agents.py`, `disruptions.py`, `__init__.py`,
`seed.py` (accepts an app for the reset route), `frontend/src/App.jsx`,
`DisruptionDetail.jsx`, `Disruptions.jsx`, `AgentCard.jsx`, docs.

---

## Known issues / decisions

1. **Gate overlap was 30 minutes in the MVP seed and is 45 minutes in V2.** The
   rule is always `min(end) − max(start)`. V2.1 moved AI102 to its specified
   10:45 departure, so the delayed AI101 window (10:15–11:00) and AI102's window
   (10:15–11:00) overlap by 45 minutes, matching the specification's sample. At
   baseline the windows only touch.
2. **`details_json` is an extra nullable column** on `disruption_impacts`. Without
   it the API could not show what a run produced (see `docs/architecture.md`).
3. **The sixth card reads PENDING only when no plan exists.** It is no longer a
   placeholder for a later phase.
4. **Agents use the flight's current delay**, not `disruption.delay_minutes`, so a
   second delay can never leave agents analysing a stale figure.
5. **Re-running appends activity entries** (audit trail) while replacing findings,
   and regenerating a plan replaces it while appending one activity entry.
6. **SQLite reuses a freed plan id on regeneration.** The state is correct (one
   plan, no duplicate notifications); only the printed plan number can repeat.
7. **Re-audit an existing plan after a new delay.** A plan is a snapshot of the
   findings it was built from; delaying the flight again does not rewrite it.
   Re-run the agents and regenerate the plan.
8. Bundle-size warning (Recharts) remains at ~760 kB; code splitting was left out
   of scope for the demo.

# AeroNexus — Development Status

Last updated: **V3 real network + cancellation flow complete** (2026-12-06). MVP
phases 1–6 and V2 remain complete and unchanged.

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
| V3.1 | Real airport/airline reference data, operating-day seed, delay codes | ✅ Complete |
| V3.2 | Cancellation flow (cause, load, broken rotation, rebooking) | ✅ Complete |
| V3.3 | Reference/schedule API and schema hardening | ✅ Complete |
| V3.4 | Network UI, richer schedule, cancellation detail, docs | ✅ Complete |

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

`backend/verify_demo.py` is the acceptance run (**195 checks, all passing**)
against a live API. All 124 checks that existed before V3 are still present; 71
new checks cover the reference network, schedule filters, AHM 730 codes, the
cancellation flow, movements at every seeded airport, the V4 hardening below and
the turnaround board. Only the four hard-coded aggregate counts (12 flights, 3
airports, and the two reset baselines) were widened to the new operating-day
scale; every specific demo fact (AI101 gate B4, 10:00, 150 pax, 9 cascade nodes,
AI201 13:00, 5 connecting passengers, 5 baggage transfers, 2 crew conflicts) is
still asserted exactly. It covers:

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
| Network | 10 carriers with real IATA/ICAO codes, 18 airports across 13 countries, DEL UTC+5:30, DXB UTC+4, ICAO DEL=VIDP/LHR=EGLL, station detail |
| Taxonomy | 82 AHM 730 codes in 10 groups, 93=RA rotation, 81=AT ATFM, 4 BTS causes, no late-arriving cancellation cause |
| Schedules | filters by carrier, airport, country, date; empty other day; 400 for bad date/carrier; domestic vs international flags |
| Delay code | optional AHM 730 code stored on flight and disruption, unknown code 400 |
| Cancellation flow | BTS cause/code, affected passengers/bags, broken rotation names AI101+AI201, rebooking rows, detail exposure, invalid cause 400 |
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

## V3 — Real network, delay taxonomy and cancellation flow

### V3.1 data foundation

* **20 tables at V3** (17 + `airlines`, `delay_codes`, `cancellations`); now 21
  with `turnaround_tasks`.
  `airports` gained `icao_code`, `timezone_offset`, coordinates, `terminals`,
  `runway_count` and `hub_airline_code`; `flights` gained `airline_code`,
  `delay_code`, `delay_code_letter`, `cancellation_cause` and `is_domestic`;
  `aircraft` gained `airline_code`.
* **Seed scale:** 18 airports / 13 countries / 93 gates / 10 carriers / 82 delay
  codes / 27 aircraft / 78 flights / 33 passengers / 48 bookings / 125 crew /
  206 assignments / 15 baggage transfers / 468 turnaround milestones. 3638 seed
  invariants pass.
* The original 12 flights keep IDs 1–12 and their exact times, so every cascade
  and demo check still addresses the same rows. New flights are appended in
  rotation order (IDs 13–78).
* Rotations are generated from a chain of legs: each departure = previous
  arrival + the type's minimum turnaround. Gate assignment is computed from the
  −30/+15 occupancy window; the schedule is refused if any gate double-books.
* Crew are grouped into duty blocks capped at 11 h (report −60 min, release
  +30 min); a long rotation gets two teams. The original CR001/CR002 12-hour
  duty remains the demo trigger.
* **Reseed note:** the database held disruption #1 (with its cascade run) before
  this change. `seed.py` drops and recreates every table, so that disruption was
  cleared. A pre-change backup is in `backend/backups/aeronexus-pre-v3-*.db`.

### V3.2 delay and cancellation model

* **Delay codes are IATA AHM 730.** Numeric code + two-letter form, grouped
  00–09 airline internal, 11–19 passengers/baggage, 21–29 cargo/mail, 31–39
  aircraft & ramp, 41–48 technical, 51–58 damage/equipment, 61–69 flight ops &
  crewing, 71–77 weather, 81–89 ATFM/ATC/airport/authorities, 91–99
  reactionary. Delays default to 93; an unknown code is rejected with 400.
* **Code 93 is RA, not DL.** AHM 730 publishes 93 as RA (“aircraft rotation,
  late arrival of aircraft from another flight or previous sector”). The request
  mentioned DL; the authoritative two-letter form is used. Some carrier-internal
  systems abbreviate it DL, so the difference is documented rather than invented.
* **Cancellations are a flow** in `cancellations`: BTS cause category + code
  (A/B/C/D), affected passengers (estimated onboard), identified bookings,
  baggage transfers touching the flight, every remaining leg of that airframe's
  rotation with a disposition, and later services per affected route. The four
  BTS categories exclude late-arriving aircraft, which is a delay-only cause.
* Cancellation is an impact type in the cascade engine: a cancelled flight
  produces a critical aircraft-unavailability edge and critical passenger /
  baggage edges. `POST /api/disruptions/cancel` now returns `cancellation`, and
  `GET /api/disruptions/<id>` exposes it.

### V3.3 API and V3.4 UI

* New additive endpoints: `GET /api/airlines`, `GET /api/airports/<code>`,
  `GET /api/delay-codes`, `GET /api/cancellation-causes` and
  `GET /api/schedules?airport=&country=&carrier=&date=`. Existing endpoints keep
  their paths and shapes; flight rows gain carrier/aircraft/delay/domestic keys.
* Flights page: carrier, aircraft type and tail, gate, delay code,
  domestic/international badge and filters for airport, country, carrier, date.
* New **Network** page: airports and countries, carriers, all 82 delay codes by
  group, and the BTS cancellation causes.
* Disruption detail renders the cancellation panel (cause, load, broken rotation,
  rebooking); flight detail shows the applied delay code and cancellation link.

## V4 — Operational hardening (post-review)

* **Reset is opt-in outside development.** `RESET_ALLOWED` now defaults to false
  when `AERONEXUS_ENV=production`, and a configured `ADMIN_TOKEN` must match the
  `X-Admin-Token` header. Production with reset enabled but no token returns
  `RESET_NOT_CONFIGURED`; a wrong/missing token returns `RESET_UNAUTHORIZED`.
  The local demo on `localhost` keeps working without a token.
* **Schema migrations.** Flask-Migrate/Alembic is wired into the app and
  `backend/migrations/` contains migrations for all 21 tables. Use
  `flask --app "app:create_app()" db upgrade`; existing pre-migration databases
  are brought under control with `db stamp head`. `seed.py` is still a demo
  rebuild, not an upgrade path.
* **Production configuration.** `AERONEXUS_ENV=production` disables debug and
  refuses the development `SECRET_KEY`; `serve.py` runs the app under Waitress
  instead of Flask's dev server. Host/port remain env-driven.
* **Cancellation cause codes are validated.** `cause_code` must match the BTS
  category (`A` Air Carrier, `B` Weather, `C` NAS, `D` Security), otherwise the
  request returns 400 `INVALID_CAUSE_CODE`.
* **Rebooking is labelled for what it is.** Every rebooking row carries
  `status: candidate`, `capacity_checked: false` and `connection_checked: false`,
  and the response adds `rebooking_verified: false` with an explicit note. The
  UI calls them “unverified rebooking candidates”.
* **Paginated list endpoints.** `/api/flights`, `/api/schedules` and
  `/api/disruptions` accept bounded `limit` (default 200, max 500) and `offset`
  with stable ordering; `total` is the full filtered count, so existing clients
  that read `data` are unaffected at the demo's scale.
* **Onboarding guide.** A floating, route-aware tutorial bot (`TutorialBot`)
  opens for first-time visitors and walks the full delay → analysis → cascade →
  recovery → cancellation loop in eight steps, with quick answers and persisted
  progress. Frontend-only; no data leaves the browser.
* **Repeatable checks.** `npm run check` builds the frontend, and
  `.github/workflows/ci.yml` runs seed, cascade tests, the live acceptance run
  and the frontend build on every push/PR.

## V5 — Turnaround and ground handling

Following AltexSoft’s airport-operations overview (AODB, apron handling and
turnaround management), the first operational layer around each flight is now
modelled rather than only its schedule and disruption consequences.

* **Schema:** 21st table `turnaround_tasks` — flight, task code/name, owner,
  target time, actual completion, status (`pending`, `in_progress`, `completed`,
  `blocked`), blocker text and the delay impact of a block.
* **Seed:** six milestones per departure (cleaning, catering, fuelling, baggage,
  boarding, pushback) = **468 tasks**. Milestones before the fixed 09:00 snapshot
  are completed on plan; the rest are pending. AI102’s catering task is blocked
  with a reason, which projects a 15-minute departure delay.
* **Projection, not silent mutation:** a blocked task or a late actual time sets
  `projected_delay_minutes` and `projected_departure`; the published schedule and
  downstream rotation are unchanged until a disruption is deliberately created.
* **API:** `GET /api/turnaround` (board with risk filters and summary),
  `GET /api/flights/<id>/turnaround` and `PATCH /api/turnaround/tasks/<id>` with
  status, optional actual time and a mandatory blocker reason. Status changes
  are validated; unknown statuses and unreasoned blocks return 400.
* **UI:** new **Turnaround** page (78 departures, progress, blocked/at-risk
  filters, projected departure) and a checklist on every flight detail page with
  Complete / Block / Clear / Reopen actions.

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
8. Bundle-size warning (Recharts) remains (~800 kB after V3); code splitting was
   left out of scope for the demo.
9. **AMS and LAX use simplified long-haul timings.** The AMS turn is a BA A320neo
   LHR city pair; the LAX turn is a BA 777-300ER round trip with 10 h / 10 h 15
   blocks, kept inside the 12 h duty model (a real ultra-long-haul pairing would
   need augmented crew).
10. **Rebooking is advisory.** The cancellation flow lists later services on
    each affected route but does not move bookings, check seat availability or
    reissue tickets.
11. **Crew duty is modelled per flight, not as a cumulative flight-time record.**
    Pairings are split into ≤11 h duty blocks so the 12 h limit is never breached
    at baseline; cumulative revalidation is out of scope.
12. **Code 93/RA vs DL.** See V3.2: the IATA-published form is used.

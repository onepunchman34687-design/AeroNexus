# AeroNexus — Architecture

## 1. System shape

```
React + Vite (port 5173)  ──HTTP/JSON──▶  Flask REST API (port 5000)  ──▶  SQLAlchemy ORM
        │                                        │                            │
   src/services/api.js                    routes / agents / services     models/models.py
   (single API base URL)                  (deterministic rules)          (21 tables, SQLite)
                                                 │
                                                 ▼
                                        Groq API (optional)
                                        deterministic fallback if absent/failing
```

The frontend never talks to Groq directly: the API key stays server-side and is
never returned in any response.

## 2. Disruption pipeline (phases 3–4)

```
User triggers delay/cancel
        ▼
Disruption record saved (disruptions)
        ▼
Flight Monitoring ─▶ Passenger Impact ─▶ Gate Management ─▶ Baggage Management ─▶ Crew Management
        │ each agent writes to disruption_impacts + activity_log
        ▼
Recovery Planning Agent
        ├─ GROQ_API_KEY set and the configured model answers → recovery_plans.generation_method = "groq_llm"
        └─ anything else (no key, timeout, bad model, error) → "deterministic_fallback"
        ▼
recovery_plans + recovery_actions saved, notification_log rows created ([SIMULATED])
        ▼
Full result returned to the frontend
```

The LLM layer must never raise into the API route: `call_groq()` returns `None`
on every failure and the fallback planner is used instead. The fallback builds
actions only from real agent findings — never invented data.

### Persisting agent output

Each analysis agent returns the standard envelope. The service writes one
`disruption_impacts` row per agent (`impact_description` = the one-line finding,
`severity`, `verified`, `agent_type`) and one `activity_log` entry, both stamped
with `now_ist()`.

`disruption_impacts.details_json` is an **additive nullable TEXT column** holding
the rest of the envelope as JSON (`status`, structured `details`, `source`,
`timestamp`). Without it the API could not show what a run actually produced —
recomputing on read would display results before the user runs anything. All 14
specified tables and every specified column are unchanged.

`POST /api/agents/run/<id>` deletes that disruption's previous impacts before
inserting new ones, so re-running is idempotent for findings while the activity
log keeps an audit entry for every run.

Agent arithmetic notes:

* Gate overlap is `min(end) − max(start)` of the two occupancy windows. AI101
  delayed 45 minutes needs B4 from 10:15–11:00; AI102 (10:45) needs 10:15–11:00,
  so the overlap is **45 minutes**. At baseline (9:30–10:15 vs 10:15–11:00) the
  windows only touch, which is why the delay creates the conflict.
* The delay used by the agents is read from the flight's current estimate
  (`estimated_departure − scheduled_departure`), so a second delay cannot leave
  agents analysing a stale figure.
* Baggage and crew recalculate from that delay; passenger and gate use the
  flight's estimated arrival/departure times directly.

## 2b. Cascading impact engine (V2)

```
POST /api/agents/cascade/<id>
        ▼
Snapshot.load()                     one bounded read: flights, gates, aircraft,
        │                           crew, bookings, baggage transfers, assignments
        ▼
build_direct_edges(disruption)      the five persisted findings (depth 1)
        ▼
propagate(root, direct_edges)       BFS with visited set + depth/node caps
        │  GraphIndex.edges_from(node) evaluates the next relationship
        │  merge by entity_key: severity=max, depth=min, causes=all,
        │  pre_existing = AND of causes, projections from the shallower path
        ▼
cascade_runs (1 per disruption) + cascade_impacts (1 per merged entity)
        ▼
serialize_run → impacts sorted by (depth, entity_type, key), deduped edges
```

Relationship rules (thresholds imported from the agents, never copied):

| From | Edge | Rule |
| --- | --- | --- |
| flight | aircraft assignment → aircraft | `arrival + min_turnaround > next departure` → slip |
| aircraft | next rotation → flight | project departure/arrival by the slip; cancellation → critical |
| flight gate → gate | gate conflict → flight | 30 min before / 15 min after windows overlap |
| passenger group | connection → onward flight | arrival + 30 min > onward departure |
| baggage group | transfer → onward flight | scheduled transfer − delay < 30 min |
| crew | later assignment → flight | arrival + 15 min report buffer > departure |

Classification: the root is depth 0; nodes built from persisted findings are
`direct`; nodes discovered by graph traversal are `indirect` (the aircraft
assignment node hangs off the root, so it is indirect at depth 1). Baseline
re-evaluation of every rule decides `pre_existing`, therefore
`caused_by_disruption = not pre_existing`.

The engine is deterministic and does not use Groq. It never writes to flights,
bookings, baggage transfers or crew assignments; projections exist only in
`cascade_impacts`. Re-running replaces the run (unique `disruption_id`), so a
trace is idempotent. Depth defaults to 3 (hard max 5), nodes to 200 (hard max
500), configured by `CASCADE_MAX_DEPTH` / `CASCADE_MAX_NODES`.

## 2c. Reference network and cancellation flow (V3)

```
Airport (IATA, ICAO, country, UTC offset, lat/lon, terminals, runways, hub)
Airline (IATA, ICAO, name, country)          DelayCode (AHM 730 numeric + letters)
        │                                            │
        └──────────────┬─────────────────────────────┘
                       ▼
              Flight (airline_code, delay_code, delay_code_letter,
                      cancellation_cause, is_domestic)
                       │
        ┌──────────────┴───────────────┐
        ▼                              ▼
  delay disruption              cancellation disruption
  (code + letter)                        │
                                         ▼
                       Cancellation (cause A-D, affected passengers/bags,
                       broken_rotation_json, rebooking_json)
```

**Delay taxonomy.** `delay_codes` holds the IATA AHM 730 table: numeric code,
two-letter form, published group and description. A delay defaults to 93 (RA,
late arrival from a previous sector); the code is stored on the flight and on
the disruption so the schedule and the audit trail agree. Unknown codes are
rejected, so the table can never drift.

**Cancellation flow.** A cancellation is stored in `cancellations`, one per
disruption. It records the BTS cause category and letter (A Air Carrier,
B Weather, C National Air System, D Security), the estimated passengers, the
identified bookings, the baggage transfers touching the flight, the aircraft's
remaining rotation and later services per affected route. "Late-arriving
aircraft" is intentionally absent: BTS defines it for delays only.

**Seed scale.** 18 airports in 13 countries, 93 gates, 10 carriers, 82 delay
codes, 27 aircraft on 24 rotations, 78 flights, 33 passengers, 48 bookings,
125 crew, 206 duty assignments, 15 baggage transfers and 468 turnaround
milestones. Every airport has movements on the day, including the AMS short-haul
and LAX long-haul turns. `seed.verify_seed_data` asserts 3638 invariants: no
orphan references, sane block times, aircraft
rotations that stay at one station and never overlap, non-overlapping gate
occupancy (−30/+15), unique delay-code letters, baggage windows matching the
timetable, and crew duty ≤12 h.

## 2d. Turnaround and ground handling

Each departure owns six milestones (cleaning, catering, fuelling, baggage,
boarding, pushback). A task records its responsible team, target time, actual
completion and, when blocked, a reason and an impact in minutes. The projection
is deliberately separate from the published schedule: a blocked task or a late
actual time yields `projected_delay_minutes` and `projected_departure`, but only
a simulated disruption changes the flight’s estimated times.

`PATCH /api/turnaround/tasks/<id>` validates the status, requires a reason for a
block and sets completion to the target time when no actual timestamp is sent.
The board (`GET /api/turnaround`) reports progress, blocked count and risk
(`blocked`, `at_risk`, `on_track`).

## 2e. Operational controls

* **Reset.** `POST /api/admin/reset-seed` is a development convenience. In
  production `RESET_ALLOWED` defaults to false; enabling it requires
  `ADMIN_TOKEN` and a matching `X-Admin-Token` header. Production startup also
  refuses the development `SECRET_KEY`, and `serve.py` runs Waitress rather than
  the debug server.
* **Migrations.** Flask-Migrate is initialised in the app factory and
  `migrations/versions/` holds the initial 20-table revision. Use
  `flask --app "app:create_app()" db upgrade` for an existing database;
  `seed.py` still rebuilds the demo data and is not an upgrade path.
* **Pagination.** Flight, disruption and schedule lists accept `limit`
  (default 200, max 500) and `offset`; `total` remains the full filtered count.
* **Cancellation integrity.** The BTS cause code must match its category, and
  rebooking rows are explicitly unverified candidates (`capacity_checked` and
  `connection_checked` are false).

## 3. Database schema

Demo date is fixed at **2025-08-15** (IST wall-clock, naive datetimes stored as
`2025-08-15T10:00:00`), which makes every connection/duty calculation reproducible.

**One clock.** Every timestamp the application writes — activity entries,
disruptions, recovery plans, simulated notifications — comes from
`app/services/clock.py::now_ist()`. It returns the actual IST time of day on the
demo date, so the timeline, the timetable and the agent findings share one
timezone and one date. Nothing uses SQL `CURRENT_TIMESTAMP` (which is UTC), so
no UTC/IST mix can reappear.

| # | Table | Key columns | Relationships |
| --- | --- | --- | --- |
| 1 | `airports` | `airport_code` (unique) | 1 → many `gates`, 1 → many `flights` |
| 2 | `gates` | `gate_code`, `terminal`, `status` (available/occupied/maintenance/closed) | belongs to an airport; unique per (airport, gate_code) |
| 3 | `flights` | `flight_number` (unique), route codes, 4 datetimes, `status`, `passenger_count` | → `airports` (home), → `gates` (departure gate), 1 → many `bookings`, `crew_assignments`, `disruptions` |
| 4 | `passengers` | `passenger_reference` (unique) | 1 → many `bookings`, `baggage_transfers` |
| 5 | `bookings` | `booking_reference` (unique), `seat_number`, `booking_status` | → `passengers`, → `flights`, self-reference `connecting_booking_id` |
| 6 | `crew` | `crew_reference` (unique), `role`, `availability_status` | 1 → many `crew_assignments` |
| 7 | `crew_assignments` | `duty_start`, `duty_end`, `assignment_status` | → `crew`, → `flights` |
| 8 | `baggage_transfers` | `scheduled_transfer_time` (minutes), `transfer_status` | → `passengers`, → incoming flight, → connecting flight |
| 9 | `disruptions` | `disruption_type`, `delay_minutes`, `severity`, `status`, `created_at` | → `flights` (nullable), 1 → many impacts/plans/notifications |
| 10 | `disruption_impacts` | `agent_type`, `affected_entity_type/id`, `severity`, `verified` | → `disruptions` |
| 11 | `recovery_plans` | `summary`, `generation_method` (groq_llm/deterministic_fallback), `status` | → `disruptions`, 1 → many actions |
| 12 | `recovery_actions` | `action_description`, `priority`, `reason`, `department`, `execution_status` | → `recovery_plans` |
| 13 | `activity_log` | `event_type`, `event_description`, `source_agent`, `severity`, `created_at` | standalone |
| 14 | `notification_log` | `recipient_department`, `message`, `delivery_status` (simulated) | → `disruptions` (nullable) |
| 15 | `aircraft` | `tail_number` (unique), `aircraft_type`, `min_turnaround_minutes` | 1 → many `flights` |
| 16 | `cascade_runs` | `engine_version`, `max_depth`, `root_delay_minutes`, `stats_json` | unique → `disruptions`; → root `flights`; 1 → many impacts |
| 17 | `cascade_impacts` | `entity_key`, `entity_type/id`, `depth`, `kind`, `severity`, `pre_existing`, `projected_*`, `causes_json` | → `cascade_runs`; unique (run, entity_key) |
| 18 | `airlines` | `iata_code` (unique), `icao_code`, `name`, `country` | referenced by `flights.airline_code`, `aircraft.airline_code` |
| 19 | `delay_codes` | `code` (PK), `letter`, `group_name`, `description` | standalone IATA AHM 730 reference |
| 20 | `cancellations` | `cause_category`, `cause_code`, `affected_passengers`, `identified_passengers`, `affected_bags`, `broken_rotation_json`, `rebooking_json` | unique → `disruptions`; → `flights` |
| 21 | `turnaround_tasks` | `task_code/name`, `owner`, `target_time`, `actual_time`, `status`, `blocker`, `impact_minutes` | → `flights`; unique (flight, task_code) |

Every enum-like column is protected by a named `CHECK` constraint that is valid
in both SQLite and PostgreSQL. `flights.gate_id` is the **departure** gate and
must come from the gate pool of `flights.airport_id`. `cascade_runs` and
`cascade_impacts` are additive V2 prediction tables; they hold no operational
state and can be dropped without changing a single schedule record.

## 4. Agent contract

Each of the five analysis agents returns the same envelope:

```json
{
  "agent": "Gate Management Agent",
  "status": "NORMAL | WARNING | CRITICAL | ERROR",
  "finding": "one-line summary",
  "details": {},
  "severity": "low | medium | high | critical",
  "verified": true,
  "source": "gates table + flights table",
  "timestamp": "2025-08-15T10:23:01"
}
```

`verified: true` means "calculated from database rows". Any LLM-written text is
labelled `AI SUGGESTED`; fallback text is labelled `FALLBACK`.

Gate window rule: occupancy = `updated_departure − 30 min` → `updated_departure + 15 min`.
Two flights conflict when those windows overlap.

## 5. Recovery planning and operations endpoints

```
POST /api/agents/recovery/<disruption_id>
        |
        ├─ llm_service.call_groq()  ── success ──▶ generation_method = groq_llm
        └─ None on any failure      ──────────▶ fallback_service.build_plan()
                                                  generation_method = deterministic_fallback
        |
        └─ replace previous plan (cascade actions) + notifications
           insert plan, actions (priority 1..n), one [SIMULATED] row per department
           append one activity_log entry
```

`call_groq()` is the only place that reads `GROQ_API_KEY` / `GROQ_MODEL`. It uses
a 15 s timeout, `max_retries=0` and JSON-object response format, and catches
every exception; malformed JSON and a non-list `actions` also fall back.
Priorities are persisted by position, because the model returns actions
most-urgent-first without numbering.

`verified` distinguishes evidence from prose: fallback envelopes are `true`
(arithmetic over stored rows), Groq envelopes are `false` and the UI labels them
`AI SUGGESTED`.

Operations endpoints:

| Endpoint | Purpose |
| --- | --- |
| `GET /api/airlines` | carrier reference with flight/aircraft counts |
| `GET /api/airports/<code>` | station detail, carriers, movement counts |
| `GET /api/delay-codes` | 82 AHM 730 codes grouped into the ten categories |
| `GET /api/cancellation-causes` | the four BTS categories and their letters |
| `GET /api/schedules?airport=&country=&carrier=&date=&limit=&offset=` | operating-day schedule, bounded pagination |
| `GET /api/turnaround?risk=` | turnaround board with milestone progress and projections |
| `GET /api/flights/<id>/turnaround` | per-flight checklist and projected departure |
| `PATCH /api/turnaround/tasks/<id>` | complete, block (with reason) or reopen a milestone |
| `GET /api/activity?limit=` | newest-first audit log, limit 1–200 |
| `GET /api/notifications?disruption_id=&limit=` | every notification, all simulated |
| `POST /api/admin/reset-seed` | drop + reseed the baseline; 403 when `RESET_ALLOWED=false` |

The reset route calls `seed.seed(current_app)` so the CLI and the API share one
seeding routine. It removes the request's session first, so no connection is
held open while the tables are dropped.

## 6. Known data-model decisions (Phase 1)

1. **DEL is now a first-class airport (V3).** The V2 note that kept DEL outside
   the network is superseded: all 18 stations, including DEL, have real reference
   data and their own gate pool, so every departure is gated at its own airport.
   The original 12 flights still keep their IDs and times.
2. **Gate assignment for the expanded day.** Flights whose listed gate belongs to
   their departure airport keep it; the rest (including the original DEL
   departures) are assigned the first gate at the departure airport whose
   −30/+15 window is free. AI101/AI102 intentionally share B4 — their windows
   only touch at baseline, so the delay is what creates the conflict.
3. **The first 12 flight IDs are frozen.** New rotations are appended after them
   so cascade checks and the demo scenario keep addressing the same rows.

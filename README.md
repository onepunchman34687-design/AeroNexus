# AeroNexus

**An AI-Powered Airport Disruption Management System** — a demonstration and
decision-support prototype.

A single 45-minute delay on **AI101 (HYD → BOM)** cascades into gate conflicts,
missed passenger connections, at-risk baggage transfers and crew duty breaches.
Six specialized logical agents analyze those impacts and produce a prioritized,
evidence-backed recovery plan (Groq LLM when a key is configured, otherwise a
deterministic fallback). A deterministic **Cascading Impact Engine** then walks
the real airport relationships — shared gates, passenger connections, baggage
transfers and aircraft rotations — to show how the delay propagates beyond the
first flight, with every cause and projection persisted separately.

> **All data is simulated.** Nothing here connects to a real airline, airport or
> booking system, and no real notification is ever sent.

---

## Stack

| Layer | Technology |
| --- | --- |
| Frontend | React + Vite + JavaScript, Tailwind CSS |
| Backend | Python 3.11+, Flask, Flask-CORS, Flask-SQLAlchemy |
| Database | SQLite by default (development/demo), managed PostgreSQL via `DATABASE_URL`, SQLAlchemy ORM + Alembic |
| AI | Groq API (optional), configurable via `GROQ_MODEL`, with deterministic fallback |

The app runs **completely without a Groq API key**.

---

## Project structure

```
AEROHEXUS/
├── backend/
│   ├── app/
│   │   ├── __init__.py            # Flask app factory, CORS, error handlers
│   │   ├── agents/                # the five analysis agents + shared envelope
│   │   ├── data/network.py       # real airports, carriers and rotations
│   │   ├── models/models.py       # all 21 SQLAlchemy models
│   │   ├── routes/
│   │   │   ├── dashboard.py       # /api/dashboard/stats, /api/health
│   │   │   ├── flights.py         # airports + flight search/detail
│   │   │   ├── disruptions.py     # delay/cancel simulation, list, detail
│   │   │   ├── agents.py          # agent runs, recovery plan
│   │   │   ├── cascade.py         # cascade trace + stored snapshot
│   │   │   └── ops.py             # activity, notifications, demo reset
│   │   └── services/
│   │       ├── clock.py           # the single IST clock (now_ist)
│   │       ├── disruption_service.py   # runs the five agents
│   │       ├── cascade_rules.py   # shared thresholds + projections
│   │       ├── graph_builder.py   # dependency snapshot + typed edges
│   │       ├── cascade_service.py # bounded BFS, merge, persistence
│   │       ├── llm_service.py     # optional Groq call, never raises
│   │       ├── fallback_service.py     # deterministic planner
│   │       └── recovery_service.py     # persists plan/actions/notifications
│   ├── config.py
│   ├── seed.py                    # drops + reseeds the exact demo dataset
│   ├── run.py                     # starts the API on :5000
│   ├── test_cascade.py            # cascade engine tests (19, no network)
│   ├── verify_demo.py             # end-to-end acceptance run (124 checks)
│   ├── requirements.txt
│   └── .env.example
├── frontend/
│   ├── src/
│   │   ├── components/            # AgentCard, StatusBadge, SeverityBadge, …
│   │   ├── pages/                 # Dashboard, Flights, Disruptions, Timeline
│   │   ├── hooks/useApi.js
│   │   ├── utils/format.js
│   │   ├── services/api.js        # the single API base URL lives here
│   │   └── App.jsx                # router, shell, demo reset
│   ├── package.json
│   └── .env.example
├── docs/architecture.md
├── DEVELOPMENT_STATUS.md
├── DEMO.md                        # scripted 5-minute walkthrough
└── README.md
```

---

## Setup and startup

### Backend

```bash
cd backend
python -m venv venv
source venv/bin/activate          # Windows: venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env              # Windows: copy .env.example .env
# Optional: put a real key in GROQ_API_KEY. Leave it empty to use the fallback.

python seed.py                    # create + seed the database (clean reseed)
python run.py                     # API at http://localhost:5000
```

### Frontend (second terminal)

```bash
cd frontend
npm install
cp .env.example .env              # Windows: copy .env.example .env
npm run dev                       # UI at http://localhost:5173
```

Quick backend check:

```bash
curl http://localhost:5000/api/health
curl http://localhost:5000/api/dashboard/stats
```

---

## Demo data (fixed demo date: 2025-08-15, IST)

One full operating day built from real identifiers:

* **18 airports across 13 countries**, 93 gates: HYD, BOM, VTZ, DEL (India),
  DXB, AUH (UAE), DOH (Qatar), LHR (UK), FRA (Germany), CDG (France), AMS
  (Netherlands), SIN (Singapore), JFK, LAX (USA), NRT (Japan), SYD (Australia),
  IST (Turkey), HKG (Hong Kong SAR). Each row carries its IATA code, ICAO
  indicator, UTC offset, coordinates, terminal/runway counts and hub carrier.
* **10 real carriers** — AI, 6E, EK, QR, LH, SQ, BA, EY, TK, CX — with IATA and
  ICAO codes.
* **78 flights** (the original 12 demo flights keep their IDs and times), 27
  aircraft on 24 continuous rotations, 33 passengers, 48 bookings, 125 crew and
  206 duty assignments, 15 baggage transfers. Every one of the 18 stations has
  movements on the day, including the AMS short-haul and LAX long-haul turns.
* **468 turnaround milestones** — cleaning, catering, fuelling, baggage,
  boarding and pushback for every departure, each with an owner, target time,
  actual completion and optional blocker.
* **82 IATA AHM 730 delay codes** in all ten groups, plus the four BTS
  cancellation causes (A Air Carrier, B Weather, C National Aviation System,
  D Security). "Late-arriving aircraft" exists only as a delay cause, never a
  cancellation cause.
* Realistic block times and minimum turnarounds: A320 family 45–50 min,
  widebodies 90 min. Every aircraft rotation stays at the same station and
  never overlaps; no gate is double-booked (occupancy window −30/+15 min).

The original baseline triggers are unchanged:

**One clock:** every timestamp — flight times, activity entries, disruptions,
notifications — is IST (UTC+5:30) on the 15 Aug 2025 demo day. Events record the
actual IST time of day when they happen, projected onto that date, so the
timeline never mixes UTC and IST.

Deliberate triggers built into the seed data:

| Trigger | Why it exists |
| --- | --- |
| AI101 (10:00) and AI102 (10:45) both use Gate B4 | Baseline windows only touch; the 45-minute delay creates a 45-minute overlap |
| 5 passengers connect AI101 → AI201 (12:30 departure, 30 min minimum) | Projected 12:15 arrival leaves 15 min → guaranteed missed connections |
| Baggage transfers have 60 min available | 60 − 45 = 15 min < 30 min threshold → all at risk, none impossible |
| CR001/CR002 duty is exactly 00:00–12:00 | Delay pushes them to 12h45m → duty-limit breach |
| VT-ANA flies AI301 → AI101 → AI201 | 45 min turnarounds project AI201 to depart 13:00 |

### Passenger counts — read carefully

The agents must **never** report 150 "affected passengers" as a verified count.

* **10** passengers are identified in the sample booking records (verified).
* **5** of them are at risk of missing their connection (verified).
* **150** is the *estimated* total onboard from `flights.passenger_count`.

---

## API

Standardized responses:

```json
{ "success": true, "data": {}, "message": "optional" }
{ "success": true, "data": [], "total": 42 }
{ "success": false, "error": "Human-readable message", "code": "ERROR_CODE" }
```

Implemented so far:

```
GET  /api/health
GET  /api/dashboard/stats
GET  /api/airports
GET  /api/airports/<code>
GET  /api/airlines
GET  /api/delay-codes
GET  /api/cancellation-causes
GET  /api/schedules?airport=&country=&carrier=&date=&status=&search=
GET  /api/turnaround?risk=blocked|at_risk|on_track
GET  /api/flights/<id>/turnaround
PATCH /api/turnaround/tasks/<task_id>   {status, actual_time?, blocker?}
GET  /api/flights?search=<text>&status=<status>
GET  /api/flights/<id>
POST /api/disruptions/delay    { flight_id, delay_minutes }
POST /api/disruptions/cancel   { flight_id }
GET  /api/disruptions
GET  /api/disruptions/<id>
POST /api/agents/run/<disruption_id>
POST /api/agents/recovery/<disruption_id>
GET  /api/recovery-plans/<disruption_id>
POST /api/agents/cascade/<disruption_id>
GET  /api/cascade/<disruption_id>
GET  /api/activity?limit=<n>
GET  /api/notifications?disruption_id=<id>&limit=<n>
POST /api/admin/reset-seed
```

`search` matches flight number, airline, departure or arrival airport code.
`status` is one of scheduled, boarding, departed, arrived, delayed, cancelled
(`all` or omitted means no filter). Delays are **cumulative** from the scheduled
time, so simulating twice keeps the estimates consistent with the timetable.

`/api/schedules` is the operating-day view: it accepts `airport`, `country`,
`carrier`, `date` (`YYYY-MM-DD`), `status` and `search`, and returns the same
`{success, data, total}` shape plus `departure_country`, `arrival_country` and
their UTC offsets for each movement. Unknown airports, carriers, countries or a
malformed date return 400. `/api/airports` keeps its original shape and adds the
ICAO code, UTC offset, coordinates, terminal/runway counts and hub carrier;
`/api/airports/<code>` returns the station detail with its operating carriers.
`/api/delay-codes` returns all 82 AHM 730 codes grouped by the ten published
categories; `/api/cancellation-causes` returns the four BTS categories.

`POST /api/disruptions/delay` accepts an optional `delay_code` (AHM 730 numeric
code or its letter); it defaults to 93 (RA, late arrival of aircraft from a
previous sector) and stores both the numeric code and the two-letter form on the
flight and the disruption. An unknown code returns 400 `INVALID_DELAY_CODE`.

`POST /api/disruptions/cancel` accepts an optional `cause` (Air Carrier,
Weather, National Aviation System (ATC), Security) and records a cancellation
**flow**, not just a status: affected passengers and bags, the aircraft's
remaining rotation and later services for rebooking. An unknown cause returns
400 `INVALID_CANCELLATION_CAUSE`. The flow is returned as `cancellation` from
the cancel response and from `GET /api/disruptions/<id>`.

`POST /api/agents/run/<disruption_id>` runs the five analysis agents in pipeline
order (flight → passenger → gate → baggage → crew). Each writes a
`disruption_impacts` row and an `activity_log` entry. Re-running replaces that
disruption's findings instead of duplicating them.

`POST /api/agents/cascade/<disruption_id>` requires a prior agent run (400
`ANALYSIS_REQUIRED`) and traces the stored findings plus every reachable
dependency, returning one merged node per affected entity. It is deterministic,
makes no Groq call, and never changes a flight, booking, baggage or crew record.
Re-running replaces the snapshot (one `cascade_runs` row per disruption).
`GET /api/cascade/<disruption_id>` returns the latest snapshot or 404
`CASCADE_NOT_FOUND`.

`POST /api/agents/recovery/<disruption_id>` requires a prior agent run (400
`ANALYSIS_REQUIRED`). It asks Groq when `GROQ_API_KEY` is set, otherwise uses the
deterministic fallback, then saves one plan, its actions and one
`[SIMULATED]` notification per department. Re-generating replaces the previous
plan instead of stacking duplicates.

`POST /api/admin/reset-seed` drops and reseeds the demo dataset. It is guarded by
`RESET_ALLOWED` (403 `RESET_DISABLED` when false).

## Onboarding guide

A new user gets a floating **AeroNexus Guide** on first visit (bottom-right). It
walks through eight steps — dashboard, schedule, a 45-minute delay on AI101, the
five agents, cascade, recovery plan, a cancellation and the network reference —
with “take me there” navigation, quick-answer shortcuts and per-browser progress.
Close or skip it any time; the Guide button reopens it at the last step. It is
frontend-only and sends no data anywhere.

## Pages

* **Dashboard** — stat cards, flights-per-airport bar chart, status donut, airport
table, recent activity. Every number comes from the API.
* **Flights** — the operating-day schedule with carrier, aircraft type/tail,
  departure gate, delay code, domestic/international flag and status; filter by
  airport, country, carrier, date, status or free text. Click a row for details.
* **Turnaround** — board of every departure with milestone progress, blocked
  tasks, projected departure and risk filters; each row opens the per-flight
  checklist where tasks can be completed, blocked with a reason, or reopened.
* **Network** — airport and country reference (IATA/ICAO, UTC offset, terminals,
  runways, hub carrier, movements), the ten carriers, all 82 AHM 730 delay codes
  grouped by category, and the four BTS cancellation causes.
* **Flight Detail** — schedule, gate, est. passengers vs. bookings on record, crew,
baggage transfers and recorded disruptions, with confirmed delay (default 45 min)
and cancellation simulation; links straight to the recorded disruption.
* **Disruptions** — every simulated delay/cancellation with severity, delay,
whether it has been analyzed and whether a recovery plan exists.
* **Flight Detail** — adds the carrier, aircraft type/tail, domestic/international
  service, the applied AHM 730 delay code and, for a cancelled flight, its BTS
  cause with a link to the full cancellation flow.
* **Disruption Detail** — "Run Agent Analysis", then six expandable agent cards in
pipeline order (five analysis agents, plus the Recovery Planning Agent). The plan
card shows the generation method (Groq or FALLBACK), its prioritized actions and
the `[SIMULATED]` notifications. The card reads PENDING only until a plan exists.
Between them, **Trace Cascade** renders the merged impact graph by depth, with
direct/indirect labels, pre-existing flags, projected times and every cause.
* **Timeline** — the full activity log plus every simulated notification, newest
first, all on the 2025-08-15 IST demo clock.

---

## Environment variables

`backend/.env`

```
GROQ_API_KEY=your_groq_key_here
GROQ_MODEL=llama-3.3-70b-versatile
AERONEXUS_ENV=development
DATABASE_URL=sqlite:///aeronexus.db
SECRET_KEY=your_secret_key_here
RESET_ALLOWED=true
ADMIN_TOKEN=
AERONEXUS_PORT=5000
CORS_ORIGINS=http://localhost:5173,http://127.0.0.1:5173
```

`AERONEXUS_ENV=production` turns off the debug server, makes reset opt-in and
requires a real `SECRET_KEY` (startup fails with the development default). Use
`python serve.py` for the Waitress production server; `python run.py` remains the
local development server bound to `127.0.0.1`. The automatic `db.create_all()`
at startup also only runs in development — apply migrations in production.

`frontend/.env`

```
VITE_API_URL=http://localhost:5000
```

`.env` files are git-ignored. Never commit them, and never expose `GROQ_API_KEY`
to the browser.

---

## Database migrations

Schema changes are versioned with Flask-Migrate/Alembic (`backend/migrations/`),
covering all 21 tables, including the turnaround checklist.

```bash
cd backend
flask --app "app:create_app()" db upgrade                      # apply migrations
flask --app "app:create_app()" db migrate -m "add column"      # after a model change
flask --app "app:create_app()" db stamp head                   # once, for a pre-migration DB
```

`python seed.py` rebuilds the demo dataset (drop/create + seed); it is not a
migration and should not be used to upgrade a database whose data matters.

## Demo reset

Use **Reset demo data** in the header (or `POST /api/admin/reset-seed`) between
runs. It restores the baseline with 0 disruptions, 0 plans and 0 notifications.
`python seed.py` does the same from the command line.

Reset is enabled by default **only in development**. For a shared or deployed
instance, set `RESET_ALLOWED=true` and `ADMIN_TOKEN=<long random value>`, then
send `X-Admin-Token: <value>` with the reset request; without the token the
endpoint returns 403. Leaving reset enabled in production without an
`ADMIN_TOKEN` is refused with `RESET_NOT_CONFIGURED`.

## Verify the build

```bash
cd backend
python verify_demo.py        # needs the API running on :5000
AERONEXUS_BASE_URL=http://127.0.0.1:5051 python verify_demo.py   # optional port
```

It exercises every phase end to end (**195 checks**), checks the Groq failure and
stubbed-success paths in-process, verifies the cascade snapshot, the reference
network, the delay-code taxonomy, the cancellation flow and the schedule
filters, and finishes by resetting the database to the baseline. The cascade
engine also has its own offline suite:

```bash
cd backend
python test_cascade.py       # 19 tests, in-memory SQLite, no API needed
```

The seed itself asserts **3,638 invariants** (orphan references, block times,
aircraft rotations, gate occupancy, delay-code groups, baggage windows and crew
duty limits) and refuses to start if any is violated.

The same checks run in CI (`.github/workflows/ci.yml`): seed + cascade tests, the
live acceptance run, and `npm run check` for the frontend build.

## Progress

See [DEVELOPMENT_STATUS.md](DEVELOPMENT_STATUS.md),
[docs/architecture.md](docs/architecture.md) and [DEMO.md](DEMO.md).

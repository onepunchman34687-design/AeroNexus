# AeroNexus — Demo script

A five-minute walkthrough. **Everything is simulated**: no airline, airport or
booking system is contacted, and no notification is ever sent.

## Before you start

```bash
# terminal 1
cd backend
./venv/Scripts/python.exe seed.py      # clean 12-flight baseline, 0 disruptions
./venv/Scripts/python.exe run.py       # http://localhost:5000

# terminal 2
cd frontend
npm run dev                            # http://localhost:5173
```

Optional: put a real key in `backend/.env` as `GROQ_API_KEY` to show the LLM path.
Without it the deterministic fallback runs — the demo is identical otherwise.

## The walkthrough

1. **Dashboard** — 12 flights, 3 airports, 15 gates, 0 active disruptions.
   Point out that every number is a live count and every time is IST on the
   fixed 2025-08-15 demo day.

2. **Flights → AI101** — HYD → BOM, 10:00, Gate B4, 150 estimated passengers,
   10 bookings on record, operated by VT-ANA. Simulate the delay with the default
   **45 minutes**. The estimate becomes 10:45 / 12:15 and the response links to
   the disruption.

3. **Disruption Detail → Run Agent Analysis** — six cards appear. Read the three
   findings that matter:
   * Gate Management **CRITICAL**: B4 collides with AI102, 45-minute overlap,
     free alternative **B5**.
   * Passenger Impact: **5 of 10 identified** passengers at risk (not 150 —
     150 is the estimated total onboard).
   * Crew Management: CR001 and CR002 reach **12.75 h** against a 12 h limit.

4. **Trace Cascade** (below the agent cards) — the panel shows 9 nodes: 5 direct
   findings and 3 propagated impacts at depth 2. Point at AI201: one node with
   three causes (passenger connection, baggage transfer, VT-ANA rotation),
   projected **13:00–15:00**, and AI102 reached through the shared Gate B4.
   Say plainly that this is advisory: no timetable or booking changed.

5. **Generate Recovery Plan** — with no key the card reads `GENERATED FALLBACK`.
   Walk the five actions in priority order: gate → passengers → crew → baggage →
   flight. Each reason cites the finding it came from.

6. **Simulated notifications** — five rows, one per department, each starting
   `[SIMULATED]`. Say plainly that nothing was sent.

7. **Regenerate** — the plan is replaced, still five notifications, and the
   Timeline shows a second generation entry. No duplicates. Re-trace the cascade:
   the node list is identical.

8. **Timeline** — the full audit trail: seed, delay, five agent findings, plan
   generations, all timestamped on the demo clock.

9. **Reset demo data** (header) — confirm the dialog; the dashboard returns to
   12 flights and 0 disruptions for the next run.

## Questions to expect

* **Is 150 the number of affected passengers?** No. 10 are identified in the
  sample bookings, 5 are at risk. 150 is the estimated total onboard.
* **Did anyone get notified?** No. Every notification is a database row labelled
  `[SIMULATED]`.
* **What happens without Groq?** A deterministic planner builds the same shape of
  plan from the stored findings; the card says `FALLBACK`.
* **What if Groq fails mid-demo?** The call returns `None` and the fallback runs.
  It cannot raise into the API.
* **Why is the gate overlap 45 minutes?** The windows are 10:15–11:00 and
  10:30–11:15, so `min(end) − max(start)` = 45. At baseline they only touch.
* **Does the cascade change the schedule?** No. It writes only its own prediction
  tables; every flight, booking, bag and crew row is unchanged.
* **How did AI201 slip to 13:00?** VT-ANA arrives on the delayed AI101 at 12:15,
  needs 45 minutes, and AI201 is scheduled for 12:30 — a 30-minute slip.

## Verify before presenting

```bash
cd backend && ./venv/Scripts/python.exe test_cascade.py
./venv/Scripts/python.exe verify_demo.py
```

19 offline cascade tests, then 124 end-to-end checks, ending with the baseline
restored.

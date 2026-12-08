"""Seed the AeroNexus database with the exact demo dataset.

Demo date convention: 2025-08-15, IST wall-clock, 24-hour times.
Run with:  python seed.py     (from the backend/ directory)

This script DROPS every table and rebuilds it, so it is a clean reseed:
the demo always starts from the same baseline (0 disruptions).
"""

import sys
from datetime import datetime, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from flask_migrate import stamp  # noqa: E402

from app import create_app  # noqa: E402
from app.models import (  # noqa: E402
    ActivityLog,
    Aircraft,
    Airline,
    Airport,
    BaggageBelt,
    BaggageRecovery,
    BaggageScan,
    BaggageTransfer,
    BoardingBridge,
    Booking,
    CheckInCounter,
    Crew,
    CrewAssignment,
    Disruption,
    Flight,
    Gate,
    Passenger,
    TurnaroundTask,
    db,
)

DEMO_YEAR, DEMO_MONTH, DEMO_DAY = 2025, 8, 15

# Same directory the bootstrap uses, resolved from this file so it does not
# depend on the process' working directory.
MIGRATIONS_DIR = Path(__file__).resolve().parent / "migrations"


def dt(hhmm: str) -> datetime:
    """'10:00' -> datetime(2025, 8, 15, 10, 0)"""
    hour, minute = hhmm.split(":")
    return datetime(DEMO_YEAR, DEMO_MONTH, DEMO_DAY, int(hour), int(minute))


# ---------------------------------------------------------------------------
# Airports and gates
# ---------------------------------------------------------------------------
AIRPORTS = [
    ("HYD", "Rajiv Gandhi International Airport", "Hyderabad", "India"),
    ("BOM", "Chhatrapati Shivaji Maharaj International Airport", "Mumbai", "India"),
    ("VTZ", "Visakhapatnam Airport", "Visakhapatnam", "India"),
]

# 5 gates per airport. Gates belong to departure airports, so a flight may only
# use a gate from the pool of the airport it departs from.
GATE_POOLS = {
    "HYD": ("T1", ["B1", "B2", "B3", "B4", "B5"]),
    "BOM": ("T2", ["C1", "C2", "C3", "C4", "C5"]),
    "VTZ": ("T1", ["D1", "D2", "D3", "D4", "D5"]),
}

# ---------------------------------------------------------------------------
# Aircraft (V2) and rotations. VT-ANA flies VTZ->HYD (AI301), then HYD->BOM
# (AI101), then BOM->DEL (AI201): 45 min and 60 min scheduled turnarounds.
# ---------------------------------------------------------------------------
AIRCRAFT = [
    ("VT-ANA", "Airbus A320neo", 45),
    ("VT-ANB", "Airbus A320neo", 45),
    ("VT-ANC", "Airbus A321neo", 50),
]

FLIGHT_AIRCRAFT = {
    "AI301": "VT-ANA",
    "AI101": "VT-ANA",
    "AI201": "VT-ANA",
    "AI102": "VT-ANB",
    "AI103": "VT-ANC",
}

# ---------------------------------------------------------------------------
# Flights (12) - the gate column is the gate named in the specification.
# AI101 and AI102 intentionally share Gate B4. AI102 departs 10:45 so the
# windows only touch at baseline; the 45-minute delay creates the conflict.
# AI201 departs 12:30, so the baseline connection is safe and the delay breaks it.
# ---------------------------------------------------------------------------
FLIGHTS = [
    # number, airline, departure, arrival, gate, dep_time, arr_time, passengers
    ("AI101", "Air India", "HYD", "BOM", "B4", "10:00", "11:30", 150),
    ("AI102", "Air India", "HYD", "DEL", "B4", "10:45", "13:15", 120),
    ("AI103", "Air India", "HYD", "VTZ", "B2", "14:00", "15:15", 80),
    ("AI104", "Air India", "DEL", "HYD", "B3", "09:00", "11:30", 110),
    ("AI201", "Air India", "BOM", "DEL", "C1", "12:30", "14:30", 180),
    ("AI202", "Air India", "DEL", "BOM", "C2", "13:00", "15:30", 160),
    ("AI203", "Air India", "BOM", "HYD", "C3", "15:00", "16:30", 90),
    ("AI204", "Air India", "HYD", "BOM", "C4", "16:00", "17:30", 140),
    ("AI301", "Air India", "VTZ", "HYD", "D1", "08:00", "09:15", 70),
    ("AI302", "Air India", "HYD", "VTZ", "D2", "12:00", "13:15", 75),
    ("AI303", "Air India", "VTZ", "BOM", "D3", "14:30", "16:30", 95),
    ("AI304", "Air India", "BOM", "VTZ", "D4", "17:00", "19:00", 85),
]

# ---------------------------------------------------------------------------
# Passengers (20) and bookings (25)
# ---------------------------------------------------------------------------
PASSENGERS = [
    ("PAX001", "Arjun Sharma"),
    ("PAX002", "Priya Nair"),
    ("PAX003", "Rohit Verma"),
    ("PAX004", "Meera Iyer"),
    ("PAX005", "Suresh Reddy"),
    ("PAX006", "Ananya Krishnan"),
    ("PAX007", "Vikram Patel"),
    ("PAX008", "Deepa Menon"),
    ("PAX009", "Rahul Gupta"),
    ("PAX010", "Kavitha Rao"),
    ("PAX011", "Amit Singh"),
    ("PAX012", "Pooja Pillai"),
    ("PAX013", "Kiran Nair"),
    ("PAX014", "Sneha Joshi"),
    ("PAX015", "Manoj Kumar"),
    ("PAX016", "Divya Shetty"),
    ("PAX017", "Arun Desai"),
    ("PAX018", "Lakshmi Bai"),
    ("PAX019", "Rajan Pillai"),
    ("PAX020", "Sunita Das"),
]

# (booking_reference, passenger_reference, flight_number, connecting_booking_reference)
BOOKINGS = [
    ("BK001", "PAX001", "AI101", "BK002"),
    ("BK002", "PAX001", "AI201", None),
    ("BK003", "PAX002", "AI101", "BK004"),
    ("BK004", "PAX002", "AI201", None),
    ("BK005", "PAX003", "AI101", "BK006"),
    ("BK006", "PAX003", "AI201", None),
    ("BK007", "PAX004", "AI101", "BK008"),
    ("BK008", "PAX004", "AI201", None),
    ("BK009", "PAX005", "AI101", "BK010"),
    ("BK010", "PAX005", "AI201", None),
    ("BK011", "PAX006", "AI101", None),
    ("BK012", "PAX007", "AI101", None),
    ("BK013", "PAX008", "AI101", None),
    ("BK014", "PAX009", "AI101", None),
    ("BK015", "PAX010", "AI101", None),
    ("BK016", "PAX011", "AI201", None),
    ("BK017", "PAX012", "AI201", None),
    ("BK018", "PAX013", "AI203", None),
    ("BK019", "PAX014", "AI203", None),
    ("BK020", "PAX015", "AI301", None),
    ("BK021", "PAX016", "AI301", None),
    ("BK022", "PAX017", "AI302", None),
    ("BK023", "PAX018", "AI302", None),
    ("BK024", "PAX019", "AI304", None),
    ("BK025", "PAX020", "AI304", None),
]

# ---------------------------------------------------------------------------
# Crew (8) and crew assignments (9)
# CR001 / CR002 are already at exactly 12 duty hours, so a 45 minute delay
# pushes them to 12h45m and breaches the 12-hour limit.
# ---------------------------------------------------------------------------
CREW = [
    ("CR001", "Capt. Rajesh Kumar", "pilot"),
    ("CR002", "FO Priya Sharma", "co_pilot"),
    ("CR003", "Anita Nair", "flight_attendant"),
    ("CR004", "Suresh Babu", "flight_attendant"),
    ("CR005", "Capt. Vikram Singh", "pilot"),
    ("CR006", "FO Meena Iyer", "co_pilot"),
    ("CR007", "Deepa Reddy", "flight_attendant"),
    ("CR008", "Rohit Pillai", "ground_crew"),
]

CREW_ASSIGNMENTS = [
    ("CR001", "AI101", "00:00", "12:00"),
    ("CR002", "AI101", "00:00", "12:00"),
    ("CR003", "AI101", "08:00", "14:00"),
    ("CR004", "AI101", "08:00", "14:00"),
    ("CR005", "AI201", "09:00", "15:00"),
    ("CR006", "AI201", "09:00", "15:00"),
    ("CR007", "AI203", "13:00", "19:00"),
    ("CR008", "AI301", "06:00", "12:00"),
]


def seed(app=None, recreate_schema=True):
    """Reset and rebuild the demo dataset.

    Called by `python seed.py`, by POST /api/admin/reset-seed and by the
    first-boot bootstrap. The reset route passes the running app so both paths
    share one seeding routine.

    ``recreate_schema=False`` keeps the tables created by the Alembic baseline
    (first boot): the rows are loaded into the existing schema instead of
    dropping and re-creating it, so ``alembic_version`` stays truthful.
    """
    app = app or create_app()
    with app.app_context():
        if recreate_schema:
            print(f"Dropping and recreating all {len(db.metadata.tables)} tables...")
            db.drop_all()
            db.create_all()
            # The re-created schema *is* the Alembic baseline, so record it:
            # a later `flask db upgrade` then has nothing to do instead of
            # trying to create tables that already exist.
            stamp(directory=str(MIGRATIONS_DIR), revision="head")
        else:
            print("Loading the demo dataset into the migrated schema...")

        # -- airports and gates --------------------------------------------
        airports_by_code = {}
        for code, name, city, country in AIRPORTS:
            airport = Airport(
                airport_code=code, name=name, city=city, country=country
            )
            db.session.add(airport)
            airports_by_code[code] = airport
        db.session.flush()

        gates_by_airport = {}
        for code, (terminal, gate_codes) in GATE_POOLS.items():
            gates = []
            for gate_code in gate_codes:
                gate = Gate(
                    airport_id=airports_by_code[code].id,
                    gate_code=gate_code,
                    terminal=terminal,
                    status="available",
                )
                db.session.add(gate)
                gates.append(gate)
            gates_by_airport[code] = gates
        db.session.flush()

        # -- boarding bridges (one per gate) --------------------------------
        for code, gates in gates_by_airport.items():
            for gate in gates:
                db.session.add(
                    BoardingBridge(
                        gate_id=gate.id,
                        bridge_code=f"BB-{gate.gate_code}",
                        status="available",
                    )
                )
        db.session.flush()

        # -- check-in counters (2 per airport) ------------------------------
        for code, airport in airports_by_code.items():
            for i in range(1, 3):
                db.session.add(
                    CheckInCounter(
                        airport_id=airport.id,
                        counter_code=f"CI-{code}-{i}",
                        status="available",
                    )
                )
        db.session.flush()

        # -- baggage belts (2 per airport) ----------------------------------
        for code, airport in airports_by_code.items():
            for i in range(1, 3):
                db.session.add(
                    BaggageBelt(
                        airport_id=airport.id,
                        belt_code=f"BL-{code}-{i}",
                        status="available",
                    )
                )
        db.session.flush()

        # -- aircraft -------------------------------------------------------
        aircraft_by_tail = {}
        for tail, aircraft_type, turnaround in AIRCRAFT:
            aircraft = Aircraft(
                tail_number=tail,
                aircraft_type=aircraft_type,
                airline_code="AI",
                min_turnaround_minutes=turnaround,
            )
            db.session.add(aircraft)
            aircraft_by_tail[tail] = aircraft
        db.session.flush()

        # -- airlines -------------------------------------------------------
        db.session.add(Airline(iata_code="AI", name="Air India"))
        db.session.flush()

        # -- flights --------------------------------------------------------
        flights_by_number = {}
        used_gates = set()

        for number, airline, dep, arr, listed_gate, dep_time, arr_time, pax in FLIGHTS:
            pool = gates_by_airport.get(dep, [])
            pool_codes = {gate.gate_code for gate in pool}

            if listed_gate in pool_codes:
                # Includes the intentional AI101/AI102 shared Gate B4.
                gate = next(g for g in pool if g.gate_code == listed_gate)
            else:
                # The listed gate belongs to another airport (or the departure
                # airport has no gates in this dataset): use a free gate from
                # the departure airport's own pool, or no gate at all.
                gate = next(
                    (g for g in pool if g.gate_code not in used_gates), None
                )

            if gate is not None:
                used_gates.add(gate.gate_code)

            # Home airport = departure airport when we model it, else arrival
            # (DEL is a destination only and is not one of the 3 seeded airports).
            home_code = dep if dep in airports_by_code else arr

            flight = Flight(
                flight_number=number,
                airline=airline,
                airline_code=number[:2],
                airport_id=airports_by_code[home_code].id,
                departure_airport=dep,
                arrival_airport=arr,
                scheduled_departure=dt(dep_time),
                estimated_departure=dt(dep_time),
                scheduled_arrival=dt(arr_time),
                estimated_arrival=dt(arr_time),
                gate_id=gate.id if gate else None,
                aircraft_id=(
                    aircraft_by_tail[FLIGHT_AIRCRAFT[number]].id
                    if number in FLIGHT_AIRCRAFT
                    else None
                ),
                status="scheduled",
                passenger_count=pax,
            )
            db.session.add(flight)
            flights_by_number[number] = flight
        db.session.flush()

        # -- turnaround tasks (Priority 1: ground handling milestones) -----
        # Build a checklist for each departure flight.
        from app.services import turnaround_service
        for number in FLIGHTS:
            flight = flights_by_number[number[0]]
            tasks = turnaround_service.build_tasks(flight)
            for task in tasks:
                db.session.add(task)
        db.session.flush()

        # -- passengers -----------------------------------------------------
        passengers_by_reference = {}
        for index, (reference, name) in enumerate(PASSENGERS, start=1):
            passenger = Passenger(
                passenger_reference=reference,
                passenger_name=name,
                contact_reference=f"pax{index:03d}@example.test",
            )
            db.session.add(passenger)
            passengers_by_reference[reference] = passenger
        db.session.flush()

        # -- bookings (connections linked in a second pass) ------------------
        bookings_by_reference = {}
        for index, (reference, pax_ref, flight_number, _) in enumerate(BOOKINGS):
            booking = Booking(
                passenger_id=passengers_by_reference[pax_ref].id,
                flight_id=flights_by_number[flight_number].id,
                booking_reference=reference,
                seat_number=f"{10 + (index % 20)}{'ABCDEF'[index % 6]}",
                booking_status="confirmed",
            )
            db.session.add(booking)
            bookings_by_reference[reference] = booking
        db.session.flush()

        for reference, _, _, connecting_reference in BOOKINGS:
            if connecting_reference:
                bookings_by_reference[reference].connecting_booking_id = (
                    bookings_by_reference[connecting_reference].id
                )

        # -- crew and assignments -------------------------------------------
        crew_by_reference = {}
        for reference, name, role in CREW:
            member = Crew(
                crew_reference=reference,
                crew_name=name,
                role=role,
                availability_status="available",
            )
            db.session.add(member)
            crew_by_reference[reference] = member
        db.session.flush()

        for crew_ref, flight_number, duty_start, duty_end in CREW_ASSIGNMENTS:
            db.session.add(
                CrewAssignment(
                    crew_id=crew_by_reference[crew_ref].id,
                    flight_id=flights_by_number[flight_number].id,
                    duty_start=dt(duty_start),
                    duty_end=dt(duty_end),
                    assignment_status="active",
                )
            )

        # -- baggage transfers (5, all on AI101 -> AI201) --------------------
        # Derive the transfer window from the timetable so the number can never
        # drift away from the schedule again (11:30 arrival -> 12:30 departure).
        transfer_minutes = int(
            (
                flights_by_number["AI201"].scheduled_departure
                - flights_by_number["AI101"].scheduled_arrival
            ).total_seconds()
            // 60
        )
        for pax_ref in ("PAX001", "PAX002", "PAX003", "PAX004", "PAX005"):
            db.session.add(
                BaggageTransfer(
                    passenger_id=passengers_by_reference[pax_ref].id,
                    incoming_flight_id=flights_by_number["AI101"].id,
                    connecting_flight_id=flights_by_number["AI201"].id,
                    scheduled_transfer_time=transfer_minutes,
                    transfer_status="pending",
                )
            )

        # -- baggage scans (Priority 3: per-bag tracking) ----------------------
        # Track each of the 5 connection bags through the baggage journey on
        # AI101 -> AI201 (HYD -> BOM).  Scans: check_in, security, sort,
        # loaded onto AI101.
        scan_locations = [
            ("check_in", dt("09:00"), "T1", "scanned"),
            ("security", dt("09:10"), "T1", "scanned"),
            ("sort", dt("09:20"), "T1", "scanned"),
            ("loaded", dt("09:40"), "T1", "loaded"),
        ]
        for pax_ref in ("PAX001", "PAX002", "PAX003", "PAX004", "PAX005"):
            booking = bookings_by_reference[
                next(b[0] for b in BOOKINGS if b[1] == pax_ref and b[2] == "AI101")
            ]
            for loc, scan_time, terminal, status in scan_locations:
                # Find a baggage belt at HYD airport for this scan
                belt = BaggageBelt.query.filter_by(airport_id=airports_by_code["HYD"].id).first()
                db.session.add(
                    BaggageScan(
                        bag_tag=f"BAG-{pax_ref}",
                        booking_id=booking.id,
                        flight_id=flights_by_number["AI101"].id,
                        scan_location=loc,
                        scan_time=scan_time,
                        terminal=terminal,
                        belt_id=belt.id if belt else None,
                        scan_status=status,
                        notes=f"Bag {pax_ref} scanned at {loc} for AI101",
                    )
                )

        # -- baggage recovery (Priority 3: delayed/misrouted bag recovery) ---
        # One bag (PAX003) is flagged for recovery due to tight connection.
        pax003_transfer = BaggageTransfer.query.filter_by(
            passenger_id=passengers_by_reference["PAX003"].id
        ).first()
        db.session.add(
            BaggageRecovery(
                bag_tag="BAG-PAX003",
                transfer_id=pax003_transfer.id if pax003_transfer else None,
                flight_id=flights_by_number["AI201"].id,
                recovery_status="pending",
                reason="Tight connection window: bag may not make AI201",
                action_description="Expedited transfer via baggage belt B4",
                assigned_staff="Ground Crew HYD",
            )
        )

        # -- baseline activity entry ----------------------------------------
        db.session.add(
            ActivityLog(
                event_type="system",
                event_description=(
                    "Demo dataset seeded: 3 airports, 15 gates, 12 flights, "
                    "20 passengers, 25 bookings, 8 crew."
                ),
                source_agent="seed.py",
                severity="info",
            )
        )

        db.session.commit()

        # -- verification ---------------------------------------------------
        print("Seed complete.")
        print(f"  airports           : {Airport.query.count()}")
        print(f"  gates              : {Gate.query.count()}")
        print(f"  aircraft           : {Aircraft.query.count()}")
        print(f"  flights            : {Flight.query.count()}")
        print(f"  passengers         : {Passenger.query.count()}")
        print(f"  bookings           : {Booking.query.count()}")
        print(f"  connecting bookings: {Booking.query.filter(Booking.connecting_booking_id.isnot(None)).count()}")
        print(f"  crew               : {Crew.query.count()}")
        print(f"  crew assignments   : {CrewAssignment.query.count()}")
        print(f"  baggage transfers  : {BaggageTransfer.query.count()}")
        print(f"  turnaround tasks   : {TurnaroundTask.query.count()}")
        print(f"  boarding bridges   : {BoardingBridge.query.count()}")
        print(f"  check-in counters  : {CheckInCounter.query.count()}")
        print(f"  baggage belts      : {BaggageBelt.query.count()}")
        print(f"  airlines           : {Airline.query.count()}")
        print(f"  baggage scans      : {BaggageScan.query.count()}")
        print(f"  baggage recoveries : {BaggageRecovery.query.count()}")
        print(f"  disruptions        : {Disruption.query.count()}")

        ai101 = flights_by_number["AI101"]
        print(
            "  AI101 gate         : "
            f"{ai101.gate.gate_code if ai101.gate else 'none'} "
            f"({ai101.departure_airport} -> {ai101.arrival_airport})"
        )
        print(f"  AI101 -> AI201 bag : {transfer_minutes} min scheduled transfer")

        verify_seed_data()


def verify_seed_data():
    """Assert the seeded schedule is internally consistent and demo-ready.

    Raises RuntimeError on any violation so `seed.py` and the reset route fail
    loudly instead of starting the demo with impossible relationships.
    """
    checks = []

    def expect(label, condition, detail=""):
        checks.append(condition)
        if not condition:
            raise RuntimeError(f"Seed verification failed: {label} {detail}".strip())

    expect("12 flights", Flight.query.count() == 12)
    expect("3 airports", Airport.query.count() == 3)
    expect("15 gates", Gate.query.count() == 15)
    expect("3 aircraft", Aircraft.query.count() == 3)
    expect("0 disruptions", Disruption.query.count() == 0)

    ai101 = Flight.query.filter_by(flight_number="AI101").one()
    ai102 = Flight.query.filter_by(flight_number="AI102").one()
    ai201 = Flight.query.filter_by(flight_number="AI201").one()

    expect("AI101 gate B4", ai101.gate and ai101.gate.gate_code == "B4")
    expect("AI101 departs 10:00", ai101.scheduled_departure.strftime("%H:%M") == "10:00")
    expect("AI102 departs 10:45", ai102.scheduled_departure.strftime("%H:%M") == "10:45")
    expect("AI201 departs 12:30", ai201.scheduled_departure.strftime("%H:%M") == "12:30")
    expect("AI101 operated by VT-ANA", ai101.aircraft and ai101.aircraft.tail_number == "VT-ANA")

    # Baseline gate windows only touch: the delay must create the conflict.
    def window(flight):
        return (
            flight.scheduled_departure - timedelta(minutes=30),
            flight.scheduled_departure + timedelta(minutes=15),
        )

    a_start, a_end = window(ai101)
    b_start, b_end = window(ai102)
    baseline_overlap = int(
        (min(a_end, b_end) - max(a_start, b_start)).total_seconds() // 60
    )
    expect("baseline gate overlap is zero", baseline_overlap <= 0, str(baseline_overlap))

    # Baseline passenger connection is safe; the delay makes it fail.
    baseline_connection = int(
        (ai201.scheduled_departure - ai101.scheduled_arrival).total_seconds() // 60
    )
    expect("baseline connection >= 30 min", baseline_connection >= 30, str(baseline_connection))

    # Baggage windows match the timetable for every transfer.
    for transfer in BaggageTransfer.query.all():
        gap = int(
            (
                transfer.connecting_flight.scheduled_departure
                - transfer.incoming_flight.scheduled_arrival
            ).total_seconds()
            // 60
        )
        expect(
            "baggage window matches timetable",
            transfer.scheduled_transfer_time == gap,
            f"stored={transfer.scheduled_transfer_time} gap={gap}",
        )
        expect("baseline baggage window >= 30", gap >= 30, str(gap))

    # Every gate belongs to the flight's departure airport.
    for flight in Flight.query.filter(Flight.gate_id.isnot(None)).all():
        expect(
            "gate belongs to departure airport",
            flight.gate.airport.airport_code == flight.departure_airport,
            f"{flight.flight_number}:{flight.gate.airport.airport_code}",
        )

    # Consecutive flights on one airframe use the same airport and respect turnaround.
    for aircraft in Aircraft.query.all():
        flights = sorted(aircraft.flights, key=lambda item: item.scheduled_departure)
        for inbound, outbound in zip(flights, flights[1:]):
            expect(
                "rotation stays at the same airport",
                inbound.arrival_airport == outbound.departure_airport,
                f"{inbound.flight_number}->{outbound.flight_number}",
            )
            turnaround = int(
                (
                    outbound.scheduled_departure - inbound.scheduled_arrival
                ).total_seconds()
                // 60
            )
            expect(
                "rotation respects minimum turnaround",
                turnaround >= aircraft.min_turnaround_minutes,
                f"{aircraft.tail_number} {inbound.flight_number}->{outbound.flight_number} {turnaround}m",
            )

    # Crew are at or below the duty limit before any disruption.
    for assignment in CrewAssignment.query.all():
        hours = (assignment.duty_end - assignment.duty_start).total_seconds() / 3600
        expect(
            "baseline crew duty <= 12 h",
            hours <= 12.0,
            f"{assignment.crew.crew_reference} {hours}",
        )

    # Baggage scan coverage: each of the 5 connection bags has scans
    baggage_scan_count = BaggageScan.query.count()
    expect("baggage scans seeded", baggage_scan_count >= 1, f"count={baggage_scan_count}")
    expect("5 bags have scans", baggage_scan_count >= 5, f"count={baggage_scan_count}")
    # Scan statuses are valid
    expect("valid scan statuses", 
        BaggageScan.query.filter(BaggageScan.scan_status.in_(['scanned','loaded','transferred','delivered','at_risk','missing'])).count() == baggage_scan_count)
    # Baggage recovery: at least one recovery record exists
    recovery_count = BaggageRecovery.query.count()
    expect("baggage recovery seeded", recovery_count >= 1, f"count={recovery_count}")
    # Pending recovery exists for connection-risk bag
    expect("pending recovery exists", 
        BaggageRecovery.query.filter_by(recovery_status="pending").count() >= 1)

    print(f"Seed verification    : {len(checks)}/{len(checks)} checks passed")


if __name__ == "__main__":
    seed()

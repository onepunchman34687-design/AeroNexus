"""Build the operational dependency graph from real database relationships.

This module is deliberately separate from traversal: it loads one bounded
snapshot, exposes typed edges, and never writes. The cascade service decides how
far to walk and what to persist.
"""

from dataclasses import dataclass, field
from datetime import timedelta

from app.models import (
    Aircraft,
    BaggageTransfer,
    Booking,
    Crew,
    CrewAssignment,
    Flight,
    Gate,
)
from app.services import cascade_rules as rules


@dataclass
class NodeSpec:
    """A graph entity that an impact can be attached to."""

    key: str
    entity_type: str
    entity_id: int | None
    label: str
    context: dict = field(default_factory=dict)


@dataclass
class GraphEdge:
    """One evaluated dependency edge, with its evidence and projection."""

    child: NodeSpec
    relationship: str
    severity: str
    explanation: str
    pre_existing: bool
    rule: str
    projected_departure: object | None = None
    projected_arrival: object | None = None
    direct: bool = False


def flight_label(flight):
    return flight.flight_number


def gate_label(gate):
    return f"Gate {gate.gate_code}"


def aircraft_label(aircraft):
    return f"{aircraft.tail_number} · {aircraft.aircraft_type}"


def crew_label(crew):
    return f"{crew.crew_reference} · {crew.crew_name}"


class Snapshot:
    """All rows needed by one cascade run, loaded in bulk (no lazy loading)."""

    def __init__(self):
        self.flights = {}
        self.flights_by_number = {}
        self.gates = {}
        self.aircraft = {}
        self.crew = {}
        self.crew_by_reference = {}
        self.bookings = {}
        self.bookings_by_flight = {}
        self.baggage_by_incoming = {}
        self.assignments_by_flight = {}
        self.assignments_by_crew = {}
        self.flights_by_gate = {}
        self.flights_by_aircraft = {}

    @classmethod
    def load(cls):
        snap = cls()

        for gate in Gate.query.order_by(Gate.id).all():
            snap.gates[gate.id] = gate
        for aircraft in Aircraft.query.order_by(Aircraft.id).all():
            snap.aircraft[aircraft.id] = aircraft
        for crew in Crew.query.order_by(Crew.crew_reference).all():
            snap.crew[crew.id] = crew
            snap.crew_by_reference[crew.crew_reference] = crew

        for flight in Flight.query.order_by(
            Flight.scheduled_departure, Flight.flight_number
        ).all():
            snap.flights[flight.id] = flight
            snap.flights_by_number[flight.flight_number] = flight
            if flight.gate_id:
                snap.flights_by_gate.setdefault(flight.gate_id, []).append(flight)
            if flight.aircraft_id:
                snap.flights_by_aircraft.setdefault(flight.aircraft_id, []).append(
                    flight
                )

        for booking in Booking.query.order_by(Booking.booking_reference).all():
            snap.bookings[booking.id] = booking
            snap.bookings_by_flight.setdefault(booking.flight_id, []).append(booking)

        for transfer in BaggageTransfer.query.order_by(BaggageTransfer.id).all():
            snap.baggage_by_incoming.setdefault(
                transfer.incoming_flight_id, []
            ).append(transfer)

        for assignment in CrewAssignment.query.order_by(
            CrewAssignment.duty_start, CrewAssignment.id
        ).all():
            snap.assignments_by_flight.setdefault(
                assignment.flight_id, []
            ).append(assignment)
            snap.assignments_by_crew.setdefault(
                assignment.crew_id, []
            ).append(assignment)

        return snap

    def passenger_groups(self, incoming_flight_id):
        """Onward flight id -> bookings that connect from the incoming flight."""
        groups = {}
        for booking in self.bookings_by_flight.get(incoming_flight_id, []):
            if not booking.connecting_booking_id:
                continue
            onward = self.bookings.get(booking.connecting_booking_id)
            if onward is None:
                continue
            groups.setdefault(onward.flight_id, []).append(booking)
        return groups

    def baggage_groups(self, incoming_flight_id):
        groups = {}
        for transfer in self.baggage_by_incoming.get(incoming_flight_id, []):
            groups.setdefault(transfer.connecting_flight_id, []).append(transfer)
        return groups

    def next_rotation(self, flight):
        if not flight.aircraft_id:
            return None
        flights = self.flights_by_aircraft.get(flight.aircraft_id, [])
        for index, candidate in enumerate(flights):
            if candidate.id == flight.id:
                for following in flights[index + 1:]:
                    if following.scheduled_departure >= flight.scheduled_departure:
                        return following
                return None
        return None


def _baseline_gate_overlap(parent, other):
    parent_window = rules.occupancy_window(parent.scheduled_departure)
    other_window = rules.occupancy_window(other.scheduled_departure)
    return rules.overlap_minutes(*parent_window, *other_window)


def build_direct_edges(disruption, snapshot):
    """Map the persisted agent findings to depth-1 graph nodes.

    Direct impacts are evidence, not re-derived: the entity and count come from
    the same rows the agent already reported. Baseline re-evaluation is applied
    so a condition that existed before the disruption is marked pre-existing.
    """
    flight = disruption.flight
    edges = []
    if flight is None:
        return edges

    for impact in disruption.impacts:
        payload = impact.to_dict()
        agent = payload.get("agent_type")
        details = payload.get("details") or {}
        if payload.get("status") == "NORMAL":
            continue

        severity = payload.get("severity") or "low"
        finding = payload.get("impact_description") or ""
        agent_name = payload.get("agent") or agent

        if agent_name == "Gate Management Agent":
            gate = snapshot.gates.get(flight.gate_id) if flight.gate_id else None
            other_number = details.get("conflicting_flight")
            other = snapshot.flights_by_number.get(other_number) if other_number else None
            if gate is None or other is None:
                continue
            edges.append(
                GraphEdge(
                    child=NodeSpec(
                        key=f"gate:{gate.id}",
                        entity_type="gate",
                        entity_id=gate.id,
                        label=gate_label(gate),
                        context={
                            "parent_flight_id": flight.id,
                            "projected_departure": flight.estimated_departure,
                        },
                    ),
                    relationship="gate_assignment",
                    severity=severity,
                    explanation=finding,
                    pre_existing=_baseline_gate_overlap(flight, other) > 0,
                    rule="gate_conflict",
                    direct=True,
                )
            )

        elif agent_name == "Passenger Impact Agent":
            for onward_id, bookings in snapshot.passenger_groups(flight.id).items():
                onward = snapshot.flights.get(onward_id)
                if onward is None or not bookings:
                    continue
                edges.append(
                    GraphEdge(
                        child=NodeSpec(
                            key=f"passenger_group:{flight.flight_number}:{onward.flight_number}",
                            entity_type="passenger_group",
                            entity_id=None,
                            label=f"{len(bookings)} connecting passengers",
                            context={
                                "incoming_flight_id": flight.id,
                                "onward_flight_id": onward.id,
                                "passenger_count": len(bookings),
                                "projected_arrival": flight.estimated_arrival,
                            },
                        ),
                        relationship="passenger_connection",
                        severity=severity,
                        explanation=finding,
                        pre_existing=rules.connection_shortfall_minutes(
                            flight.scheduled_arrival, onward.scheduled_departure
                        )
                        > 0,
                        rule="passenger_connection",
                        direct=True,
                    )
                )

        elif agent_name == "Baggage Management Agent":
            for onward_id, transfers in snapshot.baggage_groups(flight.id).items():
                onward = snapshot.flights.get(onward_id)
                if onward is None or not transfers:
                    continue
                scheduled = min(
                    transfer.scheduled_transfer_time for transfer in transfers
                )
                edges.append(
                    GraphEdge(
                        child=NodeSpec(
                            key=f"baggage_group:{flight.flight_number}:{onward.flight_number}",
                            entity_type="baggage_group",
                            entity_id=None,
                            label=f"{len(transfers)} baggage transfers",
                            context={
                                "incoming_flight_id": flight.id,
                                "onward_flight_id": onward.id,
                                "transfer_count": len(transfers),
                                "scheduled_transfer_time": scheduled,
                                "projected_arrival": flight.estimated_arrival,
                            },
                        ),
                        relationship="baggage_transfer",
                        severity=severity,
                        explanation=finding,
                        pre_existing=scheduled
                        < rules.AT_RISK_THRESHOLD_MINUTES,
                        rule="baggage_transfer",
                        direct=True,
                    )
                )

        elif agent_name == "Crew Management Agent":
            for item in details.get("affected_crew") or []:
                crew = snapshot.crew_by_reference.get(item.get("crew_reference"))
                if crew is None:
                    continue
                assignments = snapshot.assignments_by_flight.get(flight.id, [])
                baseline_hours = 0.0
                for assignment in assignments:
                    if assignment.crew_id == crew.id:
                        baseline_hours = rules.duty_hours(
                            assignment.duty_start, assignment.duty_end
                        )
                edges.append(
                    GraphEdge(
                        child=NodeSpec(
                            key=f"crew:{crew.id}",
                            entity_type="crew",
                            entity_id=crew.id,
                            label=crew_label(crew),
                            context={
                                "crew_id": crew.id,
                                "flight_id": flight.id,
                                "projected_arrival": flight.estimated_arrival,
                            },
                        ),
                        relationship="crew_duty",
                        severity=severity,
                        explanation=(
                            f"{crew.crew_reference} is projected at "
                            f"{item.get('total_duty_hours')} duty hours against the "
                            f"{item.get('limit_hours')}-hour limit."
                        ),
                        pre_existing=baseline_hours > rules.DUTY_LIMIT_HOURS,
                        rule="crew_duty",
                        direct=True,
                    )
                )

    edges.sort(key=lambda edge: (rules.RELATIONSHIP_ORDER.get(edge.relationship, 99), edge.child.key))
    return edges


class GraphIndex:
    """Evaluates outgoing dependency edges for one node, deterministically."""

    def __init__(self, snapshot):
        self.snapshot = snapshot
        self.evaluated = 0
        self.skipped = []
        self._skipped_seen = set()

    def _evaluate(self):
        self.evaluated += 1

    def _skip(self, rule, reason):
        key = (rule, reason)
        if key in self._skipped_seen:
            return
        self._skipped_seen.add(key)
        self.skipped.append({"rule": rule, "reason": reason})

    def edges_from(self, node):
        handler = {
            "flight": self._flight_edges,
            "aircraft": self._aircraft_edges,
            "gate": self._gate_edges,
            "passenger_group": self._passenger_edges,
            "baggage_group": self._baggage_edges,
            "crew": self._crew_edges,
        }.get(node.entity_type)
        if handler is None:
            return []
        edges = handler(node) or []
        edges.sort(key=lambda edge: (rules.RELATIONSHIP_ORDER.get(edge.relationship, 99), edge.child.key))
        return edges

    # -- Flight -> aircraft assignment -> next rotation ---------------------
    def _flight_edges(self, node):
        flight = self.snapshot.flights.get(node.entity_id)
        if flight is None:
            return []
        if not flight.aircraft_id:
            self._skip("aircraft_rotation", "flight has no aircraft assigned")
            return []
        aircraft = self.snapshot.aircraft.get(flight.aircraft_id)
        if aircraft is None:
            self._skip("aircraft_rotation", "assigned aircraft row is missing")
            return []
        next_flight = self.snapshot.next_rotation(flight)
        if next_flight is None:
            self._skip("aircraft_rotation", "no later flight for this aircraft")
            return []

        self._evaluate()
        projected_arrival = node.projected_arrival or flight.estimated_arrival

        if flight.status == "cancelled":
            return [
                GraphEdge(
                    child=NodeSpec(
                        key=f"aircraft:{aircraft.id}",
                        entity_type="aircraft",
                        entity_id=aircraft.id,
                        label=aircraft_label(aircraft),
                        context={
                            "aircraft_id": aircraft.id,
                            "tail_number": aircraft.tail_number,
                            "next_flight_id": next_flight.id,
                            "unavailable": True,
                            "slip": 0,
                            "baseline_slip": 0,
                            "min_turnaround": aircraft.min_turnaround_minutes,
                        },
                    ),
                    relationship="aircraft_assignment",
                    severity="critical",
                    explanation=rules.unavailable_rotation_explanation(
                        flight.flight_number,
                        aircraft.tail_number,
                        next_flight.flight_number,
                    ),
                    pre_existing=False,
                    rule="aircraft_rotation",
                    direct=False,
                )
            ]

        slip = rules.turnaround_slip_minutes(
            projected_arrival,
            next_flight.scheduled_departure,
            aircraft.min_turnaround_minutes,
        )
        if slip <= 0:
            self._skip("aircraft_rotation", "turnaround buffer is sufficient")
            return []

        baseline_slip = rules.turnaround_slip_minutes(
            flight.scheduled_arrival,
            next_flight.scheduled_departure,
            aircraft.min_turnaround_minutes,
        )
        return [
            GraphEdge(
                child=NodeSpec(
                    key=f"aircraft:{aircraft.id}",
                    entity_type="aircraft",
                    entity_id=aircraft.id,
                    label=aircraft_label(aircraft),
                    context={
                        "aircraft_id": aircraft.id,
                        "tail_number": aircraft.tail_number,
                        "next_flight_id": next_flight.id,
                        "unavailable": False,
                        "slip": slip,
                        "baseline_slip": baseline_slip,
                        "min_turnaround": aircraft.min_turnaround_minutes,
                        "parent_projected_arrival": projected_arrival,
                    },
                ),
                relationship="aircraft_assignment",
                severity=rules.turnaround_severity(slip),
                explanation=(
                    f"{flight.flight_number} is operated by {aircraft.tail_number}; "
                    f"its next rotation is {next_flight.flight_number} at "
                    f"{rules.hhmm(next_flight.scheduled_departure)}."
                ),
                pre_existing=baseline_slip > 0,
                rule="aircraft_rotation",
                direct=False,
            )
        ]

    def _aircraft_edges(self, node):
        context = node.context
        next_flight = self.snapshot.flights.get(context.get("next_flight_id"))
        if next_flight is None:
            self._skip("aircraft_rotation", "next rotation flight is missing")
            return []
        self._evaluate()

        if context.get("unavailable"):
            return [
                GraphEdge(
                    child=NodeSpec(
                        key=f"flight:{next_flight.id}",
                        entity_type="flight",
                        entity_id=next_flight.id,
                        label=flight_label(next_flight),
                    ),
                    relationship="aircraft_rotation",
                    severity="critical",
                    explanation=rules.unavailable_rotation_explanation(
                        "The inbound flight",
                        context.get("tail_number", "the aircraft"),
                        next_flight.flight_number,
                    ),
                    pre_existing=False,
                    rule="aircraft_rotation",
                    direct=False,
                )
            ]

        slip = int(context.get("slip") or 0)
        projected_departure = next_flight.scheduled_departure + timedelta(
            minutes=slip
        )
        projected_arrival = next_flight.scheduled_arrival + timedelta(minutes=slip)
        return [
            GraphEdge(
                child=NodeSpec(
                    key=f"flight:{next_flight.id}",
                    entity_type="flight",
                    entity_id=next_flight.id,
                    label=flight_label(next_flight),
                ),
                relationship="aircraft_rotation",
                severity=rules.turnaround_severity(slip),
                explanation=rules.rotation_explanation(
                    "The inbound flight",
                    context.get("tail_number", "the aircraft"),
                    next_flight.flight_number,
                    context.get("parent_projected_arrival") or projected_arrival,
                    context.get("min_turnaround", 45),
                    projected_departure,
                    slip,
                ),
                pre_existing=int(context.get("baseline_slip") or 0) > 0,
                rule="aircraft_rotation",
                projected_departure=projected_departure,
                projected_arrival=projected_arrival,
                direct=False,
            )
        ]

    # -- Gate -> conflicting flight ----------------------------------------
    def _gate_edges(self, node):
        gate = self.snapshot.gates.get(node.entity_id)
        parent = self.snapshot.flights.get(node.context.get("parent_flight_id"))
        if gate is None or parent is None:
            return []
        parent_departure = (
            node.context.get("projected_departure") or parent.estimated_departure
        )
        parent_window = rules.occupancy_window(parent_departure)
        others = [
            flight
            for flight in self.snapshot.flights_by_gate.get(gate.id, [])
            if flight.id != parent.id
        ]
        if not others:
            self._skip("gate_conflict", "no other flight uses this gate")
            return []

        edges = []
        for other in others:
            if other.scheduled_departure.date() != parent.scheduled_departure.date():
                continue
            self._evaluate()
            other_window = rules.occupancy_window(other.estimated_departure)
            overlap = rules.overlap_minutes(*parent_window, *other_window)
            if overlap <= 0:
                continue
            baseline = _baseline_gate_overlap(parent, other)
            edges.append(
                GraphEdge(
                    child=NodeSpec(
                        key=f"flight:{other.id}",
                        entity_type="flight",
                        entity_id=other.id,
                        label=flight_label(other),
                    ),
                    relationship="gate_conflict",
                    severity=rules.gate_severity(overlap),
                    explanation=rules.gate_explanation(
                        parent.flight_number,
                        other.flight_number,
                        gate.gate_code,
                        parent_window,
                        other_window,
                        overlap,
                    ),
                    pre_existing=baseline > 0,
                    rule="gate_conflict",
                    direct=False,
                )
            )
        if not edges:
            self._skip("gate_conflict", "occupancy windows do not overlap")
        return edges

    # -- Passenger group -> onward flight ----------------------------------
    def _passenger_edges(self, node):
        incoming = self.snapshot.flights.get(node.context.get("incoming_flight_id"))
        onward = self.snapshot.flights.get(node.context.get("onward_flight_id"))
        if incoming is None or onward is None:
            self._skip("passenger_connection", "connection flight is missing")
            return []
        bookings = self.snapshot.passenger_groups(incoming.id).get(onward.id, [])
        if not bookings:
            self._skip("passenger_connection", "no connecting bookings on record")
            return []

        self._evaluate()
        count = len(bookings)
        arrival = node.context.get("projected_arrival") or incoming.estimated_arrival

        if incoming.status == "cancelled":
            return [
                GraphEdge(
                    child=NodeSpec(
                        key=f"flight:{onward.id}",
                        entity_type="flight",
                        entity_id=onward.id,
                        label=flight_label(onward),
                    ),
                    relationship="passenger_connection",
                    severity="critical",
                    explanation=(
                        f"{incoming.flight_number} is cancelled; all {count} "
                        f"connection booking(s) to {onward.flight_number} cannot be made."
                    ),
                    pre_existing=False,
                    rule="passenger_connection",
                    direct=False,
                )
            ]

        shortfall = rules.connection_shortfall_minutes(
            arrival, onward.estimated_departure
        )
        if shortfall <= 0:
            self._skip("passenger_connection", "connection buffer is sufficient")
            return []

        baseline = rules.connection_shortfall_minutes(
            incoming.scheduled_arrival, onward.scheduled_departure
        )
        return [
            GraphEdge(
                child=NodeSpec(
                    key=f"flight:{onward.id}",
                    entity_type="flight",
                    entity_id=onward.id,
                    label=flight_label(onward),
                ),
                relationship="passenger_connection",
                severity=rules.connection_severity(shortfall),
                explanation=rules.connection_explanation(
                    incoming.flight_number,
                    onward.flight_number,
                    count,
                    arrival,
                    onward.estimated_departure,
                ),
                pre_existing=baseline > 0,
                rule="passenger_connection",
                direct=False,
            )
        ]

    # -- Baggage group -> onward flight ------------------------------------
    def _baggage_edges(self, node):
        incoming = self.snapshot.flights.get(node.context.get("incoming_flight_id"))
        onward = self.snapshot.flights.get(node.context.get("onward_flight_id"))
        if incoming is None or onward is None:
            self._skip("baggage_transfer", "transfer flight is missing")
            return []
        transfers = self.snapshot.baggage_groups(incoming.id).get(onward.id, [])
        if not transfers:
            self._skip("baggage_transfer", "no baggage transfers on record")
            return []

        self._evaluate()
        count = len(transfers)
        scheduled = int(
            node.context.get("scheduled_transfer_time")
            or min(transfer.scheduled_transfer_time for transfer in transfers)
        )

        if incoming.status == "cancelled":
            return [
                GraphEdge(
                    child=NodeSpec(
                        key=f"flight:{onward.id}",
                        entity_type="flight",
                        entity_id=onward.id,
                        label=flight_label(onward),
                    ),
                    relationship="baggage_transfer",
                    severity="high",
                    explanation=(
                        f"All {count} baggage transfer(s) to {onward.flight_number} "
                        f"cannot be made: {incoming.flight_number} is cancelled. "
                        "No bag is treated as lost."
                    ),
                    pre_existing=False,
                    rule="baggage_transfer",
                    direct=False,
                )
            ]

        projected_arrival = (
            node.context.get("projected_arrival") or incoming.estimated_arrival
        )
        delay = max(
            0, rules.minutes_between(incoming.scheduled_arrival, projected_arrival)
        )
        remaining = rules.baggage_remaining_minutes(scheduled, delay)
        if remaining >= rules.AT_RISK_THRESHOLD_MINUTES:
            self._skip("baggage_transfer", "transfer window is sufficient")
            return []

        impossible = remaining <= 0
        return [
            GraphEdge(
                child=NodeSpec(
                    key=f"flight:{onward.id}",
                    entity_type="flight",
                    entity_id=onward.id,
                    label=flight_label(onward),
                ),
                relationship="baggage_transfer",
                severity=rules.baggage_severity(remaining, impossible),
                explanation=rules.baggage_explanation(
                    count, scheduled, delay, remaining, onward.flight_number
                ),
                pre_existing=scheduled < rules.AT_RISK_THRESHOLD_MINUTES,
                rule="baggage_transfer",
                direct=False,
            )
        ]

    # -- Crew -> later flight (dormant unless a crew has two assignments) ---
    def _crew_edges(self, node):
        crew = self.snapshot.crew.get(node.context.get("crew_id"))
        current = self.snapshot.flights.get(node.context.get("flight_id"))
        if crew is None or current is None:
            return []
        later = []
        for assignment in self.snapshot.assignments_by_crew.get(crew.id, []):
            if assignment.flight_id == current.id:
                continue
            if assignment.assignment_status != "active":
                continue
            next_flight = self.snapshot.flights.get(assignment.flight_id)
            if next_flight and next_flight.scheduled_departure > current.scheduled_departure:
                later.append(next_flight)
        if not later:
            self._skip("crew_rotation", "no later flight for this crew")
            return []

        self._evaluate()
        next_flight = min(later, key=lambda flight: flight.scheduled_departure)
        arrival = node.context.get("projected_arrival") or current.estimated_arrival
        buffer_ok = (
            current.status != "cancelled"
            and rules.minutes_between(
                arrival + timedelta(minutes=rules.CREW_REPORT_BUFFER_MINUTES),
                next_flight.scheduled_departure,
            )
            >= 0
        )
        if buffer_ok:
            self._skip("crew_rotation", "crew report buffer is sufficient")
            return []

        baseline_ok = rules.minutes_between(
            current.scheduled_arrival
            + timedelta(minutes=rules.CREW_REPORT_BUFFER_MINUTES),
            next_flight.scheduled_departure,
        ) >= 0
        return [
            GraphEdge(
                child=NodeSpec(
                    key=f"flight:{next_flight.id}",
                    entity_type="flight",
                    entity_id=next_flight.id,
                    label=flight_label(next_flight),
                ),
                relationship="crew_rotation",
                severity="high",
                explanation=rules.crew_rotation_explanation(
                    crew.crew_reference,
                    current.flight_number,
                    next_flight.flight_number,
                    arrival,
                    next_flight.scheduled_departure,
                ),
                pre_existing=not baseline_ok,
                rule="crew_rotation",
                direct=False,
            )
        ]

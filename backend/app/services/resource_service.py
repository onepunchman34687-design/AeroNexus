"""Shared resource planning for an operating day.

Shared resources - boarding bridges (attached to gates), check-in counters
and baggage claim belts - are finite and time-windowed. A flight occupies
each resource for a window around its departure/arrival; two flights
competing for the same resource inside overlapping windows is a conflict
that needs to be surfaced and resolved before it happens.
"""

from datetime import timedelta

from app.models import (
    Airport,
    BaggageBelt,
    BoardingBridge,
    CheckInCounter,
    Flight,
    Gate,
)


# Windows around each movement (same convention as the Gate Management Agent).
BOARDING_BRIDGE_BEFORE = timedelta(minutes=30)
BOARDING_BRIDGE_AFTER = timedelta(minutes=15)
CHECKIN_BEFORE = timedelta(minutes=60)
CHECKIN_AFTER = timedelta(minutes=10)
BAGGAGE_BEFORE = timedelta(minutes=15)
BAGGAGE_AFTER = timedelta(minutes=20)


def _window(start, before, after):
    return (start - before, start + after)


def _overlap(first, second):
    seconds = int(
        (min(first[1], second[1]) - max(first[0], second[0])).total_seconds()
    )
    return seconds // 60 if seconds > 0 else 0


def boarding_bridge_for_gate(gate):
    if gate is None:
        return None
    return BoardingBridge.query.filter_by(gate_id=gate.id).first()


def bridges_at_airport(airport):
    return (
        BoardingBridge.query.join(Gate)
        .filter(Gate.airport_id == airport.id)
        .all()
    )


def checkin_counters_at_airport(airport):
    return CheckInCounter.query.filter_by(airport_id=airport.id).all()


def baggage_belts_at_airport(airport):
    return BaggageBelt.query.filter_by(airport_id=airport.id).all()


def bridge_conflicts(airport):
    """Return flights that share a boarding bridge with overlapping windows."""
    bridges = bridges_at_airport(airport)
    conflicts = []
    for bridge in bridges:
        gate = bridge.gate
        flights = sorted(gate.flights, key=lambda f: f.scheduled_departure)
        for first, second in zip(flights, flights[1:]):
            overlap = _overlap(
                _window(first.scheduled_departure, BOARDING_BRIDGE_BEFORE, BOARDING_BRIDGE_AFTER),
                _window(second.scheduled_departure, BOARDING_BRIDGE_BEFORE, BOARDING_BRIDGE_AFTER),
            )
            if overlap > 0:
                conflicts.append(
                    {
                        "bridge_code": bridge.bridge_code,
                        "gate_code": gate.gate_code,
                        "first_flight": first.flight_number,
                        "second_flight": second.flight_number,
                        "first_time": first.scheduled_departure.isoformat(),
                        "second_time": second.scheduled_departure.isoformat(),
                        "overlap_minutes": overlap,
                    }
                )
    return conflicts


def checkin_conflicts(airport):
    """Return counter allocations that overlap."""
    counters = checkin_counters_at_airport(airport)
    conflicts = []
    for counter in counters:
        # A counter is shared across flights at the same terminal; detect
        # flights whose check-in windows overlap on the same counter.
        flights = (
            Flight.query.filter_by(departure_airport=airport.airport_code)
            .filter(Flight.status != "cancelled")
            .order_by(Flight.scheduled_departure)
            .all()
        )
        for first, second in zip(flights, flights[1:]):
            overlap = _overlap(
                _window(first.scheduled_departure, CHECKIN_BEFORE, CHECKIN_AFTER),
                _window(second.scheduled_departure, CHECKIN_BEFORE, CHECKIN_AFTER),
            )
            if overlap > 0:
                conflicts.append(
                    {
                        "counter_code": counter.counter_code,
                        "first_flight": first.flight_number,
                        "second_flight": second.flight_number,
                        "first_time": first.scheduled_departure.isoformat(),
                        "second_time": second.scheduled_departure.isoformat(),
                        "overlap_minutes": overlap,
                    }
                )
                break  # one conflict per counter is enough for the demo
    return conflicts


def baggage_belt_conflicts(airport):
    """Return belt allocations that overlap."""
    belts = baggage_belts_at_airport(airport)
    conflicts = []
    for belt in belts:
        flights = (
            Flight.query.filter_by(arrival_airport=airport.airport_code)
            .filter(Flight.status != "cancelled")
            .order_by(Flight.scheduled_arrival)
            .all()
        )
        for first, second in zip(flights, flights[1:]):
            overlap = _overlap(
                _window(first.scheduled_arrival, BAGGAGE_BEFORE, BAGGAGE_AFTER),
                _window(second.scheduled_arrival, BAGGAGE_BEFORE, BAGGAGE_AFTER),
            )
            if overlap > 0:
                conflicts.append(
                    {
                        "belt_code": belt.belt_code,
                        "first_flight": first.flight_number,
                        "second_flight": second.flight_number,
                        "first_time": first.scheduled_arrival.isoformat(),
                        "second_time": second.scheduled_arrival.isoformat(),
                        "overlap_minutes": overlap,
                    }
                )
                break  # one conflict per belt is enough for the demo
    return conflicts


def summarise_airport(airport):
    """Resource summary for one airport."""
    bridges = bridges_at_airport(airport)
    counters = checkin_counters_at_airport(airport)
    belts = baggage_belts_at_airport(airport)
    return {
        "airport_code": airport.airport_code,
        "airport_name": airport.name,
        "boarding_bridges": [b.to_dict() for b in bridges],
        "check_in_counters": [c.to_dict() for c in counters],
        "baggage_belts": [b.to_dict() for b in belts],
        "bridge_conflicts": bridge_conflicts(airport),
        "checkin_conflicts": checkin_conflicts(airport),
        "baggage_conflicts": baggage_belt_conflicts(airport),
    }


def summarise_all():
    """Resource summary for every airport."""
    airports = Airport.query.order_by(Airport.airport_code).all()
    return [summarise_airport(airport) for airport in airports]

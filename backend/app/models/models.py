"""AeroNexus database models - 14 tables.

Schema notes (see docs/architecture.md):
  * All datetimes are stored naive and in IST wall-clock time
    (demo date 2025-08-15) so connection-risk maths is stable.
  * `flights.gate_id` is the DEPARTURE gate and always belongs to
    `flights.airport_id` (the home/departure airport) when a gate exists.
  * Every CHECK constraint below is valid both in SQLite and PostgreSQL.
"""

import json

from flask_sqlalchemy import SQLAlchemy

from app.services.clock import now_ist

db = SQLAlchemy()


def iso(value):
    """Serialize a datetime to a full ISO string, or None."""
    return value.isoformat() if value else None


# ---------------------------------------------------------------------------
# 1. airports
# ---------------------------------------------------------------------------
class Airport(db.Model):
    __tablename__ = "airports"

    id = db.Column(db.Integer, primary_key=True)
    airport_code = db.Column(db.String(10), unique=True, nullable=False)
    name = db.Column(db.String(100), nullable=False)
    city = db.Column(db.String(100), nullable=False)
    country = db.Column(db.String(100), nullable=False)

    gates = db.relationship("Gate", back_populates="airport")
    flights = db.relationship("Flight", back_populates="airport")

    def to_dict(self):
        return {
            "id": self.id,
            "airport_code": self.airport_code,
            "name": self.name,
            "city": self.city,
            "country": self.country,
        }

    def to_summary(self):
        """Airport plus live gate/flight counts (dashboard and airports list)."""
        return {
            **self.to_dict(),
            "gates": len(self.gates),
            "available_gates": sum(
                1 for gate in self.gates if gate.status == "available"
            ),
            "flights": len(self.flights),
        }


# ---------------------------------------------------------------------------
# 2. gates
# ---------------------------------------------------------------------------
class Gate(db.Model):
    __tablename__ = "gates"
    __table_args__ = (
        db.CheckConstraint(
            "status IN ('available', 'occupied', 'maintenance', 'closed')",
            name="ck_gate_status",
        ),
        db.UniqueConstraint("airport_id", "gate_code", name="uq_gate_airport_code"),
    )

    id = db.Column(db.Integer, primary_key=True)
    airport_id = db.Column(db.Integer, db.ForeignKey("airports.id"), nullable=False)
    gate_code = db.Column(db.String(10), nullable=False)
    terminal = db.Column(db.String(10))
    status = db.Column(db.String(20), default="available", nullable=False)

    airport = db.relationship("Airport", back_populates="gates")
    flights = db.relationship("Flight", back_populates="gate")

    def to_dict(self):
        return {
            "id": self.id,
            "airport_id": self.airport_id,
            "airport_code": self.airport.airport_code if self.airport else None,
            "gate_code": self.gate_code,
            "terminal": self.terminal,
            "status": self.status,
        }


# ---------------------------------------------------------------------------
# 3. aircraft (V2) - one physical airframe, its type and minimum turnaround.
# ---------------------------------------------------------------------------
class Aircraft(db.Model):
    __tablename__ = "aircraft"

    id = db.Column(db.Integer, primary_key=True)
    tail_number = db.Column(db.String(20), unique=True, nullable=False)
    aircraft_type = db.Column(db.String(50), nullable=False)
    min_turnaround_minutes = db.Column(db.Integer, default=45, nullable=False)

    flights = db.relationship("Flight", back_populates="aircraft")

    def to_dict(self):
        return {
            "id": self.id,
            "tail_number": self.tail_number,
            "aircraft_type": self.aircraft_type,
            "min_turnaround_minutes": self.min_turnaround_minutes,
        }


# ---------------------------------------------------------------------------
# 4. flights
# ---------------------------------------------------------------------------
class Flight(db.Model):
    __tablename__ = "flights"
    __table_args__ = (
        db.CheckConstraint(
            "status IN ('scheduled', 'boarding', 'departed', 'arrived', "
            "'delayed', 'cancelled')",
            name="ck_flight_status",
        ),
    )

    id = db.Column(db.Integer, primary_key=True)
    flight_number = db.Column(db.String(20), unique=True, nullable=False)
    airline = db.Column(db.String(100), nullable=False)
    # Home airport for this record (the departure airport when we manage it).
    airport_id = db.Column(db.Integer, db.ForeignKey("airports.id"), nullable=False)
    departure_airport = db.Column(db.String(10), nullable=False)
    arrival_airport = db.Column(db.String(10), nullable=False)
    scheduled_departure = db.Column(db.DateTime, nullable=False)
    estimated_departure = db.Column(db.DateTime, nullable=False)
    scheduled_arrival = db.Column(db.DateTime, nullable=False)
    estimated_arrival = db.Column(db.DateTime, nullable=False)
    gate_id = db.Column(db.Integer, db.ForeignKey("gates.id"), nullable=True)
    aircraft_id = db.Column(
        db.Integer, db.ForeignKey("aircraft.id"), nullable=True
    )
    status = db.Column(db.String(20), default="scheduled", nullable=False)
    passenger_count = db.Column(db.Integer, default=0, nullable=False)

    airport = db.relationship("Airport", back_populates="flights")
    gate = db.relationship("Gate", back_populates="flights")
    aircraft = db.relationship("Aircraft", back_populates="flights")
    bookings = db.relationship(
        "Booking", back_populates="flight", cascade="all, delete-orphan"
    )
    crew_assignments = db.relationship(
        "CrewAssignment",
        back_populates="flight",
        foreign_keys="CrewAssignment.flight_id",
        cascade="all, delete-orphan",
    )
    disruptions = db.relationship("Disruption", back_populates="flight")

    def to_dict(self):
        return {
            "id": self.id,
            "flight_number": self.flight_number,
            "airline": self.airline,
            "airport_id": self.airport_id,
            "departure_airport": self.departure_airport,
            "arrival_airport": self.arrival_airport,
            "route": f"{self.departure_airport} → {self.arrival_airport}",
            "scheduled_departure": iso(self.scheduled_departure),
            "estimated_departure": iso(self.estimated_departure),
            "scheduled_arrival": iso(self.scheduled_arrival),
            "estimated_arrival": iso(self.estimated_arrival),
            "gate_id": self.gate_id,
            "gate_code": self.gate.gate_code if self.gate else None,
            "aircraft_id": self.aircraft_id,
            "aircraft_tail": self.aircraft.tail_number if self.aircraft else None,
            "aircraft_type": (
                self.aircraft.aircraft_type if self.aircraft else None
            ),
            "status": self.status,
            "passenger_count": self.passenger_count,
        }


# ---------------------------------------------------------------------------
# 4. passengers
# ---------------------------------------------------------------------------
class Passenger(db.Model):
    __tablename__ = "passengers"

    id = db.Column(db.Integer, primary_key=True)
    passenger_reference = db.Column(db.String(20), unique=True, nullable=False)
    passenger_name = db.Column(db.String(100), nullable=False)
    contact_reference = db.Column(db.String(100))

    bookings = db.relationship(
        "Booking", back_populates="passenger", cascade="all, delete-orphan"
    )
    baggage_transfers = db.relationship(
        "BaggageTransfer", back_populates="passenger", cascade="all, delete-orphan"
    )

    def to_dict(self):
        return {
            "id": self.id,
            "passenger_reference": self.passenger_reference,
            "passenger_name": self.passenger_name,
            "contact_reference": self.contact_reference,
        }


# ---------------------------------------------------------------------------
# 5. bookings
# ---------------------------------------------------------------------------
class Booking(db.Model):
    __tablename__ = "bookings"
    __table_args__ = (
        db.CheckConstraint(
            "booking_status IN ('confirmed', 'cancelled', 'checked_in', 'boarded')",
            name="ck_booking_status",
        ),
    )

    id = db.Column(db.Integer, primary_key=True)
    passenger_id = db.Column(
        db.Integer, db.ForeignKey("passengers.id"), nullable=False
    )
    flight_id = db.Column(db.Integer, db.ForeignKey("flights.id"), nullable=False)
    booking_reference = db.Column(db.String(20), unique=True, nullable=False)
    seat_number = db.Column(db.String(10))
    booking_status = db.Column(db.String(20), default="confirmed", nullable=False)
    # The onward booking this booking connects to (same passenger).
    connecting_booking_id = db.Column(
        db.Integer, db.ForeignKey("bookings.id"), nullable=True
    )

    passenger = db.relationship("Passenger", back_populates="bookings")
    flight = db.relationship("Flight", back_populates="bookings")
    connecting_booking = db.relationship(
        "Booking",
        remote_side=[id],
        foreign_keys=[connecting_booking_id],
        backref=db.backref("connected_from", remote_side=[connecting_booking_id]),
    )

    def to_dict(self):
        return {
            "id": self.id,
            "passenger_id": self.passenger_id,
            "passenger_reference": (
                self.passenger.passenger_reference if self.passenger else None
            ),
            "passenger_name": self.passenger.passenger_name if self.passenger else None,
            "flight_id": self.flight_id,
            "flight_number": self.flight.flight_number if self.flight else None,
            "booking_reference": self.booking_reference,
            "seat_number": self.seat_number,
            "booking_status": self.booking_status,
            "connecting_booking_id": self.connecting_booking_id,
            "connecting_flight_number": (
                self.connecting_booking.flight.flight_number
                if self.connecting_booking and self.connecting_booking.flight
                else None
            ),
        }


# ---------------------------------------------------------------------------
# 6. crew
# ---------------------------------------------------------------------------
class Crew(db.Model):
    __tablename__ = "crew"
    __table_args__ = (
        db.CheckConstraint(
            "role IN ('pilot', 'co_pilot', 'flight_attendant', 'ground_crew')",
            name="ck_crew_role",
        ),
        db.CheckConstraint(
            "availability_status IN ('available', 'on_duty', 'rest_required', "
            "'unavailable')",
            name="ck_crew_availability",
        ),
    )

    id = db.Column(db.Integer, primary_key=True)
    crew_reference = db.Column(db.String(20), unique=True, nullable=False)
    crew_name = db.Column(db.String(100), nullable=False)
    role = db.Column(db.String(50), nullable=False)
    availability_status = db.Column(
        db.String(20), default="available", nullable=False
    )

    assignments = db.relationship("CrewAssignment", back_populates="crew")

    def to_dict(self):
        return {
            "id": self.id,
            "crew_reference": self.crew_reference,
            "crew_name": self.crew_name,
            "role": self.role,
            "availability_status": self.availability_status,
        }


# ---------------------------------------------------------------------------
# 7. crew_assignments
# ---------------------------------------------------------------------------
class CrewAssignment(db.Model):
    __tablename__ = "crew_assignments"
    __table_args__ = (
        db.CheckConstraint(
            "assignment_status IN ('active', 'completed', 'cancelled', 'conflict')",
            name="ck_crew_assignment_status",
        ),
    )

    id = db.Column(db.Integer, primary_key=True)
    crew_id = db.Column(db.Integer, db.ForeignKey("crew.id"), nullable=False)
    flight_id = db.Column(db.Integer, db.ForeignKey("flights.id"), nullable=False)
    duty_start = db.Column(db.DateTime, nullable=False)
    duty_end = db.Column(db.DateTime, nullable=False)
    assignment_status = db.Column(db.String(20), default="active", nullable=False)

    crew = db.relationship("Crew", back_populates="assignments")
    flight = db.relationship(
        "Flight", back_populates="crew_assignments", foreign_keys=[flight_id]
    )

    def to_dict(self):
        return {
            "id": self.id,
            "crew_id": self.crew_id,
            "crew_reference": self.crew.crew_reference if self.crew else None,
            "crew_name": self.crew.crew_name if self.crew else None,
            "role": self.crew.role if self.crew else None,
            "flight_id": self.flight_id,
            "flight_number": self.flight.flight_number if self.flight else None,
            "duty_start": iso(self.duty_start),
            "duty_end": iso(self.duty_end),
            "assignment_status": self.assignment_status,
        }


# ---------------------------------------------------------------------------
# 8. baggage_transfers
# ---------------------------------------------------------------------------
class BaggageTransfer(db.Model):
    __tablename__ = "baggage_transfers"
    __table_args__ = (
        db.CheckConstraint(
            "transfer_status IN ('pending', 'transferred', 'at_risk', 'failed')",
            name="ck_transfer_status",
        ),
    )

    id = db.Column(db.Integer, primary_key=True)
    passenger_id = db.Column(
        db.Integer, db.ForeignKey("passengers.id"), nullable=False
    )
    incoming_flight_id = db.Column(
        db.Integer, db.ForeignKey("flights.id"), nullable=False
    )
    connecting_flight_id = db.Column(
        db.Integer, db.ForeignKey("flights.id"), nullable=False
    )
    # Minutes available for the bag transfer between the two flights.
    scheduled_transfer_time = db.Column(db.Integer, nullable=False)
    transfer_status = db.Column(db.String(20), default="pending", nullable=False)

    passenger = db.relationship("Passenger", back_populates="baggage_transfers")
    incoming_flight = db.relationship(
        "Flight", foreign_keys=[incoming_flight_id]
    )
    connecting_flight = db.relationship(
        "Flight", foreign_keys=[connecting_flight_id]
    )

    def to_dict(self):
        return {
            "id": self.id,
            "passenger_id": self.passenger_id,
            "passenger_reference": (
                self.passenger.passenger_reference if self.passenger else None
            ),
            "incoming_flight_id": self.incoming_flight_id,
            "incoming_flight_number": (
                self.incoming_flight.flight_number if self.incoming_flight else None
            ),
            "connecting_flight_id": self.connecting_flight_id,
            "connecting_flight_number": (
                self.connecting_flight.flight_number
                if self.connecting_flight
                else None
            ),
            "scheduled_transfer_time": self.scheduled_transfer_time,
            "transfer_status": self.transfer_status,
        }


# ---------------------------------------------------------------------------
# 9. disruptions
# ---------------------------------------------------------------------------
class Disruption(db.Model):
    __tablename__ = "disruptions"

    id = db.Column(db.Integer, primary_key=True)
    flight_id = db.Column(db.Integer, db.ForeignKey("flights.id"), nullable=True)
    disruption_type = db.Column(db.String(50), nullable=False)
    description = db.Column(db.Text)
    delay_minutes = db.Column(db.Integer, default=0, nullable=False)
    severity = db.Column(db.String(20), default="low", nullable=False)
    status = db.Column(db.String(20), default="active", nullable=False)
    created_at = db.Column(db.DateTime, default=now_ist, nullable=False)

    flight = db.relationship("Flight", back_populates="disruptions")
    impacts = db.relationship(
        "DisruptionImpact",
        back_populates="disruption",
        cascade="all, delete-orphan",
        order_by="DisruptionImpact.id",
    )
    recovery_plans = db.relationship(
        "RecoveryPlan", back_populates="disruption", cascade="all, delete-orphan"
    )
    notifications = db.relationship(
        "NotificationLog", back_populates="disruption", cascade="all, delete-orphan"
    )
    # V2: one stored cascade snapshot per disruption (replace-on-rerun).
    cascade_run = db.relationship(
        "CascadeRun",
        back_populates="disruption",
        cascade="all, delete-orphan",
        uselist=False,
    )

    def to_dict(self):
        return {
            "id": self.id,
            "flight_id": self.flight_id,
            "flight_number": self.flight.flight_number if self.flight else None,
            "route": (
                f"{self.flight.departure_airport} → {self.flight.arrival_airport}"
                if self.flight
                else None
            ),
            "disruption_type": self.disruption_type,
            "description": self.description,
            "delay_minutes": self.delay_minutes,
            "severity": self.severity,
            "status": self.status,
            "created_at": iso(self.created_at),
        }


# ---------------------------------------------------------------------------
# 10. disruption_impacts
# ---------------------------------------------------------------------------
class DisruptionImpact(db.Model):
    __tablename__ = "disruption_impacts"

    id = db.Column(db.Integer, primary_key=True)
    disruption_id = db.Column(
        db.Integer, db.ForeignKey("disruptions.id"), nullable=False
    )
    agent_type = db.Column(db.String(50), nullable=False)
    affected_entity_type = db.Column(db.String(50))
    affected_entity_id = db.Column(db.Integer, nullable=True)
    impact_description = db.Column(db.Text)
    severity = db.Column(db.String(20))
    verified = db.Column(db.Boolean, default=False, nullable=False)
    # Agent envelope (status, structured details, source, timestamp) as JSON.
    # Additive, nullable, so the API can show exactly what the run produced.
    details_json = db.Column(db.Text)

    disruption = db.relationship("Disruption", back_populates="impacts")

    def agent_payload(self):
        if not self.details_json:
            return {}
        try:
            return json.loads(self.details_json)
        except (TypeError, ValueError):
            return {}

    def to_dict(self):
        payload = self.agent_payload()
        return {
            "id": self.id,
            "disruption_id": self.disruption_id,
            "agent_type": self.agent_type,
            "agent": payload.get("agent", self.agent_type),
            "status": payload.get("status", "WARNING"),
            "details": payload.get("details", {}),
            "source": payload.get("source"),
            "timestamp": payload.get("timestamp"),
            "affected_entity_type": self.affected_entity_type,
            "affected_entity_id": self.affected_entity_id,
            "impact_description": self.impact_description,
            "severity": self.severity,
            "verified": self.verified,
        }


# ---------------------------------------------------------------------------
# 11. recovery_plans
# ---------------------------------------------------------------------------
class RecoveryPlan(db.Model):
    __tablename__ = "recovery_plans"
    __table_args__ = (
        db.CheckConstraint(
            "generation_method IN ('groq_llm', 'deterministic_fallback')",
            name="ck_generation_method",
        ),
    )

    id = db.Column(db.Integer, primary_key=True)
    disruption_id = db.Column(
        db.Integer, db.ForeignKey("disruptions.id"), nullable=False
    )
    summary = db.Column(db.Text)
    generation_method = db.Column(db.String(50), nullable=False)
    status = db.Column(db.String(20), default="generated", nullable=False)
    created_at = db.Column(db.DateTime, default=now_ist, nullable=False)

    disruption = db.relationship("Disruption", back_populates="recovery_plans")
    actions = db.relationship(
        "RecoveryAction",
        back_populates="plan",
        cascade="all, delete-orphan",
        order_by="RecoveryAction.priority",
    )

    def to_dict(self):
        return {
            "id": self.id,
            "disruption_id": self.disruption_id,
            "summary": self.summary,
            "generation_method": self.generation_method,
            "status": self.status,
            "created_at": iso(self.created_at),
            "actions": [action.to_dict() for action in self.actions],
        }


# ---------------------------------------------------------------------------
# 12. recovery_actions
# ---------------------------------------------------------------------------
class RecoveryAction(db.Model):
    __tablename__ = "recovery_actions"

    id = db.Column(db.Integer, primary_key=True)
    recovery_plan_id = db.Column(
        db.Integer, db.ForeignKey("recovery_plans.id"), nullable=False
    )
    action_description = db.Column(db.Text, nullable=False)
    priority = db.Column(db.Integer, nullable=False)
    reason = db.Column(db.Text)
    department = db.Column(db.String(100))
    execution_status = db.Column(
        db.String(20), default="recommended", nullable=False
    )

    plan = db.relationship("RecoveryPlan", back_populates="actions")

    def to_dict(self):
        return {
            "id": self.id,
            "recovery_plan_id": self.recovery_plan_id,
            "action_description": self.action_description,
            "priority": self.priority,
            "reason": self.reason,
            "department": self.department,
            "execution_status": self.execution_status,
        }


# ---------------------------------------------------------------------------
# 15. cascade_runs (V2) - one deterministic propagation snapshot per disruption.
# ---------------------------------------------------------------------------
class CascadeRun(db.Model):
    __tablename__ = "cascade_runs"

    id = db.Column(db.Integer, primary_key=True)
    disruption_id = db.Column(
        db.Integer, db.ForeignKey("disruptions.id"), nullable=False, unique=True
    )
    root_flight_id = db.Column(
        db.Integer, db.ForeignKey("flights.id"), nullable=False
    )
    engine_version = db.Column(db.String(20), nullable=False)
    max_depth = db.Column(db.Integer, nullable=False)
    root_delay_minutes = db.Column(db.Integer, default=0, nullable=False)
    root_estimated_departure = db.Column(db.DateTime)
    stats_json = db.Column(db.Text)
    computed_at = db.Column(db.DateTime, default=now_ist, nullable=False)

    disruption = db.relationship("Disruption", back_populates="cascade_run")
    root_flight = db.relationship("Flight", foreign_keys=[root_flight_id])
    impacts = db.relationship(
        "CascadeImpact",
        back_populates="run",
        cascade="all, delete-orphan",
        order_by="CascadeImpact.depth, CascadeImpact.id",
    )

    def stats(self):
        if not self.stats_json:
            return {}
        try:
            return json.loads(self.stats_json)
        except (TypeError, ValueError):
            return {}

    def to_dict(self):
        return {
            "id": self.id,
            "disruption_id": self.disruption_id,
            "root_flight_id": self.root_flight_id,
            "root_flight_number": (
                self.root_flight.flight_number if self.root_flight else None
            ),
            "engine_version": self.engine_version,
            "max_depth": self.max_depth,
            "root_delay_minutes": self.root_delay_minutes,
            "root_estimated_departure": iso(self.root_estimated_departure),
            "computed_at": iso(self.computed_at),
            "stats": self.stats(),
            "impacts": [impact.to_dict() for impact in self.impacts],
        }


# ---------------------------------------------------------------------------
# 16. cascade_impacts (V2) - one merged node per affected entity per run.
# ---------------------------------------------------------------------------
class CascadeImpact(db.Model):
    __tablename__ = "cascade_impacts"
    __table_args__ = (
        db.UniqueConstraint(
            "run_id", "entity_key", name="uq_cascade_run_entity"
        ),
    )

    id = db.Column(db.Integer, primary_key=True)
    run_id = db.Column(
        db.Integer, db.ForeignKey("cascade_runs.id"), nullable=False
    )
    entity_key = db.Column(db.String(120), nullable=False)
    entity_type = db.Column(db.String(30), nullable=False)
    entity_id = db.Column(db.Integer, nullable=True)
    label = db.Column(db.String(120), nullable=False)
    depth = db.Column(db.Integer, nullable=False)
    kind = db.Column(db.String(20), nullable=False)
    rule = db.Column(db.String(50))
    severity = db.Column(db.String(20), nullable=False)
    verified = db.Column(db.Boolean, default=True, nullable=False)
    pre_existing = db.Column(db.Boolean, default=False, nullable=False)
    explanation = db.Column(db.Text)
    projected_departure = db.Column(db.DateTime, nullable=True)
    projected_arrival = db.Column(db.DateTime, nullable=True)
    causes_json = db.Column(db.Text)

    run = db.relationship("CascadeRun", back_populates="impacts")

    def causes(self):
        if not self.causes_json:
            return []
        try:
            return json.loads(self.causes_json)
        except (TypeError, ValueError):
            return []

    def to_dict(self):
        return {
            "id": self.id,
            "run_id": self.run_id,
            "entity_key": self.entity_key,
            "entity_type": self.entity_type,
            "entity_id": self.entity_id,
            "label": self.label,
            "depth": self.depth,
            "kind": self.kind,
            "rule": self.rule,
            "severity": self.severity,
            "verified": self.verified,
            "pre_existing": self.pre_existing,
            "caused_by_disruption": not self.pre_existing,
            "explanation": self.explanation,
            "projected_departure": iso(self.projected_departure),
            "projected_arrival": iso(self.projected_arrival),
            "causes": self.causes(),
        }


# ---------------------------------------------------------------------------
# 13. activity_log
# ---------------------------------------------------------------------------
class ActivityLog(db.Model):
    __tablename__ = "activity_log"

    id = db.Column(db.Integer, primary_key=True)
    event_type = db.Column(db.String(50), nullable=False)
    event_description = db.Column(db.Text, nullable=False)
    source_agent = db.Column(db.String(100))
    severity = db.Column(db.String(20), default="info", nullable=False)
    created_at = db.Column(db.DateTime, default=now_ist, nullable=False)

    def to_dict(self):
        return {
            "id": self.id,
            "event_type": self.event_type,
            "event_description": self.event_description,
            "source_agent": self.source_agent,
            "severity": self.severity,
            "created_at": iso(self.created_at),
        }


# ---------------------------------------------------------------------------
# 14. notification_log
# ---------------------------------------------------------------------------
class NotificationLog(db.Model):
    __tablename__ = "notification_log"

    id = db.Column(db.Integer, primary_key=True)
    disruption_id = db.Column(db.Integer, db.ForeignKey("disruptions.id"))
    recipient_department = db.Column(db.String(100), nullable=False)
    message = db.Column(db.Text, nullable=False)
    delivery_status = db.Column(db.String(20), default="simulated", nullable=False)
    created_at = db.Column(db.DateTime, default=now_ist, nullable=False)

    disruption = db.relationship("Disruption", back_populates="notifications")

    def to_dict(self):
        return {
            "id": self.id,
            "disruption_id": self.disruption_id,
            "recipient_department": self.recipient_department,
            "message": self.message,
            "delivery_status": self.delivery_status,
            "created_at": iso(self.created_at),
        }

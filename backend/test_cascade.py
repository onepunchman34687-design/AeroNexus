"""V2 cascade engine tests (in-memory SQLite, deterministic, no Groq).

Run with:  cd backend && ./venv/Scripts/python.exe test_cascade.py
"""

import contextlib
import io
import json
import unittest
from datetime import datetime, timedelta

from sqlalchemy.pool import StaticPool

from config import Config
from app import create_app
from app.models import (
    BaggageTransfer,
    Booking,
    CascadeImpact,
    CascadeRun,
    CrewAssignment,
    Disruption,
    Flight,
    db,
)
from app.services import cascade_rules as rules
from app.services.cascade_service import propagate, run_cascade, serialize_run
from app.services.graph_builder import GraphEdge, NodeSpec
from seed import seed


class TestConfig(Config):
    TESTING = True
    SQLALCHEMY_DATABASE_URI = "sqlite://"
    SQLALCHEMY_ENGINE_OPTIONS = {
        "poolclass": StaticPool,
        "connect_args": {"check_same_thread": False},
    }
    CASCADE_MAX_DEPTH = 3
    CASCADE_MAX_NODES = 200


def _seed_quietly(app):
    with contextlib.redirect_stdout(io.StringIO()):
        seed(app)


def _flight_state():
    return {
        flight.flight_number: (
            flight.scheduled_departure,
            flight.scheduled_arrival,
            flight.estimated_departure,
            flight.estimated_arrival,
            flight.status,
            flight.gate_id,
            flight.aircraft_id,
        )
        for flight in Flight.query.order_by(Flight.flight_number).all()
    }


class CascadeEngineTestCase(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = create_app(TestConfig)

    def setUp(self):
        _seed_quietly(self.app)
        self.client = self.app.test_client()
        self.ctx = self.app.app_context()
        self.ctx.push()

    def tearDown(self):
        db.session.remove()
        self.ctx.pop()

    # -- helpers ---------------------------------------------------------
    def delay(self, flight_id=1, minutes=45):
        response = self.client.post(
            "/api/disruptions/delay",
            json={"flight_id": flight_id, "delay_minutes": minutes},
        )
        self.assertEqual(response.status_code, 201, response.get_json())
        disruption_id = response.get_json()["data"]["disruption"]["id"]
        analysed = self.client.post(f"/api/agents/run/{disruption_id}")
        self.assertEqual(analysed.status_code, 200, analysed.get_json())
        return disruption_id

    def disruption(self, disruption_id):
        return db.session.get(Disruption, disruption_id)

    def by_key(self, payload):
        return {impact["entity_key"]: impact for impact in payload["impacts"]}

    # -- graph shape -----------------------------------------------------
    def test_direct_and_indirect_classification(self):
        disruption_id = self.delay()
        payload = serialize_run(run_cascade(self.disruption(disruption_id)))

        self.assertEqual(payload["stats"]["nodes"], 9)
        self.assertEqual(payload["stats"]["root"], 1)
        self.assertEqual(payload["stats"]["direct"], 5)
        self.assertEqual(payload["stats"]["indirect"], 3)
        self.assertEqual(payload["stats"]["max_depth_reached"], 2)
        self.assertEqual(payload["stats"]["pre_existing"], 0)
        self.assertFalse(payload["stats"]["truncated"])

        impacts = self.by_key(payload)
        for key in (
            "gate:4",
            "passenger_group:AI101:AI201",
            "baggage_group:AI101:AI201",
            "crew:1",
            "crew:2",
        ):
            self.assertEqual(impacts[key]["kind"], "direct", key)
            self.assertEqual(impacts[key]["depth"], 1, key)
        # The aircraft assignment is an indirect graph edge, but it hangs
        # directly off the root, so it is discovered at depth 1.
        self.assertEqual(impacts["aircraft:1"]["kind"], "indirect")
        self.assertEqual(impacts["aircraft:1"]["depth"], 1)
        for key in ("flight:2", "flight:5"):
            self.assertEqual(impacts[key]["kind"], "indirect", key)
            self.assertEqual(impacts[key]["depth"], 2, key)

    def test_one_merged_node_per_entity_with_all_causes(self):
        disruption_id = self.delay()
        payload = serialize_run(run_cascade(self.disruption(disruption_id)))

        keys = [impact["entity_key"] for impact in payload["impacts"]]
        self.assertEqual(len(keys), len(set(keys)), "duplicate entity keys persisted")

        ai201 = self.by_key(payload)["flight:5"]
        relationships = sorted(cause["relationship"] for cause in ai201["causes"])
        self.assertEqual(
            relationships,
            ["aircraft_rotation", "baggage_transfer", "passenger_connection"],
        )
        self.assertEqual(ai201["severity"], "high")
        self.assertTrue(ai201["caused_by_disruption"])
        self.assertFalse(ai201["pre_existing"])
        self.assertEqual(len(ai201["causes"]), 3)
        self.assertEqual(
            CascadeImpact.query.filter_by(entity_key="flight:5").count(), 1
        )

    def test_ai201_projected_departure_and_arrival(self):
        disruption_id = self.delay()
        payload = serialize_run(run_cascade(self.disruption(disruption_id)))
        ai201 = self.by_key(payload)["flight:5"]

        self.assertTrue(
            ai201["projected_departure"].endswith("13:00:00"),
            ai201["projected_departure"],
        )
        self.assertTrue(
            ai201["projected_arrival"].endswith("15:00:00"),
            ai201["projected_arrival"],
        )
        self.assertEqual(
            ai201["explanation"],
            ai201["causes"][0]["explanation"] + " (+2 more causes)",
        )

    def test_edges_are_serialized_once_and_sorted(self):
        disruption_id = self.delay()
        payload = serialize_run(run_cascade(self.disruption(disruption_id)))

        edges = payload["edges"]
        self.assertEqual(len(edges), len({(e["from"], e["to"], e["relationship"]) for e in edges}))
        self.assertIn(
            {
                "from": "aircraft:1",
                "to": "flight:5",
                "relationship": "aircraft_rotation",
                "severity": "medium",
                "pre_existing": False,
            },
            edges,
        )
        self.assertEqual(payload["engine_version"], "cascade-1.0")
        self.assertFalse(payload["stale"])

    # -- safety guarantees ----------------------------------------------
    def test_cascade_never_mutates_operational_records(self):
        disruption_id = self.delay()
        flights_before = _flight_state()
        bookings_before = {
            row.booking_reference: (row.flight_id, row.connecting_booking_id, row.booking_status)
            for row in Booking.query.all()
        }
        baggage_before = {
            row.id: (row.incoming_flight_id, row.connecting_flight_id, row.scheduled_transfer_time)
            for row in BaggageTransfer.query.all()
        }
        crew_before = {
            row.id: (row.flight_id, row.crew_id, row.duty_start, row.duty_end, row.assignment_status)
            for row in CrewAssignment.query.all()
        }

        run_cascade(self.disruption(disruption_id))

        self.assertEqual(_flight_state(), flights_before)
        self.assertEqual(
            {
                row.booking_reference: (
                    row.flight_id,
                    row.connecting_booking_id,
                    row.booking_status,
                )
                for row in Booking.query.all()
            },
            bookings_before,
        )
        self.assertEqual(
            {
                row.id: (
                    row.incoming_flight_id,
                    row.connecting_flight_id,
                    row.scheduled_transfer_time,
                )
                for row in BaggageTransfer.query.all()
            },
            baggage_before,
        )
        self.assertEqual(
            {
                row.id: (
                    row.flight_id,
                    row.crew_id,
                    row.duty_start,
                    row.duty_end,
                    row.assignment_status,
                )
                for row in CrewAssignment.query.all()
            },
            crew_before,
        )

    def test_pre_existing_condition_is_flagged(self):
        # Move AI102 onto AI101's baseline gate window: the overlap exists before
        # the disruption, so the gate node must be marked pre-existing.
        ai102 = Flight.query.filter_by(flight_number="AI102").one()
        ai102.scheduled_departure = datetime(2025, 8, 15, 10, 20)
        ai102.estimated_departure = datetime(2025, 8, 15, 10, 20)
        db.session.commit()

        disruption_id = self.delay()
        payload = serialize_run(run_cascade(self.disruption(disruption_id)))
        gate = self.by_key(payload)["gate:4"]

        self.assertTrue(gate["pre_existing"])
        self.assertFalse(gate["caused_by_disruption"])
        self.assertEqual(gate["kind"], "direct")
        # The gate conflict node and the flight reached through it are both
        # pre-existing; nothing else in this scenario is.
        self.assertTrue(self.by_key(payload)["flight:2"]["pre_existing"])
        self.assertEqual(payload["stats"]["pre_existing"], 2)

    # -- rerun/idempotency ----------------------------------------------
    def test_rerun_replaces_snapshot_and_is_idempotent(self):
        disruption_id = self.delay()
        disruption = self.disruption(disruption_id)
        first = serialize_run(run_cascade(disruption))
        second = serialize_run(run_cascade(disruption))

        self.assertEqual(CascadeRun.query.count(), 1)
        self.assertEqual(CascadeImpact.query.count(), second["stats"]["nodes"])
        self.assertEqual(
            [(i["entity_key"], i["depth"], i["severity"]) for i in first["impacts"]],
            [(i["entity_key"], i["depth"], i["severity"]) for i in second["impacts"]],
        )
        self.assertEqual(first["edges"], second["edges"])
        self.assertEqual(first["stats"], second["stats"])

        third = serialize_run(run_cascade(disruption))
        self.assertEqual(first["edges"], third["edges"])

    def test_stale_flag_tracks_root_estimated_departure(self):
        disruption_id = self.delay()
        disruption = self.disruption(disruption_id)
        run_cascade(disruption)

        disruption.flight.estimated_departure = (
            disruption.flight.estimated_departure + timedelta(minutes=15)
        )
        db.session.commit()

        payload = serialize_run(CascadeRun.query.one())
        self.assertTrue(payload["stale"])

    # -- cancellation ----------------------------------------------------
    def test_cancellation_propagates_without_losing_bags(self):
        response = self.client.post(
            "/api/disruptions/cancel", json={"flight_id": 1, "reason": "Weather"}
        )
        self.assertEqual(response.status_code, 201, response.get_json())
        disruption_id = response.get_json()["data"]["disruption"]["id"]
        self.assertEqual(
            self.client.post(f"/api/agents/run/{disruption_id}").status_code, 200
        )

        payload = serialize_run(run_cascade(self.disruption(disruption_id)))
        impacts = self.by_key(payload)

        self.assertEqual(impacts["aircraft:1"]["severity"], "critical")
        self.assertEqual(impacts["flight:5"]["severity"], "critical")
        rotation = [
            cause
            for cause in impacts["flight:5"]["causes"]
            if cause["relationship"] == "aircraft_rotation"
        ]
        self.assertEqual(len(rotation), 1)
        self.assertEqual(rotation[0]["severity"], "critical")
        passenger = [
            cause
            for cause in impacts["flight:5"]["causes"]
            if cause["relationship"] == "passenger_connection"
        ]
        self.assertEqual(passenger[0]["severity"], "critical")
        for impact in payload["impacts"]:
            self.assertNotIn("lost", impact["explanation"].lower())

    # -- limits ----------------------------------------------------------
    def test_depth_limit_stops_expansion(self):
        disruption_id = self.delay()
        payload = serialize_run(
            run_cascade(self.disruption(disruption_id), max_depth=1)
        )

        self.assertEqual(payload["stats"]["max_depth_reached"], 1)
        self.assertTrue(payload["stats"]["depth_limit_reached"])
        self.assertTrue(payload["stats"]["truncated"])
        # Only the aircraft-assignment edge hangs directly off the root.
        self.assertEqual(payload["stats"]["indirect"], 1)
        self.assertEqual(payload["stats"]["nodes"], 7)

    def test_node_cap_is_enforced(self):
        disruption_id = self.delay()
        payload = serialize_run(
            run_cascade(self.disruption(disruption_id), max_nodes=4)
        )

        self.assertLessEqual(payload["stats"]["nodes"], 4)
        self.assertTrue(payload["stats"]["node_limit_reached"])
        self.assertTrue(payload["stats"]["truncated"])

    def test_limits_are_clamped(self):
        disruption_id = self.delay()
        run = run_cascade(self.disruption(disruption_id), max_depth=99, max_nodes=99999)

        self.assertEqual(run.max_depth, rules.HARD_MAX_DEPTH)
        self.assertEqual(rules.clamp_nodes(0), 1)
        self.assertEqual(rules.clamp_depth("bad"), rules.DEFAULT_MAX_DEPTH)

    def test_cycles_terminate_and_keep_root_once(self):
        root = NodeSpec(
            key="node:A",
            entity_type="flight",
            entity_id=None,
            label="A",
            context={"severity": "low", "projected_departure": None},
        )

        class LoopIndex:
            evaluated = 0

            def __init__(self):
                self.skipped = []

            def edges_from(self, node):
                other = "node:B" if node.key == "node:A" else "node:A"
                return [
                    GraphEdge(
                        child=NodeSpec(other, "flight", None, other),
                        relationship="gate_conflict",
                        severity="low",
                        explanation="loop",
                        pre_existing=False,
                        rule="gate_conflict",
                    )
                ]

        nodes, stats = propagate(root, [], LoopIndex(), 5, 50)

        self.assertEqual(stats["nodes"], 2)
        self.assertEqual([node.key for node in nodes], ["node:A", "node:B"])
        self.assertEqual(sum(1 for node in nodes if node.depth == 0), 1)

    # -- routes ----------------------------------------------------------
    def test_route_requires_analysis_and_unknown_disruption(self):
        response = self.client.post("/api/disruptions/delay", json={"flight_id": 1, "delay_minutes": 45})
        disruption_id = response.get_json()["data"]["disruption"]["id"]

        missing = self.client.post(f"/api/agents/cascade/{disruption_id}")
        self.assertEqual(missing.status_code, 400)
        self.assertEqual(missing.get_json()["code"], "ANALYSIS_REQUIRED")

        unknown = self.client.post("/api/agents/cascade/9999")
        self.assertEqual(unknown.status_code, 404)
        self.assertEqual(unknown.get_json()["code"], "DISRUPTION_NOT_FOUND")

        self.assertEqual(self.client.get("/api/cascade/9999").status_code, 404)
        none_yet = self.client.get(f"/api/cascade/{disruption_id}")
        self.assertEqual(none_yet.status_code, 404)
        self.assertEqual(none_yet.get_json()["code"], "CASCADE_NOT_FOUND")

    def test_routes_persist_and_return_one_run(self):
        disruption_id = self.delay()

        first = self.client.post(f"/api/agents/cascade/{disruption_id}")
        self.assertEqual(first.status_code, 200, first.get_json())
        fetched = self.client.get(f"/api/cascade/{disruption_id}")
        self.assertEqual(fetched.status_code, 200)

        detail = self.client.get(f"/api/disruptions/{disruption_id}")
        cascades = [
            item
            for item in (
                fetched.get_json()["data"],
                detail.get_json()["data"]["cascade"],
            )
        ]
        self.assertEqual(cascades[0]["id"], cascades[1]["id"])
        self.assertEqual(len(cascades[0]["impacts"]), 9)

        second = self.client.post(f"/api/agents/cascade/{disruption_id}")
        self.assertEqual(second.status_code, 200)
        self.assertEqual(CascadeRun.query.count(), 1)
        self.assertEqual(
            second.get_json()["data"]["stats"],
            first.get_json()["data"]["stats"],
        )

    def test_requires_five_findings(self):
        response = self.client.post("/api/disruptions/delay", json={"flight_id": 1, "delay_minutes": 45})
        disruption_id = response.get_json()["data"]["disruption"]["id"]
        with self.assertRaises(ValueError):
            run_cascade(self.disruption(disruption_id))


class CascadeRuleMathTestCase(unittest.TestCase):
    def test_rule_arithmetic_matches_agents(self):
        self.assertEqual(rules.turnaround_slip_minutes(
            datetime(2025, 8, 15, 12, 15), datetime(2025, 8, 15, 12, 30), 45
        ), 30)
        self.assertEqual(rules.connection_shortfall_minutes(
            datetime(2025, 8, 15, 12, 15), datetime(2025, 8, 15, 12, 30)
        ), 15)
        self.assertEqual(rules.connection_shortfall_minutes(
            datetime(2025, 8, 15, 11, 30), datetime(2025, 8, 15, 12, 30)
        ), 0)
        self.assertEqual(rules.baggage_remaining_minutes(60, 45), 15)
        self.assertEqual(rules.baggage_remaining_minutes(30, 60), -30)
        self.assertEqual(rules.duty_hours(
            datetime(2025, 8, 15, 0, 0), datetime(2025, 8, 15, 12, 0)
        ), 12.0)

    def test_severity_helpers(self):
        self.assertEqual(rules.severity_max("low", "critical"), "critical")
        self.assertEqual(rules.severity_max("high", "medium"), "high")
        self.assertEqual(rules.gate_severity(0), "low")
        self.assertEqual(rules.gate_severity(20), "medium")
        self.assertEqual(rules.gate_severity(45), "high")
        self.assertEqual(rules.gate_severity(75), "critical")
        self.assertEqual(rules.turnaround_severity(30), "medium")
        self.assertEqual(rules.turnaround_severity(60), "high")
        self.assertEqual(rules.crew_severity(11.5), "low")
        self.assertEqual(rules.crew_severity(12.5), "high")
        self.assertEqual(rules.crew_severity(14.5), "critical")
        self.assertEqual(rules.baggage_severity(0, True), "high")
        self.assertEqual(rules.baggage_severity(10, False), "medium")
        self.assertEqual(rules.baggage_severity(40, False), "low")

    def test_windows_and_overlap(self):
        start, end = rules.occupancy_window(datetime(2025, 8, 15, 10, 45))
        self.assertEqual((start.hour, start.minute, end.hour, end.minute), (10, 15, 11, 0))
        self.assertEqual(rules.overlap_minutes(start, end, start, end), 45)
        self.assertEqual(rules.overlap_minutes(start, start, end, end), 0)


if __name__ == "__main__":
    unittest.main(verbosity=2)

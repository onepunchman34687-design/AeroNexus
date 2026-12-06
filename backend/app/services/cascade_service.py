"""Cascading impact engine: bounded BFS over the operational dependency graph.

Guarantees:
  * deterministic ordering (no set/dict iteration reaches the response);
  * one merged node per affected entity, with every cause retained;
  * cycles terminate via a visited set plus a depth limit;
  * predictions are persisted separately and never mutate flights, bookings,
    baggage or crew records;
  * no Groq call and no LLM dependency.
"""

import json
from collections import deque
from dataclasses import dataclass, field

from flask import current_app, has_app_context

from app.models import ActivityLog, CascadeImpact, CascadeRun, db
from app.services import cascade_rules as rules
from app.services.graph_builder import (
    GraphIndex,
    NodeSpec,
    Snapshot,
    build_direct_edges,
)


@dataclass
class ImpactNode:
    key: str
    entity_type: str
    entity_id: int | None
    label: str
    depth: int
    kind: str
    rule: str | None
    severity: str
    pre_existing: bool
    explanation: str
    projected_departure: object | None = None
    projected_arrival: object | None = None
    causes: list = field(default_factory=list)
    # Graph evidence needed to expand this node further (see GraphIndex).
    context: dict = field(default_factory=dict)


def _iso(value):
    return value.isoformat() if value else None


def _cause(parent, edge):
    return {
        "from": parent.key,
        "from_label": parent.label,
        "from_depth": parent.depth,
        "relationship": edge.relationship,
        "relationship_label": rules.RELATIONSHIP_LABELS.get(
            edge.relationship, edge.relationship
        ),
        "severity": edge.severity,
        "explanation": edge.explanation,
        "pre_existing": edge.pre_existing,
        "projected_departure": _iso(edge.projected_departure),
    }


def _refresh_explanation(node):
    """Pick the strongest cause as the node summary, deterministically."""
    if not node.causes:
        return
    primary = sorted(
        node.causes,
        key=lambda cause: (
            -rules.SEVERITY_ORDER.get(cause["severity"], 0),
            rules.RELATIONSHIP_ORDER.get(cause["relationship"], 99),
            cause["from_key"] if "from_key" in cause else cause["from"],
        ),
    )[0]
    extra = len(node.causes) - 1
    node.explanation = primary["explanation"] + (
        f" (+{extra} more cause{'s' if extra != 1 else ''})" if extra else ""
    )


def _merge_node(nodes, parent, edge):
    """Create a node or merge this edge into the existing one. Returns (node, new)."""
    depth = parent.depth + 1
    cause = _cause(parent, edge)
    node = nodes.get(edge.child.key)

    if node is None:
        node = ImpactNode(
            key=edge.child.key,
            entity_type=edge.child.entity_type,
            entity_id=edge.child.entity_id,
            label=edge.child.label,
            depth=depth,
            kind="direct" if edge.direct else "indirect",
            rule=edge.rule,
            severity=edge.severity,
            pre_existing=edge.pre_existing,
            explanation=edge.explanation,
            projected_departure=edge.projected_departure,
            projected_arrival=edge.projected_arrival,
            causes=[cause],
            context=dict(edge.child.context),
        )
        nodes[node.key] = node
        return node, True

    shallower = depth < node.depth
    node.depth = min(node.depth, depth)
    if shallower:
        # The shallower path is authoritative for expansion evidence.
        node.context = dict(edge.child.context)
    else:
        for key, value in edge.child.context.items():
            node.context.setdefault(key, value)
    node.severity = rules.severity_max(node.severity, edge.severity)
    node.pre_existing = node.pre_existing and edge.pre_existing
    if edge.direct:
        node.kind = "direct"
    if shallower and edge.projected_departure is not None:
        node.projected_departure = edge.projected_departure
        node.projected_arrival = edge.projected_arrival
    elif edge.projected_departure is not None and (
        node.projected_departure is None
        or edge.projected_departure > node.projected_departure
    ):
        node.projected_departure = edge.projected_departure
        node.projected_arrival = edge.projected_arrival

    if not any(
        existing["from"] == cause["from"]
        and existing["relationship"] == cause["relationship"]
        for existing in node.causes
    ):
        node.causes.append(cause)
    _refresh_explanation(node)
    return node, False


def propagate(root, direct_edges, index, max_depth, max_nodes):
    """Walk the graph from the root, merging duplicate impacts.

    `root` is a NodeSpec with projected times; `direct_edges` are the persisted
    agent findings (depth 1); `index` is any object exposing `edges_from(node)`.
    """
    root_node = ImpactNode(
        key=root.key,
        entity_type=root.entity_type,
        entity_id=root.entity_id,
        label=root.label,
        depth=0,
        kind="root",
        rule="disruption_root",
        severity=root.context.get("severity", "low"),
        pre_existing=False,
        explanation=root.context.get("explanation", ""),
        projected_departure=root.context.get("projected_departure"),
        projected_arrival=root.context.get("projected_arrival"),
        context=dict(root.context),
    )
    nodes = {root_node.key: root_node}
    queue = deque([root_node])
    processed = set()
    depth_limit_reached = False
    node_limit_reached = False

    while queue:
        parent = queue.popleft()
        if parent.key in processed:
            continue
        processed.add(parent.key)

        if parent.depth >= max_depth:
            continue

        edges = list(index.edges_from(parent))
        if parent.depth == 0:
            edges = list(direct_edges) + edges
        edges.sort(
            key=lambda edge: (
                rules.RELATIONSHIP_ORDER.get(edge.relationship, 99),
                edge.child.key,
            )
        )

        for edge in edges:
            if edge.child.key == root_node.key:
                # Circular path back to the disrupted flight: never re-add the root.
                continue
            child_depth = parent.depth + 1
            if child_depth > max_depth:
                depth_limit_reached = True
                continue
            if edge.child.key not in nodes and len(nodes) >= max_nodes:
                node_limit_reached = True
                continue

            child, created = _merge_node(nodes, parent, edge)
            if child_depth >= max_depth:
                # A node at the limit is intentionally not expanded further.
                depth_limit_reached = True
            if created and child.key not in processed:
                queue.append(child)

    ordered = sorted(
        nodes.values(), key=lambda node: (node.depth, node.entity_type, node.key)
    )
    stats = {
        "nodes": len(ordered),
        "root": 1,
        "direct": sum(1 for node in ordered if node.kind == "direct"),
        "indirect": sum(1 for node in ordered if node.kind == "indirect"),
        "pre_existing": sum(1 for node in ordered if node.pre_existing),
        "max_depth_reached": max(node.depth for node in ordered),
        "depth_limit_reached": depth_limit_reached,
        "node_limit_reached": node_limit_reached,
        "rules_evaluated": int(getattr(index, "evaluated", 0)),
        "skipped_rules": sorted(
            getattr(index, "skipped", []),
            key=lambda item: (item["rule"], item["reason"]),
        ),
        "truncated": depth_limit_reached or node_limit_reached,
    }
    return ordered, stats


def _config_limit(name, fallback):
    if has_app_context():
        return current_app.config.get(name, fallback)
    return fallback


def run_cascade(disruption, max_depth=None, max_nodes=None):
    """Build, persist and return one cascade snapshot for a disruption."""
    flight = disruption.flight
    if flight is None:
        raise ValueError("Disruption is not linked to a flight.")
    if not disruption.impacts:
        raise ValueError("Run the five analysis agents before tracing a cascade.")

    max_depth = rules.clamp_depth(
        max_depth if max_depth is not None else _config_limit("CASCADE_MAX_DEPTH", 3)
    )
    max_nodes = rules.clamp_nodes(
        max_nodes if max_nodes is not None else _config_limit("CASCADE_MAX_NODES", 200)
    )

    snapshot = Snapshot.load()
    root = NodeSpec(
        key=f"flight:{flight.id}",
        entity_type="flight",
        entity_id=flight.id,
        label=flight.flight_number,
        context={
            "severity": disruption.severity or "low",
            "explanation": disruption.description
            or f"Simulated {disruption.disruption_type} on {flight.flight_number}.",
            "projected_departure": flight.estimated_departure,
            "projected_arrival": flight.estimated_arrival,
        },
    )
    direct_edges = build_direct_edges(disruption, snapshot)
    index = GraphIndex(snapshot)

    nodes, stats = propagate(root, direct_edges, index, max_depth, max_nodes)

    existing = CascadeRun.query.filter_by(disruption_id=disruption.id).first()
    if existing is not None:
        db.session.delete(existing)
        db.session.flush()

    run = CascadeRun(
        disruption_id=disruption.id,
        root_flight_id=flight.id,
        engine_version=rules.ENGINE_VERSION,
        max_depth=max_depth,
        root_delay_minutes=max(
            0, rules.minutes_between(flight.scheduled_departure, flight.estimated_departure)
        ),
        root_estimated_departure=flight.estimated_departure,
        stats_json=json.dumps(stats, sort_keys=True),
    )
    db.session.add(run)
    db.session.flush()

    for node in nodes:
        db.session.add(
            CascadeImpact(
                run_id=run.id,
                entity_key=node.key,
                entity_type=node.entity_type,
                entity_id=node.entity_id,
                label=node.label,
                depth=node.depth,
                kind=node.kind,
                rule=node.rule,
                severity=node.severity,
                verified=True,
                pre_existing=node.pre_existing,
                explanation=node.explanation,
                projected_departure=node.projected_departure,
                projected_arrival=node.projected_arrival,
                causes_json=json.dumps(node.causes, sort_keys=True),
            )
        )

    has_critical = any(
        rules.SEVERITY_ORDER.get(node.severity, 0) >= rules.SEVERITY_ORDER["high"]
        for node in nodes
    )
    db.session.add(
        ActivityLog(
            event_type="cascade_analysis",
            event_description=(
                f"Cascade traced for {flight.flight_number}: {stats['direct']} direct, "
                f"{stats['indirect']} propagated impacts at depth "
                f"{stats['max_depth_reached']} ({stats['pre_existing']} pre-existing)."
            ),
            source_agent="Cascade Impact Engine",
            severity="warning" if has_critical else "info",
        )
    )
    db.session.commit()
    return run


def latest_run(disruption):
    return CascadeRun.query.filter_by(disruption_id=disruption.id).first()


def serialize_run(run):
    data = run.to_dict()
    stale = bool(
        run.root_flight
        and run.root_estimated_departure
        and run.root_estimated_departure != run.root_flight.estimated_departure
    )
    data["stale"] = stale

    edges = {}
    for impact in run.impacts:
        for cause in impact.causes():
            if cause.get("relationship") == "disruption_root":
                continue
            key = (cause.get("from"), impact.entity_key, cause.get("relationship"))
            edges[key] = {
                "from": cause.get("from"),
                "to": impact.entity_key,
                "relationship": cause.get("relationship"),
                "severity": cause.get("severity"),
                "pre_existing": cause.get("pre_existing"),
            }
    data["edges"] = [
        edges[key]
        for key in sorted(edges, key=lambda item: (item[1], item[2], item[0]))
    ]
    return data

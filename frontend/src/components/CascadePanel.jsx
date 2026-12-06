import Badge from "./Badge";
import CascadeNode from "./CascadeNode";
import EmptyState from "./EmptyState";
import { formatDateTime, formatTime } from "../utils/format";

function Stat({ label, value }) {
  return (
    <div className="rounded-md border border-navy-soft px-3 py-2">
      <p className="text-[10px] uppercase tracking-wide text-muted">{label}</p>
      <p className="mt-0.5 text-lg font-semibold tabular-nums text-slate-100">{value}</p>
    </div>
  );
}

export default function CascadePanel({ cascade }) {
  const stats = cascade?.stats;
  const impacts = cascade?.impacts ?? [];
  const flightsAffected = impacts.filter(
    (impact) => impact.entity_type === "flight" || impact.entity_type === "aircraft"
  ).length;

  return (
    <section className="flex flex-col gap-3">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex items-center gap-3">
          <h2 className="text-base font-semibold text-white">Cascading impact</h2>
          {cascade?.stale && (
            <Badge tone="warning" size="xs">
              Out of date
            </Badge>
          )}
        </div>
      </div>
      <p className="max-w-2xl text-sm leading-relaxed text-muted">
        Deterministic trace of direct findings and propagated airport relationships.
        Propagation is advisory: no schedule, booking, baggage or crew record is
        changed.
      </p>

      {cascade && stats ? (
        <div className={`flex flex-col gap-3 ${cascade.stale ? "opacity-70" : ""}`}>
          <div className="grid grid-cols-2 gap-2 sm:grid-cols-3 lg:grid-cols-6">
            <Stat label="Impacts" value={stats.nodes} />
            <Stat label="Direct" value={stats.direct} />
            <Stat label="Indirect" value={stats.indirect} />
            <Stat label="Flights + aircraft" value={flightsAffected} />
            <Stat label="Max depth" value={stats.max_depth_reached} />
            <Stat label="Pre-existing" value={stats.pre_existing} />
          </div>

          <p className="text-xs text-muted">
            Root delay {cascade.root_delay_minutes} min · root departure{" "}
            {formatTime(cascade.root_estimated_departure)} · traced{" "}
            {formatDateTime(cascade.computed_at)} IST · engine{" "}
            {cascade.engine_version}
          </p>

          {cascade.stale && (
            <div className="rounded-lg border border-warning/40 bg-warning/10 p-3 text-sm text-warning">
              The root flight has changed since this trace. Re-trace to refresh the
              prediction.
            </div>
          )}

          {stats.truncated && (
            <div className="rounded-lg border border-warning/40 bg-warning/10 p-3 text-xs text-warning">
              This trace hit the configured{" "}
              {stats.depth_limit_reached ? "depth" : "node"} limit, so deeper
              propagation is intentionally not shown.
            </div>
          )}

          <ul className="flex flex-col gap-1.5">
            {impacts.map((impact) => (
              <CascadeNode
                key={impact.entity_key}
                impact={impact}
                depthLimit={cascade.max_depth}
              />
            ))}
          </ul>

          {stats.skipped_rules?.length > 0 && (
            <details className="rounded-lg border border-navy-soft p-3 text-xs text-muted">
              <summary className="cursor-pointer text-slate-300">
                Rules that found nothing ({stats.skipped_rules.length})
              </summary>
              <ul className="mt-2 space-y-1">
                {stats.skipped_rules.map((rule, index) => (
                  <li key={`${rule.rule}-${index}`}>
                    <span className="font-mono text-slate-400">{rule.rule}</span>:{" "}
                    {rule.reason}
                  </li>
                ))}
              </ul>
            </details>
          )}
        </div>
      ) : (
        <EmptyState title="No cascade traced yet">
          The engine walks gates, passenger connections, baggage transfers and
          aircraft rotations from this disruption.
        </EmptyState>
      )}
    </section>
  );
}

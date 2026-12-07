import { useState } from "react";
import { Link } from "react-router-dom";
import Badge from "../components/Badge";
import EmptyState from "../components/EmptyState";
import ErrorState from "../components/ErrorState";
import PageSkeleton from "../components/LoadingState";
import { useApi } from "../hooks/useApi";
import { formatTime } from "../utils/format";

const RISKS = [
  { value: "all", label: "All departures" },
  { value: "blocked", label: "Blocked" },
  { value: "at_risk", label: "At risk" },
  { value: "on_track", label: "On track" },
];

const RISK_TONES = {
  blocked: "danger",
  at_risk: "warning",
  on_track: "success",
};

const RISK_LABELS = {
  blocked: "Blocked",
  at_risk: "At risk",
  on_track: "On track",
};

function Stat({ label, value, hint }) {
  return (
    <div className="rounded-card border border-line bg-surface px-4 py-3 shadow-card">
      <p className="text-[10px] uppercase tracking-wide text-muted">{label}</p>
      <p className="mt-1 text-2xl font-semibold tabular-nums text-ink">{value}</p>
      {hint && <p className="mt-0.5 text-xs text-muted">{hint}</p>}
    </div>
  );
}

export default function Turnaround() {
  const { data, error, loading, reload } = useApi("/api/turnaround");
  const [risk, setRisk] = useState("all");

  if (loading && !data) return <PageSkeleton rows={4} />;
  if (error) {
    return <ErrorState message={error.message} code={error.code} onRetry={reload} />;
  }

  const rows = data ?? [];
  const visible = risk === "all" ? rows : rows.filter((row) => row.risk === risk);
  const blocked = rows.filter((row) => row.risk === "blocked").length;
  const atRisk = rows.filter((row) => row.risk === "at_risk").length;
  const tasks = rows.reduce((sum, row) => sum + row.total_tasks, 0);
  const done = rows.reduce((sum, row) => sum + row.completed_tasks, 0);

  return (
    <div className="flex flex-col gap-6">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <h1 className="text-2xl font-semibold text-ink">Turnaround board</h1>
          <p className="mt-1 text-sm text-ink-muted">
            Ground-handling milestones for every departure. Blocked or late tasks
            project a departure delay; the published schedule is not changed.
          </p>
        </div>
        <label className="text-xs text-muted">
          <span className="mb-1 block uppercase tracking-wide">Filter</span>
          <select
            value={risk}
            onChange={(event) => setRisk(event.target.value)}
            className="w-44 rounded-ctl border border-line bg-surface-2 px-3 py-2 text-sm text-ink focus:border-accent focus:outline-none"
          >
            {RISKS.map((item) => (
              <option key={item.value} value={item.value} className="bg-canvas">
                {item.label}
              </option>
            ))}
          </select>
        </label>
      </div>

      <section className="grid grid-cols-2 gap-2 sm:grid-cols-4">
        <Stat label="Departures tracked" value={rows.length} />
        <Stat label="Blocked" value={blocked} hint="needs a decision" />
        <Stat label="At risk" value={atRisk} hint="late milestone" />
        <Stat
          label="Milestones complete"
          value={`${done}/${tasks}`}
          hint={tasks ? `${Math.round((done / tasks) * 100)}%` : "—"}
        />
      </section>

      {visible.length === 0 ? (
        <EmptyState title="No departures match">
          Try a different turnaround filter.
        </EmptyState>
      ) : (
        <div className="overflow-x-auto rounded-card border border-line bg-surface shadow-card">
          <table className="w-full min-w-[980px] text-left text-sm">
            <thead className="text-xs uppercase tracking-wide text-muted">
              <tr className="border-b border-line">
                <th scope="col" className="px-4 py-2.5 font-medium">Flight</th>
                <th scope="col" className="px-4 py-2.5 font-medium">Route</th>
                <th scope="col" className="px-4 py-2.5 font-medium">Gate / tail</th>
                <th scope="col" className="px-4 py-2.5 font-medium">Sched</th>
                <th scope="col" className="px-4 py-2.5 font-medium">Milestones</th>
                <th scope="col" className="px-4 py-2.5 font-medium">Projected</th>
                <th scope="col" className="px-4 py-2.5 font-medium">Risk</th>
                <th scope="col" className="px-4 py-2.5 font-medium">
                  <span className="sr-only">Open</span>
                </th>
              </tr>
            </thead>
            <tbody className="divide-y divide-line">
              {visible.map((row) => {
                const late = row.projected_delay_minutes > 0;
                return (
                  <tr key={row.flight_id} className="hover:bg-surface-2">
                    <td className="px-4 py-3">
                      <Link
                        to={`/flights/${row.flight_id}`}
                        className="font-mono font-medium text-accent hover:underline"
                      >
                        {row.flight_number}
                      </Link>
                      <span className="mt-0.5 block font-mono text-[11px] text-muted">
                        {row.airline_code}
                      </span>
                    </td>
                    <td className="px-4 py-3 text-ink-muted">{row.route}</td>
                    <td className="px-4 py-3">
                      <span className="font-mono text-xs text-ink-muted">
                        {row.gate_code ?? "—"}
                      </span>
                      <span className="block font-mono text-[11px] text-muted">
                        {row.aircraft_tail ?? "—"}
                      </span>
                    </td>
                    <td className="px-4 py-3 tabular-nums text-ink-muted">
                      {formatTime(row.scheduled_departure)}
                    </td>
                    <td className="px-4 py-3">
                      <div className="flex items-center gap-2">
                        <div className="h-1.5 w-24 overflow-hidden rounded-full bg-surface-3">
                          <div
                            className={`h-full rounded-full ${
                              row.risk === "blocked" ? "bg-danger" : "bg-accent"
                            }`}
                            style={{ width: `${row.progress}%` }}
                          />
                        </div>
                        <span className="text-xs tabular-nums text-muted">
                          {row.completed_tasks}/{row.total_tasks}
                        </span>
                      </div>
                    </td>
                    <td
                      className={`px-4 py-3 tabular-nums ${late ? "text-warning" : "text-ink-muted"}`}
                    >
                      {formatTime(row.projected_departure)}
                      {late && (
                        <span className="block text-[11px]">
                          +{row.projected_delay_minutes} min
                        </span>
                      )}
                    </td>
                    <td className="px-4 py-3">
                      <Badge tone={RISK_TONES[row.risk]} size="xs">
                        {RISK_LABELS[row.risk]}
                      </Badge>
                    </td>
                    <td className="px-4 py-3 text-right">
                      <Link
                        to={`/flights/${row.flight_id}`}
                        className="text-xs text-accent hover:underline"
                      >
                        Checklist →
                      </Link>
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}

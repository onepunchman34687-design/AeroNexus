import Badge from "../components/Badge";
import EmptyState from "../components/EmptyState";
import ErrorState from "../components/ErrorState";
import PageSkeleton from "../components/LoadingState";
import { useApi } from "../hooks/useApi";
import { formatTime } from "../utils/format";

const STATUS_TONES = {
  available: "success",
  occupied: "accent",
  maintenance: "warning",
  closed: "neutral",
};

const STATUS_LABELS = {
  available: "Available",
  occupied: "Occupied",
  maintenance: "Maintenance",
  closed: "Closed",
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

function ResourceList({ title, items, codeKey, extraKey, empty }) {
  return (
    <div className="rounded-ctl border border-line bg-surface-2 p-3">
      <div className="flex items-center justify-between gap-2">
        <h3 className="text-xs font-medium uppercase tracking-wide text-muted">
          {title}
        </h3>
        <Badge tone="neutral" size="xs">
          {items.length}
        </Badge>
      </div>
      {items.length === 0 ? (
        <p className="mt-2 text-xs text-muted">{empty}</p>
      ) : (
        <ul className="mt-2 space-y-1.5">
          {items.map((item) => (
            <li
              key={item.id}
              className="flex items-center justify-between gap-2 text-sm"
            >
              <span className="font-mono text-xs text-ink">
                {item[codeKey]}
                {extraKey && item[extraKey] && (
                  <span className="ml-1.5 text-muted">· {item[extraKey]}</span>
                )}
              </span>
              <Badge tone={STATUS_TONES[item.status] ?? "neutral"} size="xs">
                {STATUS_LABELS[item.status] ?? item.status}
              </Badge>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}

function Conflicts({ label, codeKey, conflicts }) {
  if (conflicts.length === 0) return null;
  return (
    <div className="mt-3">
      <p className="text-xs font-medium text-warning">
        {label} conflicts ({conflicts.length})
      </p>
      <ul className="mt-1.5 space-y-1 text-xs text-ink-muted">
        {conflicts.map((conflict, index) => (
          <li key={`${conflict[codeKey]}-${conflict.first_flight}-${index}`}>
            <span className="font-mono text-muted">{conflict[codeKey]}</span> ·{" "}
            {conflict.first_flight} {formatTime(conflict.first_time)} →{" "}
            {conflict.second_flight} {formatTime(conflict.second_time)} ·{" "}
            <span className="text-warning">
              {conflict.overlap_minutes} min overlap
            </span>
          </li>
        ))}
      </ul>
    </div>
  );
}

export default function Resources() {
  const { data, error, loading, reload } = useApi("/api/resources");

  if (loading && !data) return <PageSkeleton rows={4} />;
  if (error) {
    return <ErrorState message={error.message} code={error.code} onRetry={reload} />;
  }

  const airports = data ?? [];
  const count = (key) =>
    airports.reduce((sum, airport) => sum + airport[key].length, 0);
  const conflicts = airports.reduce(
    (sum, airport) =>
      sum +
      airport.bridge_conflicts.length +
      airport.checkin_conflicts.length +
      airport.baggage_conflicts.length,
    0
  );

  return (
    <div className="flex flex-col gap-6">
      <div>
        <h1 className="text-2xl font-semibold text-ink">Resource planning</h1>
        <p className="mt-1 text-sm text-ink-muted">
          Boarding bridges, check-in counters and baggage belts are finite and
          shared. Two movements booked into overlapping windows are surfaced here
          before they reach the stand.
        </p>
      </div>

      <section className="grid grid-cols-2 gap-2 sm:grid-cols-4">
        <Stat label="Boarding bridges" value={count("boarding_bridges")} />
        <Stat label="Check-in counters" value={count("check_in_counters")} />
        <Stat label="Baggage belts" value={count("baggage_belts")} />
        <Stat
          label="Conflicts"
          value={conflicts}
          hint={conflicts ? "need resolution" : "none on the schedule"}
        />
      </section>

      {airports.length === 0 ? (
        <EmptyState title="No airports to plan">
          Resource inventories appear once the network is seeded.
        </EmptyState>
      ) : (
        airports.map((airport) => {
          const airportConflicts =
            airport.bridge_conflicts.length +
            airport.checkin_conflicts.length +
            airport.baggage_conflicts.length;

          return (
            <section
              key={airport.airport_code}
              className="rounded-card border border-line bg-surface shadow-card"
            >
              <div className="flex flex-wrap items-center justify-between gap-2 border-b border-line px-4 py-3">
                <div>
                  <h2 className="text-base font-semibold text-ink">
                    <span className="font-mono text-accent">
                      {airport.airport_code}
                    </span>{" "}
                    {airport.airport_name}
                  </h2>
                  <p className="mt-0.5 text-xs text-muted">
                    Turnaround resources shared by every departure at this
                    station.
                  </p>
                </div>
                <Badge tone={airportConflicts ? "warning" : "success"} size="xs">
                  {airportConflicts
                    ? `${airportConflicts} conflicts`
                    : "No conflicts"}
                </Badge>
              </div>

              <div className="grid gap-2 p-4 md:grid-cols-3">
                <ResourceList
                  title="Boarding bridges"
                  items={airport.boarding_bridges}
                  codeKey="bridge_code"
                  extraKey="gate_code"
                  empty="No bridge rows seeded."
                />
                <ResourceList
                  title="Check-in counters"
                  items={airport.check_in_counters}
                  codeKey="counter_code"
                  empty="No counter rows seeded."
                />
                <ResourceList
                  title="Baggage belts"
                  items={airport.baggage_belts}
                  codeKey="belt_code"
                  empty="No belt rows seeded."
                />
              </div>

              <div className="px-4 pb-4">
                <Conflicts
                  label="Boarding bridge"
                  codeKey="bridge_code"
                  conflicts={airport.bridge_conflicts}
                />
                <Conflicts
                  label="Check-in counter"
                  codeKey="counter_code"
                  conflicts={airport.checkin_conflicts}
                />
                <Conflicts
                  label="Baggage belt"
                  codeKey="belt_code"
                  conflicts={airport.baggage_conflicts}
                />
                {airportConflicts === 0 && (
                  <p className="text-xs text-muted">
                    No resource conflicts on the published schedule.
                  </p>
                )}
              </div>
            </section>
          );
        })
      )}
    </div>
  );
}

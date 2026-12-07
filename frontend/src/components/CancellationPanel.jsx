import Badge from "./Badge";
import { formatDateTime, formatTime } from "../utils/format";

function Stat({ label, value }) {
  return (
    <div className="rounded-ctl border border-line bg-surface-2 px-3.5 py-2.5">
      <p className="text-[10px] uppercase tracking-wide text-ink-subtle">{label}</p>
      <p className="mt-1 text-lg font-semibold tabular-nums text-ink">{value}</p>
    </div>
  );
}

export default function CancellationPanel({ cancellation }) {
  if (!cancellation) return null;

  const rotation = cancellation.broken_rotation ?? [];
  const rebooking = cancellation.rebooking ?? [];

  return (
    <section className="rounded-card border border-danger/35 bg-surface p-5 shadow-card">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="text-base font-semibold text-ink">Cancellation flow</h2>
          <p className="mt-1 text-xs text-muted">
            Recorded cause, affected load, broken rotation and unverified
            rebooking candidates. All values are computed from the schedule.
          </p>
        </div>
        <Badge tone="danger" size="sm">
          BTS {cancellation.cause_code} · {cancellation.cause_category}
        </Badge>
      </div>

      <div className="mt-4 grid grid-cols-2 gap-2 sm:grid-cols-4">
        <Stat label="Affected passengers" value={cancellation.affected_passengers} />
        <Stat label="Identified bookings" value={cancellation.identified_passengers} />
        <Stat label="Baggage transfers" value={cancellation.affected_bags} />
        <Stat label="Downstream legs" value={rotation.length} />
      </div>

      <div className="mt-5 grid gap-4 lg:grid-cols-2">
        <div>
          <h3 className="text-xs uppercase tracking-wide text-muted">
            Broken rotation
          </h3>
          {rotation.length === 0 ? (
            <p className="mt-2 text-sm text-muted">
              This airframe has no later leg on the operating day.
            </p>
          ) : (
            <ul className="mt-2 divide-y divide-line rounded-ctl border border-line">
              {rotation.map((leg) => (
                <li key={leg.flight_id} className="px-3 py-2 text-sm">
                  <div className="flex items-center justify-between gap-2">
                    <span className="font-mono text-accent">
                      {leg.flight_number}
                    </span>
                    <span className="text-xs tabular-nums text-ink-muted">
                      {formatTime(leg.scheduled_departure)}–
                      {formatTime(leg.scheduled_arrival)}
                    </span>
                  </div>
                  <p className="text-xs text-ink-muted">{leg.route}</p>
                  <p className="mt-0.5 text-[11px] text-danger">
                    {leg.disposition}
                  </p>
                </li>
              ))}
            </ul>
          )}
        </div>

        <div>
          <h3 className="text-xs uppercase tracking-wide text-muted">
            Unverified rebooking candidates
          </h3>
          <p className="mt-1 text-[11px] text-muted">
            Same-route later services only. Seat availability and connection
            feasibility are not checked.
          </p>
          <ul className="mt-2 space-y-2">
            {rebooking.map((row) => (
              <li key={row.route} className="rounded-ctl border border-line p-3 text-sm">
                <div className="flex items-center justify-between gap-2">
                  <span className="font-medium text-ink">{row.route}</span>
                  <Badge tone="neutral" size="xs">
                    {row.affected_passengers} pax
                  </Badge>
                </div>
                {row.options.length === 0 ? (
                  <p className="mt-1 text-xs text-warning">{row.note}</p>
                ) : (
                  <ul className="mt-1.5 space-y-1">
                    {row.options.map((option) => (
                      <li
                        key={option.flight_id}
                        className="flex items-center justify-between gap-2 text-xs text-ink-muted"
                      >
                        <span className="font-mono text-accent">
                          {option.flight_number}
                        </span>
                        <span className="tabular-nums">
                          {formatDateTime(option.scheduled_departure)}
                        </span>
                      </li>
                    ))}
                  </ul>
                )}
              </li>
            ))}
          </ul>
        </div>
      </div>
    </section>
  );
}

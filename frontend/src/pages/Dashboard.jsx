import { Link, useNavigate } from "react-router-dom";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import EmptyState from "../components/EmptyState";
import ErrorState from "../components/ErrorState";
import PageSkeleton from "../components/LoadingState";
import { useApi } from "../hooks/useApi";
import { formatDateTime } from "../utils/format";

const FEATURED_CARDS = [
  { key: "disruptions_active", label: "Active disruptions", hint: "open events" },
  { key: "recovery_plans", label: "Recovery plans", hint: "generated" },
];

const INVENTORY_CARDS = [
  { key: "flights", label: "Flights", hint: "in the schedule" },
  { key: "airports", label: "Airports", hint: "monitored" },
  { key: "countries", label: "Countries", hint: "in the network" },
  { key: "airlines", label: "Carriers", hint: "IATA airlines" },
  { key: "aircraft", label: "Aircraft", hint: "tails in rotation" },
  { key: "gates", label: "Gates", hint: "across all terminals" },
  { key: "passengers", label: "Passengers", hint: "on record" },
  { key: "bookings", label: "Bookings", hint: "demo records" },
  { key: "connecting_bookings", label: "Connecting", hint: "onward bookings" },
];

// Mid-tone data colours chosen to stay legible on ivory and on charcoal.
const STATUS_COLORS = {
  scheduled: "#a2937f",
  boarding: "#8a6a45",
  departed: "#7f8f8a",
  arrived: "#6f8259",
  delayed: "#b0782f",
  cancelled: "#a85442",
};

const TOOLTIP_STYLE = {
  backgroundColor: "var(--color-surface)",
  border: "1px solid var(--color-line)",
  borderRadius: 12,
  color: "var(--color-ink)",
  boxShadow: "var(--shadow-card)",
};

// Mirrors FlightDetail: these flights can no longer be simulated.
const LOCKED_STATUSES = ["cancelled", "departed", "arrived"];

const CHART_AXIS_TICK = { fontSize: 12, fill: "var(--color-ink-subtle)" };

function StartStep({ index, title, body, state }) {
  const shell =
    state === "done"
      ? "border-success/45 bg-surface"
      : state === "next"
        ? "border-accent/50 bg-accent/10"
        : "border-line";

  const marker =
    state === "done"
      ? "border-success/60 bg-success/20 text-success"
      : state === "next"
        ? "border-accent/60 bg-accent/20 text-accent"
        : "border-line text-muted";

  return (
    <li className={`rounded-ctl border p-3 ${shell}`}>
      <div className="flex items-center gap-2">
        <span
          className={`flex h-5 w-5 shrink-0 items-center justify-center rounded-full border text-[10px] font-semibold ${marker}`}
        >
          {state === "done" ? "✓" : index}
        </span>
        <p className="text-sm font-medium text-ink">{title}</p>
      </div>
      <p className="mt-1.5 pl-7 text-xs leading-relaxed text-muted">{body}</p>
    </li>
  );
}

export default function Dashboard() {
  const navigate = useNavigate();
  const { data, error, loading, reload } = useApi("/api/dashboard/stats");
  // Launchpad helpers: the page must still render if either of these fails.
  const { data: flightsData } = useApi("/api/flights");
  const { data: disruptionsData } = useApi("/api/disruptions");

  if (loading && !data) {
    return <PageSkeleton rows={4} />;
  }

  if (error) {
    return <ErrorState message={error.message} code={error.code} onRetry={reload} />;
  }

  if (!data) return null;

  const flights = flightsData ?? [];
  const demoFlight =
    flights.find((flight) => flight.flight_number === "AI101") ??
    flights.find((flight) => !LOCKED_STATUSES.includes(flight.status)) ??
    flights[0] ??
    null;

  const latestDisruption = (disruptionsData ?? [])[0] ?? null;

  const steps = [
    {
      title: "Simulate a disruption",
      body: "Delay or cancel a scheduled flight.",
      done: (data.disruptions_total ?? 0) > 0,
    },
    {
      title: "Analyze the impact",
      body: "Five agents record structured findings.",
      done: (latestDisruption?.findings_count ?? 0) > 0,
    },
    {
      title: "Trace & plan recovery",
      body: "Cascade tree, then the recovery plan.",
      done: Boolean(latestDisruption?.has_recovery_plan),
    },
  ];
  const currentStep = steps.findIndex((step) => !step.done);

  const airportChart = data.airports_summary.map((airport) => ({
    airport: airport.airport_code,
    flights: airport.flights,
  }));

  const statusChart = Object.entries(data.flights_by_status).map(
    ([status, count]) => ({ name: status, value: count })
  );

  return (
    <div className="flex flex-col gap-6">
      <div>
        <h1 className="text-2xl font-semibold text-ink">Operations overview</h1>
        <p className="mt-1 text-sm text-ink-muted">
          Live counts from the demonstration database. Snapshot{" "}
          {formatDateTime(data.generated_at)} IST.
        </p>
      </div>

      <section className="rounded-card border border-line bg-surface p-5 shadow-card">
        <div className="flex flex-wrap items-start justify-between gap-5">
          <div className="max-w-2xl">
            <h2 className="text-base font-semibold text-ink">
              Start with a disruption
            </h2>
            <p className="mt-2 text-[15px] leading-relaxed text-ink-muted">
              Simulate a delay on a scheduled flight, run the five analysis agents, then
              trace how it propagates through gates, passenger connections, baggage
              transfers, crew duty hours and aircraft rotations.
            </p>
          </div>
          <div className="flex flex-col items-start gap-2">
            {demoFlight ? (
              <button
                type="button"
                onClick={() => navigate(`/flights/${demoFlight.id}?simulate=delay`)}
                className="rounded-ctl bg-accent px-4 py-2 text-sm font-semibold text-on-solid shadow-card transition-colors hover:bg-accent/90"
              >
                Run a cascade demo
              </button>
            ) : (
              <Link
                to="/flights"
                className="rounded-ctl bg-accent px-4 py-2 text-sm font-semibold text-on-solid shadow-card transition-colors hover:bg-accent/90"
              >
                Browse flights
              </Link>
            )}
            <Link to="/flights" className="text-xs text-muted hover:text-accent">
              or pick a flight yourself →
            </Link>
          </div>
        </div>

        <ol className="mt-5 grid gap-3 sm:grid-cols-3">
          {steps.map((step, index) => (
            <StartStep
              key={step.title}
              index={index + 1}
              title={step.title}
              body={step.body}
              state={step.done ? "done" : index === currentStep ? "next" : "idle"}
            />
          ))}
        </ol>

        {latestDisruption && (
          <p className="mt-4 text-xs text-muted">
            Last disruption:{" "}
            <Link
              to={`/disruptions/${latestDisruption.id}`}
              className="text-accent hover:underline"
            >
              #{latestDisruption.id} ·{" "}
              {latestDisruption.flight_number ?? "unlinked flight"}
            </Link>{" "}
            — continue from there.
          </p>
        )}
      </section>

      <section className="grid gap-4 sm:grid-cols-2">
        {FEATURED_CARDS.map((card) => {
          const value = data[card.key] ?? 0;
          const urgent = card.key === "disruptions_active" && value > 0;
          return (
            <div
              key={card.key}
              className={`rounded-card border p-5 ${
                urgent
                  ? "border-warning/40 bg-warning/10 shadow-card"
                  : "border-line bg-surface-2 shadow-card"
              }`}
            >
              <p className="text-xs uppercase tracking-wide text-muted">{card.label}</p>
              <p
                className={`mt-2 text-3xl font-semibold tabular-nums ${
                  urgent ? "text-warning" : "text-ink"
                }`}
              >
                {value}
              </p>
              <p className="mt-1 text-xs text-muted">{card.hint}</p>
            </div>
          );
        })}
      </section>

      <section className="grid grid-cols-2 gap-4 md:grid-cols-3 lg:grid-cols-4">
        {INVENTORY_CARDS.map((card) => (
          <div
            key={card.key}
            className="rounded-card border border-line bg-surface-2 p-5"
          >
            <p className="text-xs uppercase tracking-wide text-muted">{card.label}</p>
            <p className="mt-2 text-2xl font-semibold tabular-nums text-ink">
              {data[card.key] ?? 0}
            </p>
            <p className="mt-1 text-xs text-muted">{card.hint}</p>
          </div>
        ))}
      </section>

      <section className="grid gap-4 lg:grid-cols-2">
        <div className="rounded-card border border-line bg-surface p-5 shadow-card">
          <h2 className="text-base font-semibold text-ink">Flights per airport</h2>
          <div className="mt-4 h-60">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={airportChart}>
                <CartesianGrid vertical={false} />
                <XAxis dataKey="airport" tick={CHART_AXIS_TICK} />
                <YAxis tick={CHART_AXIS_TICK} allowDecimals={false} />
                <Tooltip
                  contentStyle={TOOLTIP_STYLE}
                  cursor={{ fill: "var(--color-surface-2)" }}
                />
                <Bar dataKey="flights" name="Flights" fill="var(--color-accent)" radius={[4, 4, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="rounded-card border border-line bg-surface p-5 shadow-card">
          <h2 className="text-base font-semibold text-ink">Flights by status</h2>
          {statusChart.length === 0 && (
            <p className="mt-4 text-sm text-muted">No flights in the schedule.</p>
          )}
          {statusChart.length === 1 && (
            <div className="mt-4">
              <p className="text-sm text-ink-muted">
                All{" "}
                <span className="font-semibold tabular-nums text-ink">
                  {statusChart[0].value}
                </span>{" "}
                flights are <span className="lowercase">{statusChart[0].name}</span>.
              </p>
              <div className="mt-3 h-2 w-full overflow-hidden rounded-full bg-surface-3">
                <div className="h-full w-full rounded-full bg-accent" />
              </div>
              <p className="mt-3 text-xs text-muted">
                No delays or cancellations recorded yet.
              </p>
            </div>
          )}
          {statusChart.length > 1 && (
          <div className="mt-4 flex items-center gap-6">
            <div className="h-60 w-1/2">
              <ResponsiveContainer width="100%" height="100%">
                <PieChart>
                  <Pie
                    data={statusChart}
                    dataKey="value"
                    nameKey="name"
                    innerRadius={45}
                    outerRadius={85}
                    paddingAngle={2}
                    stroke="var(--color-surface)"
                  >
                    {statusChart.map((entry) => (
                      <Cell
                        key={entry.name}
                        fill={STATUS_COLORS[entry.name] ?? "#a2937f"}
                      />
                    ))}
                  </Pie>
                  <Tooltip contentStyle={TOOLTIP_STYLE} />
                </PieChart>
              </ResponsiveContainer>
            </div>
            <ul className="space-y-2 text-sm">
              {statusChart.map((entry) => (
                <li key={entry.name} className="flex items-center gap-2 text-ink-muted">
                  <span
                    className="inline-block h-2.5 w-2.5 rounded-full"
                    style={{
                      backgroundColor: STATUS_COLORS[entry.name] ?? "#a2937f",
                    }}
                  />
                  <span className="capitalize">{entry.name}</span>
                  <span className="tabular-nums text-muted">{entry.value}</span>
                </li>
              ))}
            </ul>
          </div>
          )}
        </div>
      </section>

      <section className="rounded-card border border-line bg-surface shadow-card">
        <div className="border-b border-line px-4 py-3">
          <div className="flex flex-wrap items-baseline justify-between gap-2">
            <h2 className="text-base font-semibold text-ink">Airports</h2>
            <Link to="/network" className="text-xs text-accent hover:underline">
              Network reference →
            </Link>
          </div>
        </div>
        <table className="w-full text-left text-sm">
          <thead className="text-xs uppercase tracking-wide text-muted">
            <tr>
              <th scope="col" className="px-4 py-2.5 font-medium">Code</th>
              <th scope="col" className="px-4 py-2.5 font-medium">Airport</th>
              <th scope="col" className="px-4 py-2.5 font-medium">City</th>
              <th scope="col" className="px-4 py-2.5 font-medium">Country</th>
              <th scope="col" className="px-4 py-2.5 font-medium">UTC</th>
              <th scope="col" className="px-4 py-2.5 font-medium">Gates</th>
              <th scope="col" className="px-4 py-2.5 font-medium">Available</th>
              <th scope="col" className="px-4 py-2.5 font-medium">Flights</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-line">
            {data.airports_summary.map((airport) => (
              <tr key={airport.airport_code}>
                <td className="px-4 py-3 font-mono text-accent">
                  {airport.airport_code}
                </td>
                <td className="px-4 py-3 text-ink">{airport.name}</td>
                <td className="px-4 py-3 text-ink-muted">{airport.city}</td>
                <td className="px-4 py-3 text-xs text-ink-muted">
                  {airport.country}
                </td>
                <td className="px-4 py-3 tabular-nums text-xs text-ink-muted">
                  {airport.timezone_offset >= 0 ? "+" : "−"}
                  {Math.abs(airport.timezone_offset)}
                </td>
                <td className="px-4 py-3 tabular-nums text-ink-muted">
                  {airport.gates}
                </td>
                <td className="px-4 py-3 tabular-nums text-success">
                  {airport.available_gates}
                </td>
                <td className="px-4 py-3 tabular-nums text-ink-muted">
                  {airport.flights}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </section>

      <section className="rounded-card border border-line bg-surface p-5 shadow-card">
        <h2 className="text-base font-semibold text-ink">Recent activity</h2>
        <p className="mt-1 text-xs text-muted">
          All event times are IST, on the 15 Aug 2025 demo day.
        </p>
        {data.recent_activity.length === 0 ? (
          <div className="mt-3">
            <EmptyState title="No activity yet">
              Events appear here as soon as the demo creates a disruption.
            </EmptyState>
          </div>
        ) : (
          <ul className="mt-3 space-y-2 text-sm">
            {data.recent_activity.map((entry) => (
              <li key={entry.id} className="text-ink-muted">
                <span className="font-mono text-xs tabular-nums text-muted">
                  {formatDateTime(entry.created_at)}
                </span>{" "}
                <span className="text-ink">{entry.event_description}</span>
                {entry.source_agent && (
                  <span className="text-xs text-muted"> — {entry.source_agent}</span>
                )}
              </li>
            ))}
          </ul>
        )}
      </section>
    </div>
  );
}

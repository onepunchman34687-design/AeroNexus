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
  { key: "gates", label: "Gates", hint: "across all terminals" },
  { key: "passengers", label: "Passengers", hint: "on record" },
  { key: "bookings", label: "Bookings", hint: "demo records" },
  { key: "connecting_bookings", label: "Connecting", hint: "onward bookings" },
];

const STATUS_COLORS = {
  scheduled: "#64748b",
  boarding: "#3b82f6",
  departed: "#0ea5e9",
  arrived: "#10b981",
  delayed: "#f59e0b",
  cancelled: "#ef4444",
};

const TOOLTIP_STYLE = {
  backgroundColor: "#0a1628",
  border: "1px solid #1e2d4a",
  borderRadius: 8,
  color: "#e2e8f0",
};

// Mirrors FlightDetail: these flights can no longer be simulated.
const LOCKED_STATUSES = ["cancelled", "departed", "arrived"];

const CHART_AXIS_TICK = { fontSize: 12, fill: "#94a3b8" };

function StartStep({ index, title, body, state }) {
  const shell =
    state === "done"
      ? "border-success/40 bg-success/10"
      : state === "next"
        ? "border-accent/50 bg-accent/10"
        : "border-navy-soft";

  const marker =
    state === "done"
      ? "border-success/60 bg-success/20 text-success"
      : state === "next"
        ? "border-accent/60 bg-accent/20 text-accent"
        : "border-navy-soft text-muted";

  return (
    <li className={`rounded-md border p-3 ${shell}`}>
      <div className="flex items-center gap-2">
        <span
          className={`flex h-5 w-5 shrink-0 items-center justify-center rounded-full border text-[10px] font-semibold ${marker}`}
        >
          {state === "done" ? "✓" : index}
        </span>
        <p className="text-sm font-medium text-slate-100">{title}</p>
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
        <h1 className="text-2xl font-semibold text-white">Operations overview</h1>
        <p className="mt-1 text-sm text-slate-400">
          Live counts from the demonstration database. Snapshot{" "}
          {formatDateTime(data.generated_at)} IST.
        </p>
      </div>

      <section className="rounded-lg border border-navy-soft bg-navy-soft/20 p-5">
        <div className="flex flex-wrap items-start justify-between gap-5">
          <div className="max-w-2xl">
            <h2 className="text-base font-semibold text-white">
              Start with a disruption
            </h2>
            <p className="mt-2 text-[15px] leading-relaxed text-slate-400">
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
                className="rounded-md bg-accent px-4 py-2 text-sm font-semibold text-white hover:bg-accent/80"
              >
                Run a cascade demo
              </button>
            ) : (
              <Link
                to="/flights"
                className="rounded-md bg-accent px-4 py-2 text-sm font-semibold text-white hover:bg-accent/80"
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
              className={`rounded-lg border p-5 ${
                urgent
                  ? "border-warning/50 bg-warning/5"
                  : "border-navy-soft bg-navy-soft/20"
              }`}
            >
              <p className="text-xs uppercase tracking-wide text-muted">{card.label}</p>
              <p
                className={`mt-2 text-3xl font-semibold tabular-nums ${
                  urgent ? "text-warning" : "text-white"
                }`}
              >
                {value}
              </p>
              <p className="mt-1 text-xs text-muted">{card.hint}</p>
            </div>
          );
        })}
      </section>

      <section className="grid grid-cols-2 gap-4 md:grid-cols-3 lg:grid-cols-6">
        {INVENTORY_CARDS.map((card) => (
          <div
            key={card.key}
            className="rounded-lg border border-navy-soft bg-navy-soft/40 p-5"
          >
            <p className="text-xs uppercase tracking-wide text-muted">{card.label}</p>
            <p className="mt-2 text-2xl font-semibold tabular-nums text-white">
              {data[card.key] ?? 0}
            </p>
            <p className="mt-1 text-xs text-muted">{card.hint}</p>
          </div>
        ))}
      </section>

      <section className="grid gap-4 lg:grid-cols-2">
        <div className="rounded-lg border border-navy-soft p-5">
          <h2 className="text-base font-semibold text-white">Flights per airport</h2>
          <div className="mt-4 h-60">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={airportChart}>
                <CartesianGrid stroke="#1e2d4a" vertical={false} />
                <XAxis
                  dataKey="airport"
                  stroke="#1e2d4a"
                  tick={CHART_AXIS_TICK}
                />
                <YAxis
                  stroke="#1e2d4a"
                  tick={CHART_AXIS_TICK}
                  allowDecimals={false}
                />
                <Tooltip contentStyle={TOOLTIP_STYLE} cursor={{ fill: "#1e2d4a55" }} />
                <Bar dataKey="flights" name="Flights" fill="#3b82f6" radius={[4, 4, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="rounded-lg border border-navy-soft p-5">
          <h2 className="text-base font-semibold text-white">Flights by status</h2>
          {statusChart.length === 0 && (
            <p className="mt-4 text-sm text-muted">No flights in the schedule.</p>
          )}
          {statusChart.length === 1 && (
            <div className="mt-4">
              <p className="text-sm text-slate-300">
                All{" "}
                <span className="font-semibold tabular-nums text-white">
                  {statusChart[0].value}
                </span>{" "}
                flights are <span className="lowercase">{statusChart[0].name}</span>.
              </p>
              <div className="mt-3 h-2 w-full overflow-hidden rounded-full bg-navy-soft">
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
                    stroke="#0a1628"
                  >
                    {statusChart.map((entry) => (
                      <Cell
                        key={entry.name}
                        fill={STATUS_COLORS[entry.name] ?? "#64748b"}
                      />
                    ))}
                  </Pie>
                  <Tooltip contentStyle={TOOLTIP_STYLE} />
                </PieChart>
              </ResponsiveContainer>
            </div>
            <ul className="space-y-2 text-sm">
              {statusChart.map((entry) => (
                <li key={entry.name} className="flex items-center gap-2 text-slate-300">
                  <span
                    className="inline-block h-2.5 w-2.5 rounded-full"
                    style={{
                      backgroundColor: STATUS_COLORS[entry.name] ?? "#64748b",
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

      <section className="rounded-lg border border-navy-soft">
        <div className="border-b border-navy-soft px-4 py-3">
          <h2 className="text-base font-semibold text-white">Airports</h2>
        </div>
        <table className="w-full text-left text-sm">
          <thead className="text-xs uppercase tracking-wide text-muted">
            <tr>
              <th scope="col" className="px-4 py-2.5 font-medium">Code</th>
              <th scope="col" className="px-4 py-2.5 font-medium">Airport</th>
              <th scope="col" className="px-4 py-2.5 font-medium">City</th>
              <th scope="col" className="px-4 py-2.5 font-medium">Gates</th>
              <th scope="col" className="px-4 py-2.5 font-medium">Available</th>
              <th scope="col" className="px-4 py-2.5 font-medium">Flights</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-navy-soft/60">
            {data.airports_summary.map((airport) => (
              <tr key={airport.airport_code}>
                <td className="px-4 py-3 font-mono text-accent">
                  {airport.airport_code}
                </td>
                <td className="px-4 py-3 text-slate-200">{airport.name}</td>
                <td className="px-4 py-3 text-slate-400">{airport.city}</td>
                <td className="px-4 py-3 tabular-nums text-slate-300">
                  {airport.gates}
                </td>
                <td className="px-4 py-3 tabular-nums text-success">
                  {airport.available_gates}
                </td>
                <td className="px-4 py-3 tabular-nums text-slate-300">
                  {airport.flights}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </section>

      <section className="rounded-lg border border-navy-soft p-5">
        <h2 className="text-base font-semibold text-white">Recent activity</h2>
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
              <li key={entry.id} className="text-slate-400">
                <span className="font-mono text-xs tabular-nums text-muted">
                  {formatDateTime(entry.created_at)}
                </span>{" "}
                <span className="text-slate-200">{entry.event_description}</span>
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

import { useEffect, useMemo, useState } from "react";
import { Link, useNavigate, useSearchParams } from "react-router-dom";
import Badge from "../components/Badge";
import Button from "../components/Button";
import EmptyState from "../components/EmptyState";
import ErrorState from "../components/ErrorState";
import StatusBadge from "../components/StatusBadge";
import { useApi } from "../hooks/useApi";
import { formatTime } from "../utils/format";

const STATUS_OPTIONS = [
  { value: "", label: "All statuses" },
  { value: "scheduled", label: "Scheduled" },
  { value: "boarding", label: "Boarding" },
  { value: "departed", label: "Departed" },
  { value: "arrived", label: "Arrived" },
  { value: "delayed", label: "Delayed" },
  { value: "cancelled", label: "Cancelled" },
];

const CONTROL =
  "w-full rounded-ctl border border-line bg-surface-2 px-3 py-2 text-sm text-ink focus:border-accent focus:outline-none";

function delayCode(flight) {
  if (flight.delay_code == null) return "—";
  const code = String(flight.delay_code).padStart(2, "0");
  return flight.delay_code_letter
    ? `${code} (${flight.delay_code_letter})`
    : code;
}

export default function Flights() {
  const navigate = useNavigate();
  const [searchParams] = useSearchParams();

  const [search, setSearch] = useState(searchParams.get("search") ?? "");
  const [debouncedSearch, setDebouncedSearch] = useState(
    searchParams.get("search") ?? ""
  );
  const [status, setStatus] = useState(searchParams.get("status") ?? "");
  const [airport, setAirport] = useState(searchParams.get("airport") ?? "");
  const [country, setCountry] = useState(searchParams.get("country") ?? "");
  const [carrier, setCarrier] = useState(searchParams.get("carrier") ?? "");
  const [date, setDate] = useState(
    searchParams.get("date") ?? "2025-08-15"
  );

  const { data: airportData } = useApi("/api/airports");
  const { data: airlineData } = useApi("/api/airlines");
  const airports = airportData ?? [];
  const airlines = airlineData ?? [];

  const countries = useMemo(
    () => [...new Set(airports.map((item) => item.country))].sort(),
    [airports]
  );

  // Debounce so typing does not fire a request per keystroke.
  useEffect(() => {
    const timer = setTimeout(() => setDebouncedSearch(search.trim()), 250);
    return () => clearTimeout(timer);
  }, [search]);

  const params = new URLSearchParams();
  if (debouncedSearch) params.set("search", debouncedSearch);
  if (status) params.set("status", status);
  if (airport) params.set("airport", airport);
  if (country) params.set("country", country);
  if (carrier) params.set("carrier", carrier);
  if (date) params.set("date", date);
  const queryString = params.toString();
  const { data, error, loading, reload } = useApi(
    `/api/schedules${queryString ? `?${queryString}` : ""}`
  );

  const flights = data ?? [];
  const domestic = flights.filter((flight) => flight.is_domestic).length;

  function clearFilters() {
    setSearch("");
    setStatus("");
    setAirport("");
    setCountry("");
    setCarrier("");
    setDate("2025-08-15");
  }

  return (
    <div className="flex flex-col gap-6">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <h1 className="text-2xl font-semibold text-ink">Flight schedule</h1>
          <p className="mt-1 text-sm text-ink-muted">
            One simulated operating day, 15 August 2025. Local departure times
            (IST for Indian stations).{" "}
            <Link to="/network" className="text-accent hover:underline">
              Browse the network reference →
            </Link>
          </p>
        </div>
        <p className="text-xs text-muted">
          {loading
            ? "Loading…"
            : `${flights.length} movement(s) · ${domestic} domestic · ${flights.length - domestic} international`}
        </p>
      </div>

      <div className="grid gap-3 rounded-card border border-line bg-surface p-4 shadow-card sm:grid-cols-2 lg:grid-cols-3">
        <label className="lg:col-span-2">
          <span className="mb-1 block text-xs uppercase tracking-wide text-muted">
            Search
          </span>
          <input
            type="search"
            value={search}
            onChange={(event) => setSearch(event.target.value)}
            placeholder="Flight number, carrier or airport code"
            className={CONTROL}
          />
        </label>

        <label>
          <span className="mb-1 block text-xs uppercase tracking-wide text-muted">
            Status
          </span>
          <select
            value={status}
            onChange={(event) => setStatus(event.target.value)}
            className={CONTROL}
          >
            {STATUS_OPTIONS.map((option) => (
              <option key={option.value} value={option.value} className="bg-canvas">
                {option.label}
              </option>
            ))}
          </select>
        </label>

        <label>
          <span className="mb-1 block text-xs uppercase tracking-wide text-muted">
            Airport
          </span>
          <select
            value={airport}
            onChange={(event) => setAirport(event.target.value)}
            className={CONTROL}
          >
            <option value="" className="bg-canvas">
              All airports
            </option>
            {airports.map((item) => (
              <option
                key={item.airport_code}
                value={item.airport_code}
                className="bg-canvas"
              >
                {item.airport_code} · {item.city}
              </option>
            ))}
          </select>
        </label>

        <label>
          <span className="mb-1 block text-xs uppercase tracking-wide text-muted">
            Country
          </span>
          <select
            value={country}
            onChange={(event) => setCountry(event.target.value)}
            className={CONTROL}
          >
            <option value="" className="bg-canvas">
              All countries
            </option>
            {countries.map((item) => (
              <option key={item} value={item} className="bg-canvas">
                {item}
              </option>
            ))}
          </select>
        </label>

        <label>
          <span className="mb-1 block text-xs uppercase tracking-wide text-muted">
            Carrier
          </span>
          <select
            value={carrier}
            onChange={(event) => setCarrier(event.target.value)}
            className={CONTROL}
          >
            <option value="" className="bg-canvas">
              All carriers
            </option>
            {airlines.map((item) => (
              <option key={item.iata_code} value={item.iata_code} className="bg-canvas">
                {item.iata_code} · {item.name}
              </option>
            ))}
          </select>
        </label>

        <label>
          <span className="mb-1 block text-xs uppercase tracking-wide text-muted">
            Date
          </span>
          <input
            type="date"
            value={date}
            onChange={(event) => setDate(event.target.value)}
            className={CONTROL}
          />
        </label>

        <div className="flex items-end">
          <Button variant="ghost" onClick={clearFilters}>
            Clear filters
          </Button>
        </div>
      </div>

      {error && (
        <ErrorState message={error.message} code={error.code} onRetry={reload} />
      )}

      {!error && flights.length === 0 && !loading && (
        <EmptyState title="No flights found">
          Try a different airport, country, carrier or date.
        </EmptyState>
      )}

      {flights.length > 0 && (
        <div className="overflow-x-auto rounded-card border border-line bg-surface shadow-card">
          <table className="w-full min-w-[1120px] text-left text-sm">
            <thead className="text-xs uppercase tracking-wide text-muted">
              <tr className="border-b border-line">
                <th scope="col" className="px-4 py-2.5 font-medium">Flight</th>
                <th scope="col" className="px-4 py-2.5 font-medium">Carrier</th>
                <th scope="col" className="px-4 py-2.5 font-medium">Route</th>
                <th scope="col" className="px-4 py-2.5 font-medium">Aircraft</th>
                <th scope="col" className="px-4 py-2.5 font-medium">Gate</th>
                <th scope="col" className="px-4 py-2.5 font-medium">Sched</th>
                <th scope="col" className="px-4 py-2.5 font-medium">Est</th>
                <th scope="col" className="px-4 py-2.5 font-medium">Delay code</th>
                <th scope="col" className="px-4 py-2.5 font-medium">Pax (est.)</th>
                <th scope="col" className="px-4 py-2.5 font-medium">Status</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-line">
              {flights.map((flight) => {
                const delayed =
                  flight.estimated_departure !== flight.scheduled_departure;
                return (
                  <tr
                    key={flight.id}
                    onClick={(event) => {
                      if (event.target.closest("a")) return;
                      navigate(`/flights/${flight.id}`);
                    }}
                    className="cursor-pointer hover:bg-surface-2"
                  >
                    <td className="px-4 py-3">
                      <Link
                        to={`/flights/${flight.id}`}
                        className="font-mono font-medium text-accent hover:underline"
                      >
                        {flight.flight_number}
                      </Link>
                    </td>
                    <td className="px-4 py-3">
                      <span className="font-mono text-xs text-ink-muted">
                        {flight.airline_code ?? "—"}
                      </span>
                      <span className="block text-xs text-muted">
                        {flight.airline_name ?? flight.airline}
                      </span>
                    </td>
                    <td className="px-4 py-3">
                      <span className="text-ink">{flight.route}</span>
                      <span className="mt-1 block">
                        <Badge
                          tone={flight.is_domestic ? "neutral" : "accent"}
                          size="xs"
                        >
                          {flight.is_domestic ? "Domestic" : "International"}
                        </Badge>
                      </span>
                    </td>
                    <td className="px-4 py-3">
                      <span className="block text-xs text-ink-muted">
                        {flight.aircraft_type ?? "—"}
                      </span>
                      <span className="font-mono text-xs text-muted">
                        {flight.aircraft_tail ?? "—"}
                      </span>
                    </td>
                    <td className="px-4 py-3 font-mono tabular-nums text-ink-muted">
                      {flight.gate_code ?? "—"}
                    </td>
                    <td className="px-4 py-3 tabular-nums text-ink-muted">
                      {formatTime(flight.scheduled_departure)}
                    </td>
                    <td
                      className={`px-4 py-3 tabular-nums ${delayed ? "text-warning" : "text-ink-muted"}`}
                    >
                      {formatTime(flight.estimated_departure)}
                    </td>
                    <td className="px-4 py-3 font-mono tabular-nums text-ink-muted">
                      {delayCode(flight)}
                    </td>
                    <td className="px-4 py-3 tabular-nums text-ink-muted">
                      {flight.passenger_count}
                    </td>
                    <td className="px-4 py-3">
                      <StatusBadge status={flight.status} />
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

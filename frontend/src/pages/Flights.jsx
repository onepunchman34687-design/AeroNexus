import { useEffect, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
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

export default function Flights() {
  const navigate = useNavigate();
  const [search, setSearch] = useState("");
  const [debouncedSearch, setDebouncedSearch] = useState("");
  const [status, setStatus] = useState("");

  // Debounce so typing does not fire a request per keystroke.
  useEffect(() => {
    const timer = setTimeout(() => setDebouncedSearch(search.trim()), 250);
    return () => clearTimeout(timer);
  }, [search]);

  const params = new URLSearchParams();
  if (debouncedSearch) params.set("search", debouncedSearch);
  if (status) params.set("status", status);
  const queryString = params.toString();
  const { data, error, loading, reload } = useApi(
    `/api/flights${queryString ? `?${queryString}` : ""}`
  );

  const flights = data ?? [];

  return (
    <div className="flex flex-col gap-6">
      <div>
        <h1 className="text-2xl font-semibold text-white">Flights</h1>
        <p className="mt-1 text-sm text-slate-400">
          Simulated schedule for 15 August 2025. Departure times are IST.
        </p>
      </div>

      <div className="flex flex-wrap items-end gap-4">
        <label className="flex-1 min-w-[240px]">
          <span className="mb-1 block text-xs uppercase tracking-wide text-muted">
            Search
          </span>
          <input
            type="search"
            value={search}
            onChange={(event) => setSearch(event.target.value)}
            placeholder="Flight number, airline or airport code"
            className="w-full rounded-md border border-navy-soft bg-navy-soft/40 px-3 py-2 text-sm text-slate-100 placeholder:text-slate-500 focus:border-accent focus:outline-none"
          />
        </label>

        <label className="min-w-[180px]">
          <span className="mb-1 block text-xs uppercase tracking-wide text-muted">
            Status
          </span>
          <select
            value={status}
            onChange={(event) => setStatus(event.target.value)}
            className="w-full rounded-md border border-navy-soft bg-navy-soft/40 px-3 py-2 text-sm text-slate-100 focus:border-accent focus:outline-none"
          >
            {STATUS_OPTIONS.map((option) => (
              <option key={option.value} value={option.value} className="bg-navy">
                {option.label}
              </option>
            ))}
          </select>
        </label>

        <span className="pb-2 text-xs text-muted">
          {loading ? "Loading…" : `${flights.length} flight(s)`}
        </span>
      </div>

      {error && (
        <ErrorState message={error.message} code={error.code} onRetry={reload} />
      )}

      {!error && flights.length === 0 && !loading && (
        <EmptyState
          title="No flights found"
          action={
            <Button
              variant="ghost"
              onClick={() => {
                setSearch("");
                setStatus("");
              }}
            >
              Clear filters
            </Button>
          }
        >
          Try a different flight number, airline or airport code.
        </EmptyState>
      )}

      {flights.length > 0 && (
        <div className="overflow-x-auto rounded-lg border border-navy-soft">
          <table className="w-full text-left text-sm">
            <thead className="text-xs uppercase tracking-wide text-muted">
              <tr className="border-b border-navy-soft">
                <th scope="col" className="px-4 py-2.5 font-medium">Flight</th>
                <th scope="col" className="px-4 py-2.5 font-medium">Airline</th>
                <th scope="col" className="px-4 py-2.5 font-medium">Route</th>
                <th scope="col" className="px-4 py-2.5 font-medium">Gate</th>
                <th scope="col" className="px-4 py-2.5 font-medium">Scheduled</th>
                <th scope="col" className="px-4 py-2.5 font-medium">Estimated</th>
                <th scope="col" className="px-4 py-2.5 font-medium">Pax (est.)</th>
                <th scope="col" className="px-4 py-2.5 font-medium">Status</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-navy-soft/60">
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
                    className="cursor-pointer hover:bg-navy-soft/40"
                  >
                    <td className="px-4 py-3">
                      <Link
                        to={`/flights/${flight.id}`}
                        className="font-mono font-medium text-accent hover:underline"
                      >
                        {flight.flight_number}
                      </Link>
                    </td>
                    <td className="px-4 py-3 text-slate-400">{flight.airline}</td>
                    <td className="px-4 py-3 text-slate-200">{flight.route}</td>
                    <td className="px-4 py-3 font-mono tabular-nums text-slate-300">
                      {flight.gate_code ?? "—"}
                    </td>
                    <td className="px-4 py-3 tabular-nums text-slate-300">
                      {formatTime(flight.scheduled_departure)}
                    </td>
                    <td
                      className={`px-4 py-3 tabular-nums ${delayed ? "text-warning" : "text-slate-300"}`}
                    >
                      {formatTime(flight.estimated_departure)}
                    </td>
                    <td className="px-4 py-3 tabular-nums text-slate-300">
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

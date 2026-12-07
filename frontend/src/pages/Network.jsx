import { useMemo, useState } from "react";
import { Link } from "react-router-dom";
import Badge from "../components/Badge";
import EmptyState from "../components/EmptyState";
import ErrorState from "../components/ErrorState";
import PageSkeleton from "../components/LoadingState";
import { useApi } from "../hooks/useApi";

const CONTROL =
  "w-full rounded-ctl border border-line bg-surface-2 px-3 py-2 text-sm text-ink focus:border-accent focus:outline-none";

function Stat({ label, value }) {
  return (
    <div className="rounded-ctl border border-line bg-surface-2 px-3.5 py-2.5">
      <p className="text-[10px] uppercase tracking-wide text-ink-subtle">{label}</p>
      <p className="mt-1 text-lg font-semibold tabular-nums text-ink">{value}</p>
    </div>
  );
}

function utcLabel(offset) {
  if (offset == null) return "—";
  const sign = offset >= 0 ? "+" : "−";
  const absolute = Math.abs(offset);
  const hours = Math.floor(absolute);
  const minutes = Math.round((absolute - hours) * 60);
  return `UTC${sign}${hours}${minutes ? `:${String(minutes).padStart(2, "0")}` : ""}`;
}

export default function Network() {
  const airportsApi = useApi("/api/airports");
  const airlinesApi = useApi("/api/airlines");
  const codesApi = useApi("/api/delay-codes");
  const causesApi = useApi("/api/cancellation-causes");

  const [search, setSearch] = useState("");
  const [country, setCountry] = useState("");

  const airports = airportsApi.data ?? [];
  const airlines = airlinesApi.data ?? [];
  const codes = codesApi.data ?? [];
  const causes = causesApi.data ?? [];

  const countries = useMemo(
    () => [...new Set(airports.map((item) => item.country))].sort(),
    [airports]
  );

  const visibleAirports = airports.filter((airport) => {
    const text = `${airport.airport_code} ${airport.icao_code} ${airport.name} ${airport.city}`.toLowerCase();
    return (
      (!search || text.includes(search.toLowerCase())) &&
      (!country || airport.country === country)
    );
  });

  const error = airportsApi.error || airlinesApi.error || codesApi.error;

  if (airportsApi.loading && !airportsApi.data) {
    return <PageSkeleton rows={4} />;
  }

  if (error) {
    return (
      <ErrorState
        message={error.message}
        code={error.code}
        onRetry={() => {
          airportsApi.reload();
          airlinesApi.reload();
          codesApi.reload();
          causesApi.reload();
        }}
      />
    );
  }

  const groupedCodes = codes.reduce((result, code) => {
    result[code.group] = result[code.group] ?? [];
    result[code.group].push(code);
    return result;
  }, {});
  const groupNames = Object.keys(groupedCodes);

  return (
    <div className="flex flex-col gap-6">
      <div>
        <h1 className="text-2xl font-semibold text-ink">Network reference</h1>
        <p className="mt-1 text-sm text-ink-muted">
          Real airports, carriers and IATA taxonomy behind the simulated
          operating day. Every delay carries an AHM 730 code; every cancellation
          carries a BTS cause.
        </p>
      </div>

      <section className="grid grid-cols-2 gap-2 sm:grid-cols-4">
        <Stat label="Airports" value={airports.length} />
        <Stat label="Countries" value={countries.length} />
        <Stat label="Carriers" value={airlines.length} />
        <Stat label="Delay codes" value={codes.length} />
      </section>

      <section className="rounded-card border border-line bg-surface shadow-card">
        <div className="flex flex-wrap items-end justify-between gap-3 border-b border-line px-4 py-3">
          <div>
            <h2 className="text-base font-semibold text-ink">
              Airports ({visibleAirports.length})
            </h2>
            <p className="mt-1 text-xs text-muted">
              IATA/ICAO identifiers, country, UTC offset, terminal and runway
              counts.
            </p>
          </div>
          <div className="flex flex-wrap gap-2">
            <input
              type="search"
              value={search}
              onChange={(event) => setSearch(event.target.value)}
              placeholder="Code, city or name"
              className={`${CONTROL} w-56`}
            />
            <select
              value={country}
              onChange={(event) => setCountry(event.target.value)}
              className={`${CONTROL} w-44`}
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
          </div>
        </div>
        {visibleAirports.length === 0 ? (
          <div className="p-4">
            <EmptyState title="No airports match">Adjust the filters.</EmptyState>
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full min-w-[980px] text-left text-sm">
              <thead className="text-xs uppercase tracking-wide text-muted">
                <tr>
                  <th scope="col" className="px-4 py-2.5 font-medium">IATA</th>
                  <th scope="col" className="px-4 py-2.5 font-medium">ICAO</th>
                  <th scope="col" className="px-4 py-2.5 font-medium">Airport</th>
                  <th scope="col" className="px-4 py-2.5 font-medium">City</th>
                  <th scope="col" className="px-4 py-2.5 font-medium">Country</th>
                  <th scope="col" className="px-4 py-2.5 font-medium">UTC</th>
                  <th scope="col" className="px-4 py-2.5 font-medium">Term.</th>
                  <th scope="col" className="px-4 py-2.5 font-medium">Rwy</th>
                  <th scope="col" className="px-4 py-2.5 font-medium">Hub</th>
                  <th scope="col" className="px-4 py-2.5 font-medium">Flights</th>
                  <th scope="col" className="px-4 py-2.5 font-medium">
                    <span className="sr-only">Schedule</span>
                  </th>
                </tr>
              </thead>
              <tbody className="divide-y divide-line">
                {visibleAirports.map((airport) => (
                  <tr key={airport.airport_code} className="hover:bg-surface-2">
                    <td className="px-4 py-2.5 font-mono text-accent">
                      {airport.airport_code}
                    </td>
                    <td className="px-4 py-2.5 font-mono text-xs text-muted">
                      {airport.icao_code ?? "—"}
                    </td>
                    <td className="px-4 py-2.5 text-ink">{airport.name}</td>
                    <td className="px-4 py-2.5 text-ink-muted">{airport.city}</td>
                    <td className="px-4 py-2.5 text-ink-muted">{airport.country}</td>
                    <td className="px-4 py-2.5 tabular-nums text-ink-muted">
                      {utcLabel(airport.timezone_offset)}
                    </td>
                    <td className="px-4 py-2.5 tabular-nums text-ink-muted">
                      {airport.terminals}
                    </td>
                    <td className="px-4 py-2.5 tabular-nums text-ink-muted">
                      {airport.runway_count}
                    </td>
                    <td className="px-4 py-2.5 font-mono text-xs text-ink-muted">
                      {airport.hub_airline_code ?? "—"}
                    </td>
                    <td className="px-4 py-2.5 tabular-nums text-ink-muted">
                      {airport.flights}
                    </td>
                    <td className="px-4 py-2.5 text-right">
                      <Link
                        to={`/flights?airport=${airport.airport_code}`}
                        className="text-xs text-accent hover:underline"
                      >
                        Schedule →
                      </Link>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>

      <section className="rounded-card border border-line bg-surface shadow-card">
        <div className="border-b border-line px-4 py-3">
          <h2 className="text-base font-semibold text-ink">
            Carriers ({airlines.length})
          </h2>
        </div>
        <div className="overflow-x-auto">
          <table className="w-full min-w-[640px] text-left text-sm">
            <thead className="text-xs uppercase tracking-wide text-muted">
              <tr>
                <th scope="col" className="px-4 py-2.5 font-medium">IATA</th>
                <th scope="col" className="px-4 py-2.5 font-medium">ICAO</th>
                <th scope="col" className="px-4 py-2.5 font-medium">Carrier</th>
                <th scope="col" className="px-4 py-2.5 font-medium">Country</th>
                <th scope="col" className="px-4 py-2.5 font-medium">Flights</th>
                <th scope="col" className="px-4 py-2.5 font-medium">Aircraft</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-line">
              {airlines.map((airline) => (
                <tr key={airline.iata_code}>
                  <td className="px-4 py-2.5 font-mono text-accent">
                    {airline.iata_code}
                  </td>
                  <td className="px-4 py-2.5 font-mono text-xs text-muted">
                    {airline.icao_code}
                  </td>
                  <td className="px-4 py-2.5 text-ink">{airline.name}</td>
                  <td className="px-4 py-2.5 text-ink-muted">{airline.country}</td>
                  <td className="px-4 py-2.5 tabular-nums text-ink-muted">
                    {airline.flights}
                  </td>
                  <td className="px-4 py-2.5 tabular-nums text-ink-muted">
                    {airline.aircraft}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>

      <section className="rounded-card border border-line bg-surface shadow-card">
        <div className="border-b border-line px-4 py-3">
          <h2 className="text-base font-semibold text-ink">
            IATA AHM 730 delay codes ({codes.length})
          </h2>
          <p className="mt-1 text-xs text-muted">
            Numeric code and two-letter form. Groups follow the published
            taxonomy: airline internal, passengers & baggage, cargo, ramp,
            technical, damage, flight ops, weather, ATFM/ATC and reactionary.
          </p>
        </div>
        <div className="grid gap-2 p-4 md:grid-cols-2">
          {groupNames.map((group) => (
            <details key={group} className="rounded-ctl border border-line bg-surface-2 p-3">
              <summary className="flex cursor-pointer items-center justify-between gap-2 text-sm font-medium text-ink">
                <span>{group}</span>
                <Badge tone="neutral" size="xs">
                  {groupedCodes[group].length}
                </Badge>
              </summary>
              <ul className="mt-2 divide-y divide-line/70">
                {groupedCodes[group].map((code) => (
                  <li key={code.code} className="flex gap-3 py-1.5 text-xs">
                    <span className="w-16 shrink-0 font-mono text-ink-muted">
                      {code.display}
                    </span>
                    <span className="text-ink-muted">{code.description}</span>
                  </li>
                ))}
              </ul>
            </details>
          ))}
        </div>
      </section>

      <section className="rounded-card border border-line bg-surface shadow-card">
        <div className="border-b border-line px-4 py-3">
          <h2 className="text-base font-semibold text-ink">
            BTS cancellation causes ({causes.length})
          </h2>
          <p className="mt-1 text-xs text-muted">
            There is no “late-arriving aircraft” cancellation category; that
            cause applies to delays only.
          </p>
        </div>
        <div className="grid gap-3 p-4 sm:grid-cols-2 lg:grid-cols-4">
          {causes.map((cause) => (
            <div key={cause.code} className="rounded-ctl border border-line bg-surface-2 p-3">
              <div className="flex items-center gap-2">
                <span className="flex h-6 w-6 items-center justify-center rounded-full border border-accent/40 bg-accent/10 font-mono text-xs text-accent">
                  {cause.code}
                </span>
                <p className="text-sm font-medium text-ink">{cause.category}</p>
              </div>
              <p className="mt-2 text-xs leading-relaxed text-muted">
                {cause.description}
              </p>
            </div>
          ))}
        </div>
      </section>
    </div>
  );
}

import { Link } from "react-router-dom";
import Badge from "../components/Badge";
import EmptyState from "../components/EmptyState";
import ErrorState from "../components/ErrorState";
import PageSkeleton from "../components/LoadingState";
import SeverityBadge from "../components/SeverityBadge";
import { useApi } from "../hooks/useApi";
import { formatDateTime } from "../utils/format";

function AnalysisBadge({ count }) {
  return count > 0 ? (
    <Badge tone="accent">{`${count} findings`}</Badge>
  ) : (
    <Badge tone="neutral">Not analyzed</Badge>
  );
}

function RecoveryBadge({ ready }) {
  return ready ? (
    <Badge tone="success">Plan ready</Badge>
  ) : (
    <Badge tone="neutral">Not planned</Badge>
  );
}

export default function Disruptions() {
  const { data, error, loading, reload } = useApi("/api/disruptions");
  const disruptions = data ?? [];

  return (
    <div className="flex flex-col gap-6">
      <div>
        <h1 className="text-2xl font-semibold text-ink">Disruptions</h1>
        <p className="mt-1 text-sm text-ink-muted">
          Every simulated delay and cancellation, in IST on the 15 Aug 2025 demo day.
        </p>
      </div>

      {error && (
        <ErrorState message={error.message} code={error.code} onRetry={reload} />
      )}

      {!error && loading && disruptions.length === 0 && <PageSkeleton rows={2} />}

      {!error && !loading && disruptions.length === 0 && (
        <EmptyState
          title="No disruptions recorded"
          action={
            <Link
              to="/flights"
              className="rounded-ctl bg-accent px-4 py-2 text-sm font-semibold text-on-solid shadow-card transition-colors hover:bg-accent/90"
            >
              Open a flight
            </Link>
          }
        >
          Simulate a delay or cancellation on a flight to create one.
        </EmptyState>
      )}

      {disruptions.length > 0 && (
        <div className="overflow-x-auto rounded-card border border-line bg-surface shadow-card">
          <table className="w-full min-w-[980px] text-left text-sm">
            <thead className="text-xs uppercase tracking-wide text-muted">
              <tr className="border-b border-line">
                <th scope="col" className="px-4 py-2.5 font-medium">Flight</th>
                <th scope="col" className="px-4 py-2.5 font-medium">Type</th>
                <th scope="col" className="px-4 py-2.5 font-medium">Cause / code</th>
                <th scope="col" className="px-4 py-2.5 font-medium">Delay</th>
                <th scope="col" className="px-4 py-2.5 font-medium">Severity</th>
                <th scope="col" className="px-4 py-2.5 font-medium">Analysis</th>
                <th scope="col" className="px-4 py-2.5 font-medium">Recovery</th>
                <th scope="col" className="px-4 py-2.5 font-medium">Created (IST)</th>
                <th scope="col" className="px-4 py-2.5 font-medium">
                  <span className="sr-only">Open</span>
                </th>
              </tr>
            </thead>
            <tbody className="divide-y divide-line">
              {disruptions.map((disruption) => (
                <tr key={disruption.id} className="hover:bg-surface-3/60">
                  <td className="px-4 py-3">
                    <Link
                      to={`/disruptions/${disruption.id}`}
                      className="font-mono font-medium text-accent hover:underline"
                    >
                      {disruption.flight_number ?? "—"}
                    </Link>
                    <span className="ml-2 text-xs text-muted">{disruption.route}</span>
                    <span className="block text-[11px] text-muted">
                      #{disruption.id}
                    </span>
                  </td>
                  <td className="px-4 py-3 capitalize text-ink-muted">
                    {disruption.disruption_type}
                  </td>
                  <td className="px-4 py-3 text-xs text-ink-muted">
                    {disruption.cancellation_cause ? (
                      <span>{disruption.cancellation_cause}</span>
                    ) : disruption.delay_code != null ? (
                      <span className="font-mono">
                        {String(disruption.delay_code).padStart(2, "0")}
                        {disruption.delay_code_letter
                          ? ` (${disruption.delay_code_letter})`
                          : ""}
                      </span>
                    ) : (
                      "—"
                    )}
                  </td>
                  <td className="px-4 py-3 tabular-nums text-ink-muted">
                    {disruption.delay_minutes} min
                  </td>
                  <td className="px-4 py-3">
                    <SeverityBadge severity={disruption.severity} />
                  </td>
                  <td className="px-4 py-3">
                    <AnalysisBadge count={disruption.findings_count} />
                  </td>
                  <td className="px-4 py-3">
                    <RecoveryBadge ready={disruption.has_recovery_plan} />
                  </td>
                  <td className="px-4 py-3 tabular-nums text-ink-muted">
                    {formatDateTime(disruption.created_at)}
                  </td>
                  <td className="px-4 py-3 text-right">
                    <Link
                      to={`/disruptions/${disruption.id}`}
                      className="text-xs text-accent hover:underline"
                    >
                      Open →
                    </Link>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}

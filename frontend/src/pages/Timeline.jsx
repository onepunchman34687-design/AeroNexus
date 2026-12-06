import { useState } from "react";
import EmptyState from "../components/EmptyState";
import ErrorState from "../components/ErrorState";
import PageSkeleton from "../components/LoadingState";
import { useApi } from "../hooks/useApi";
import { formatDateTime } from "../utils/format";

const SEVERITY_DOT = {
  info: "bg-accent",
  warning: "bg-warning",
  critical: "bg-danger",
};

const SEVERITY_FILTERS = [
  { value: "all", label: "All" },
  { value: "warning", label: "Warnings" },
  { value: "critical", label: "Critical" },
];

export default function Timeline() {
  const activity = useApi("/api/activity?limit=100");
  const notifications = useApi("/api/notifications?limit=100");
  const [filter, setFilter] = useState("all");

  const entries = activity.data ?? [];
  const visible =
    filter === "all" ? entries : entries.filter((entry) => entry.severity === filter);

  return (
    <div className="flex flex-col gap-6">
      <div>
        <h1 className="text-2xl font-semibold text-ink">Operations timeline</h1>
        <p className="mt-1 text-sm text-ink-muted">
          Every recorded event, newest first, on the 15 Aug 2025 demo day (IST).
          Notifications are simulated and were never actually sent.
        </p>
      </div>

      <section className="rounded-card border border-line bg-surface p-5 shadow-card">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <h2 className="text-base font-semibold text-ink">
            Activity log ({entries.length})
          </h2>
          <div className="flex flex-wrap gap-1">
            {SEVERITY_FILTERS.map((option) => (
              <button
                key={option.value}
                type="button"
                onClick={() => setFilter(option.value)}
                aria-pressed={filter === option.value}
                className={`rounded-ctl px-3 py-1 text-xs font-medium ${
                  filter === option.value
                    ? "bg-surface-3 text-ink"
                    : "text-ink-muted hover:text-ink"
                }`}
              >
                {option.label}
              </button>
            ))}
          </div>
        </div>

        {activity.error && (
          <div className="mt-3">
            <ErrorState
              message={activity.error.message}
              code={activity.error.code}
              onRetry={activity.reload}
            />
          </div>
        )}

        {!activity.error && activity.loading && !activity.data && (
          <div className="mt-4">
            <PageSkeleton rows={2} />
          </div>
        )}

        {!activity.error && activity.data && entries.length === 0 && (
          <div className="mt-4">
            <EmptyState title="No activity yet">
              Events appear here as the demo creates disruptions.
            </EmptyState>
          </div>
        )}

        {visible.length > 0 && (
          <ol className="mt-4 space-y-3 border-l border-line pl-4 text-sm">
            {visible.map((entry) => (
              <li key={entry.id} className="relative">
                <span
                  aria-hidden
                  className={`absolute -left-[21px] top-1.5 h-2 w-2 rounded-full ${
                    SEVERITY_DOT[entry.severity] ?? SEVERITY_DOT.info
                  }`}
                />
                <p className="text-ink">{entry.event_description}</p>
                <p className="mt-0.5 text-xs text-muted">
                  {formatDateTime(entry.created_at)} IST · {entry.event_type}
                  {entry.source_agent ? ` · ${entry.source_agent}` : ""}
                </p>
              </li>
            ))}
          </ol>
        )}

        {entries.length > 0 && visible.length === 0 && (
          <p className="mt-4 text-sm text-muted">
            No {filter} events recorded.
          </p>
        )}
      </section>

      <section className="rounded-card border border-line bg-surface p-5 shadow-card">
        <h2 className="text-base font-semibold text-ink">
          Simulated notifications ({notifications.data?.length ?? 0})
        </h2>
        <p className="mt-1 text-xs text-warning">
          [SIMULATED] No real notification is sent to any department.
        </p>

        {notifications.error && (
          <div className="mt-3">
            <ErrorState
              message={notifications.error.message}
              code={notifications.error.code}
              onRetry={notifications.reload}
            />
          </div>
        )}

        {!notifications.error &&
          notifications.data &&
          notifications.data.length === 0 && (
            <p className="mt-3 text-sm text-muted">
              None yet. They are created with a recovery plan.
            </p>
          )}

        {notifications.data && notifications.data.length > 0 && (
          <ul className="mt-3 space-y-2 text-sm text-ink-muted">
            {notifications.data.map((notification) => (
              <li key={notification.id}>
                {notification.message}
                <span className="ml-2 text-xs text-muted">
                  {formatDateTime(notification.created_at)} IST
                </span>
              </li>
            ))}
          </ul>
        )}
      </section>
    </div>
  );
}

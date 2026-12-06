import { useState } from "react";
import Badge from "./Badge";
import { formatDateTime } from "../utils/format";

const STATUS_TONES = {
  NORMAL: "success",
  WARNING: "warning",
  CRITICAL: "danger",
  ERROR: "neutral",
  GENERATED: "accent",
  PENDING: "accent",
};

const ISO_DATETIME = /^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}/;

function humanize(key) {
  const spaced = key.replace(/_/g, " ");
  return spaced.charAt(0).toUpperCase() + spaced.slice(1);
}

/** Render an agent detail value (string, number, boolean, array or object). */
function renderValue(value) {
  if (value === null || value === undefined || value === "") return "—";
  if (typeof value === "boolean") return value ? "Yes" : "No";
  if (Array.isArray(value)) {
    if (value.length === 0) return "—";
    return value.map(renderValue).join("; ");
  }
  if (typeof value === "object") {
    return Object.entries(value)
      .map(([key, nested]) => `${humanize(key)}: ${renderValue(nested)}`)
      .join(" · ");
  }
  if (typeof value === "string" && ISO_DATETIME.test(value)) {
    return value.slice(11, 16);
  }
  return String(value);
}

export default function AgentCard({
  icon,
  agent,
  status,
  severity,
  finding,
  details,
  source,
  timestamp,
  badge,
  items,
  note,
}) {
  const [open, setOpen] = useState(true);
  const hasDetails = details && Object.keys(details).length > 0;

  return (
    <div className="rounded-card border border-line bg-surface shadow-card">
      <button
        type="button"
        onClick={() => setOpen((current) => !current)}
        aria-expanded={open}
        className="flex w-full flex-wrap items-center gap-3 px-5 py-3.5 text-left transition-colors hover:bg-surface-2/70"
      >
        <span aria-hidden className="text-lg">
          {icon}
        </span>
        <span className="font-medium text-ink">{agent}</span>
        <Badge tone={STATUS_TONES[status] ?? "accent"}>{status}</Badge>
        {severity && (
          <span className="text-xs capitalize text-ink-subtle">
            {severity} severity
          </span>
        )}
        <span className="ml-auto flex items-center gap-3 text-xs text-ink-subtle">
          {badge && (
            <Badge tone="neutral" size="xs">
              {badge}
            </Badge>
          )}
          <span>{open ? "Hide details" : "Show details"}</span>
        </span>
      </button>

      {open && (
        <div className="border-t border-line px-5 py-4">
          {finding && <p className="text-sm leading-relaxed text-ink">{finding}</p>}

          {hasDetails && (
            <dl className="mt-4 grid gap-4 sm:grid-cols-2">
              {Object.entries(details).map(([key, value]) => (
                <div key={key} className="text-xs">
                  <dt className="uppercase tracking-wide text-ink-subtle">
                    {humanize(key)}
                  </dt>
                  <dd className="mt-1 break-words text-ink-muted">
                    {renderValue(value)}
                  </dd>
                </div>
              ))}
            </dl>
          )}

          {items && items.length > 0 && (
            <ol className="mt-4 list-decimal space-y-1.5 pl-5 text-sm text-ink-muted">
              {items.map((item, index) => (
                <li key={index}>{item}</li>
              ))}
            </ol>
          )}

          {note && <p className="mt-3 text-xs text-warning">{note}</p>}

          <p className="mt-4 text-xs text-ink-subtle">
            {source ? `Source: ${source}` : null}
            {source && timestamp ? " · " : null}
            {timestamp ? `${formatDateTime(timestamp)} IST` : null}
          </p>
        </div>
      )}
    </div>
  );
}

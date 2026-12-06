import { useState } from "react";
import { formatDateTime } from "../utils/format";

const STATUS_STYLES = {
  NORMAL: "border-success/40 bg-success/10 text-success",
  WARNING: "border-warning/40 bg-warning/10 text-warning",
  CRITICAL: "border-danger/40 bg-danger/10 text-danger",
  ERROR: "border-slate-500/40 bg-slate-500/10 text-slate-300",
  GENERATED: "border-accent/40 bg-accent/10 text-accent",
  PENDING: "border-accent/40 bg-accent/10 text-accent",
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
    <div className="rounded-lg border border-navy-soft">
      <button
        type="button"
        onClick={() => setOpen((current) => !current)}
        aria-expanded={open}
        className="flex w-full flex-wrap items-center gap-3 px-4 py-3 text-left hover:bg-navy-soft/40"
      >
        <span aria-hidden className="text-lg">
          {icon}
        </span>
        <span className="font-medium text-slate-100">{agent}</span>
        <span
          className={`rounded-full border px-2.5 py-0.5 text-xs font-semibold ${STATUS_STYLES[status] ?? STATUS_STYLES.PENDING}`}
        >
          {status}
        </span>
        {severity && (
          <span className="text-xs capitalize text-muted">{severity} severity</span>
        )}
        <span className="ml-auto flex items-center gap-3 text-xs text-muted">
          {badge && (
            <span className="rounded border border-navy-soft px-2 py-0.5 font-semibold tracking-wide">
              {badge}
            </span>
          )}
          <span>{open ? "Hide details" : "Show details"}</span>
        </span>
      </button>

      {open && (
        <div className="border-t border-navy-soft px-4 py-3">
          {finding && <p className="text-sm text-slate-200">{finding}</p>}

          {hasDetails && (
            <dl className="mt-3 grid gap-3 sm:grid-cols-2">
              {Object.entries(details).map(([key, value]) => (
                <div key={key} className="text-xs">
                  <dt className="uppercase tracking-wide text-muted">
                    {humanize(key)}
                  </dt>
                  <dd className="mt-0.5 break-words text-slate-300">
                    {renderValue(value)}
                  </dd>
                </div>
              ))}
            </dl>
          )}

          {items && items.length > 0 && (
            <ol className="mt-3 list-decimal space-y-1.5 pl-5 text-sm text-slate-300">
              {items.map((item, index) => (
                <li key={index}>{item}</li>
              ))}
            </ol>
          )}

          {note && <p className="mt-3 text-xs text-warning">{note}</p>}

          <p className="mt-3 text-xs text-muted">
            {source ? `Source: ${source}` : null}
            {source && timestamp ? " · " : null}
            {timestamp ? `${formatDateTime(timestamp)} IST` : null}
          </p>
        </div>
      )}
    </div>
  );
}

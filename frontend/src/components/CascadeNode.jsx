import { useState } from "react";
import Badge from "./Badge";
import SeverityBadge from "./SeverityBadge";
import { formatTime } from "../utils/format";

const KIND_BAR = {
  root: "bg-accent",
  direct: "bg-warning",
  indirect: "bg-line-strong",
};

const KIND_LABEL = {
  root: "Root",
  direct: "Direct",
  indirect: "Indirect",
};

const TYPE_ICONS = {
  flight: "✈️",
  aircraft: "🛩️",
  gate: "🚪",
  passenger_group: "👥",
  baggage_group: "🧳",
  crew: "👨‍✈️",
};

export default function CascadeNode({ impact, depthLimit }) {
  const [open, setOpen] = useState(false);
  const causes = impact.causes ?? [];
  const parent = causes[0] ?? null;
  const extraCauses = Math.max(0, causes.length - 1);
  const projected =
    impact.projected_departure || impact.projected_arrival
      ? `${formatTime(impact.projected_departure)} → ${formatTime(impact.projected_arrival)}`
      : null;
  // Depth is capped so a deep chain never runs off a narrow screen;
  // --indent-step shrinks on small screens (see index.css).
  const indent = Math.min(impact.depth, 3);

  return (
    <li
      className="relative"
      style={{ marginLeft: `calc(${indent} * var(--indent-step))` }}
    >
      {impact.depth > 0 && (
        <span
          aria-hidden
          className="absolute -left-3 inset-y-0 w-[2px] rounded-full bg-line-strong"
        />
      )}
      <div className="relative overflow-hidden rounded-ctl border border-line bg-surface">
        <span
          aria-hidden
          className={`absolute inset-y-0 left-0 w-[3px] ${
            KIND_BAR[impact.kind] ?? KIND_BAR.indirect
          }`}
        />
        <button
          type="button"
          onClick={() => setOpen((current) => !current)}
          aria-expanded={open}
          aria-label={`${KIND_LABEL[impact.kind] ?? impact.kind} impact at depth ${
            impact.depth
          }: ${impact.label}`}
          className="flex w-full flex-wrap items-center gap-x-2 gap-y-1 py-3 pl-4 pr-3 text-left transition-colors hover:bg-surface-2/70"
        >
          <span aria-hidden>{TYPE_ICONS[impact.entity_type] ?? "•"}</span>
          <span className="text-sm font-medium text-ink">{impact.label}</span>
          <Badge
            tone={
              impact.kind === "root"
                ? "accent"
                : impact.kind === "direct"
                  ? "warning"
                  : "neutral"
            }
            size="xs"
          >
            {KIND_LABEL[impact.kind] ?? impact.kind}
          </Badge>
          <SeverityBadge severity={impact.severity} />
          {impact.pre_existing && (
            <span title="Already true before this disruption" className="text-xs text-ink-subtle">
              ⏱
            </span>
          )}
          {projected && (
            <span className="font-mono text-xs tabular-nums text-ink-muted">
              {projected}
            </span>
          )}
          <span className="ml-auto flex items-center gap-2 text-xs text-ink-subtle">
            {parent && (
              <span className="hidden sm:inline">
                from {parent.from_label} · {parent.relationship_label}
                {extraCauses > 0 ? ` +${extraCauses}` : ""}
              </span>
            )}
            <span className="font-mono tabular-nums">d{impact.depth}</span>
          </span>
        </button>

        {open && (
          <div className="border-t border-line px-4 py-3.5">
            <p className="text-sm leading-relaxed text-ink-muted">{impact.explanation}</p>

            {causes.length > 0 && (
              <>
                <p className="mt-3 text-[11px] font-semibold uppercase tracking-wide text-ink-subtle">
                  {causes.length === 1
                    ? "Caused by"
                    : `Converges from ${causes.length} upstream nodes`}
                </p>
                <ul className="mt-2 space-y-1.5 text-xs text-ink-muted">
                  {causes.map((cause, index) => (
                    <li key={`${cause.from}-${cause.relationship}-${index}`}>
                      <span className="font-mono text-ink">{cause.from_label}</span>
                      {" → "}
                      <span className="text-ink">{cause.relationship_label}</span>
                      {" · "}
                      <span className="capitalize">{cause.severity}</span>
                      {cause.pre_existing ? " · pre-existing" : ""}
                      <span className="block text-ink-subtle">{cause.explanation}</span>
                    </li>
                  ))}
                </ul>
              </>
            )}

            {impact.rule && (
              <p className="mt-3 text-[11px] text-ink-subtle">
                Rule: <span className="font-mono text-ink-muted">{impact.rule}</span>
              </p>
            )}

            {impact.depth >= depthLimit && (
              <p className="mt-2 text-xs text-warning">
                Depth limit reached: this node is not expanded further.
              </p>
            )}
          </div>
        )}
      </div>
    </li>
  );
}

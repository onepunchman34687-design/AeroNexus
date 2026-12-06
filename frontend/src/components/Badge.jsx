const TONES = {
  neutral: "border-line bg-surface-2 text-ink-muted",
  accent: "border-accent/35 bg-accent/10 text-accent",
  success: "border-success/35 bg-success/10 text-success",
  warning: "border-warning/35 bg-warning/10 text-warning",
  danger: "border-danger/35 bg-danger/10 text-danger",
  dangerSolid: "border-danger/60 bg-danger/15 text-danger",
};

const SIZES = {
  sm: "px-2.5 py-0.5 text-xs",
  xs: "px-2 py-0.5 text-[10px] uppercase tracking-wide",
};

/** One badge for status, severity, kind and count pills. */
export default function Badge({
  tone = "neutral",
  size = "sm",
  dot = false,
  title,
  className = "",
  children,
}) {
  return (
    <span
      title={title}
      className={`inline-flex items-center gap-1.5 rounded-full border font-medium ${
        SIZES[size] ?? SIZES.sm
      } ${TONES[tone] ?? TONES.neutral} ${className}`}
    >
      {dot && <span aria-hidden className="h-1.5 w-1.5 shrink-0 rounded-full bg-current" />}
      {children}
    </span>
  );
}

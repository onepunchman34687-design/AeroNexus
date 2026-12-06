const VARIANTS = {
  primary: "bg-accent text-on-solid shadow-card hover:bg-accent/90",
  secondary:
    "border border-accent/40 bg-surface text-accent hover:bg-accent/10",
  danger: "bg-danger text-on-solid shadow-card hover:bg-danger/90",
  dangerOutline:
    "border border-danger/45 bg-surface text-danger hover:bg-danger/10",
  warning: "bg-warning text-on-solid shadow-card hover:bg-warning/90",
  ghost:
    "border border-line bg-surface text-ink-muted hover:bg-surface-2 hover:text-ink",
};

/** Button with a busy spinner; `busy` also disables it. */
export default function Button({
  variant = "primary",
  busy = false,
  className = "",
  children,
  ...props
}) {
  return (
    <button
      {...props}
      disabled={props.disabled || busy}
      className={`inline-flex items-center justify-center gap-2 rounded-ctl px-4 py-2 text-sm font-semibold transition-colors disabled:cursor-not-allowed disabled:opacity-55 ${
        VARIANTS[variant] ?? VARIANTS.primary
      } ${className}`}
    >
      {busy && (
        <span
          aria-hidden
          className="h-3.5 w-3.5 shrink-0 animate-spin rounded-full border-2 border-current border-t-transparent"
        />
      )}
      {children}
    </button>
  );
}

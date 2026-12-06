const VARIANTS = {
  primary: "bg-accent text-white hover:bg-accent/80",
  secondary: "border border-accent/60 text-accent hover:bg-accent/10",
  danger: "bg-danger text-white hover:bg-danger/80",
  dangerOutline: "border border-danger/60 text-danger hover:bg-danger/10",
  warning: "bg-warning text-navy hover:bg-warning/80",
  ghost: "border border-navy-soft text-slate-300 hover:bg-navy-soft/60",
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
      className={`inline-flex items-center justify-center gap-2 rounded-md px-4 py-2 text-sm font-semibold disabled:cursor-not-allowed disabled:opacity-60 ${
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

/** One empty-state shape for every page. */
export default function EmptyState({ title, children, action }) {
  return (
    <div className="rounded-card border border-dashed border-line-strong bg-surface/70 p-8 text-center">
      {title && <p className="text-sm font-medium text-ink">{title}</p>}
      {children && (
        <p className="mx-auto mt-1.5 max-w-md text-sm leading-relaxed text-ink-muted">
          {children}
        </p>
      )}
      {action && <div className="mt-4 flex justify-center">{action}</div>}
    </div>
  );
}

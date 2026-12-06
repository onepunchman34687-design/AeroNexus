/** One empty-state shape for every page. */
export default function EmptyState({ title, children, action }) {
  return (
    <div className="rounded-lg border border-dashed border-navy-soft p-8 text-center">
      {title && <p className="text-sm font-medium text-slate-200">{title}</p>}
      {children && (
        <p className="mx-auto mt-1 max-w-md text-sm leading-relaxed text-muted">
          {children}
        </p>
      )}
      {action && <div className="mt-4 flex justify-center">{action}</div>}
    </div>
  );
}

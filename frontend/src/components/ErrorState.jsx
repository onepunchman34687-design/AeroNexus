export default function ErrorState({ message, code, onRetry }) {
  return (
    <div
      role="alert"
      className="flex flex-wrap items-center justify-between gap-4 rounded-card border border-danger/30 bg-danger/10 p-4"
    >
      <div>
        <p className="font-medium text-danger">{message}</p>
        <p className="mt-1 text-xs text-ink-muted">
          {code === "NETWORK_ERROR"
            ? 'Start the backend with "python run.py" in the backend folder, then retry.'
            : "The server responded with an error."}
        </p>
      </div>
      {onRetry && (
        <button
          type="button"
          onClick={onRetry}
          className="rounded-ctl bg-danger px-4 py-2 text-sm font-semibold text-on-solid transition-colors hover:bg-danger/90"
        >
          Retry
        </button>
      )}
    </div>
  );
}

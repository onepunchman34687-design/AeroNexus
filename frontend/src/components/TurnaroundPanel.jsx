import { useState } from "react";
import Badge from "./Badge";
import Button from "./Button";
import ErrorState from "./ErrorState";
import PageSkeleton from "./LoadingState";
import { useApi } from "../hooks/useApi";
import { apiPatch } from "../services/api";
import { formatTime } from "../utils/format";

const STATUS_TONES = {
  completed: "success",
  blocked: "danger",
  in_progress: "accent",
  pending: "neutral",
};

const STATUS_LABELS = {
  completed: "Complete",
  blocked: "Blocked",
  in_progress: "In progress",
  pending: "Pending",
};

export default function TurnaroundPanel({ flightId }) {
  const { data, error, loading, reload } = useApi(
    `/api/flights/${flightId}/turnaround`
  );
  const [busyId, setBusyId] = useState(null);
  const [blocking, setBlocking] = useState(null);
  const [reason, setReason] = useState("");
  const [feedback, setFeedback] = useState(null);

  async function update(task, body) {
    setBusyId(task.id);
    setFeedback(null);
    try {
      const payload = await apiPatch(`/api/turnaround/tasks/${task.id}`, body);
      setFeedback(payload.message);
      setBlocking(null);
      setReason("");
      await reload();
    } catch (err) {
      setFeedback(err.message);
    } finally {
      setBusyId(null);
    }
  }

  if (loading && !data) return <PageSkeleton rows={2} />;
  if (error) {
    return <ErrorState message={error.message} code={error.code} onRetry={reload} />;
  }
  if (!data) return null;

  const late = data.projected_delay_minutes > 0;

  return (
    <section className="rounded-card border border-line bg-surface shadow-card">
      <div className="flex flex-wrap items-start justify-between gap-3 border-b border-line px-4 py-3">
        <div>
          <h2 className="text-base font-semibold text-ink">Turnaround checklist</h2>
          <p className="mt-1 text-xs text-muted">
            Ground-handling milestones for this departure. Blocked or late tasks
            only change the projection; the published schedule is untouched.
          </p>
        </div>
        <Badge tone={data.risk === "blocked" ? "danger" : late ? "warning" : "success"}>
          {data.risk === "blocked"
            ? "Blocked"
            : late
              ? `+${data.projected_delay_minutes} min`
              : "On plan"}
        </Badge>
      </div>

      <div className="grid gap-3 px-4 py-3 sm:grid-cols-3">
        <div>
          <p className="text-[10px] uppercase tracking-wide text-muted">Progress</p>
          <div className="mt-1 flex items-center gap-2">
            <div className="h-1.5 flex-1 overflow-hidden rounded-full bg-surface-3">
              <div
                className="h-full rounded-full bg-accent"
                style={{ width: `${data.progress}%` }}
              />
            </div>
            <span className="text-xs tabular-nums text-ink-muted">
              {data.completed_tasks}/{data.total_tasks}
            </span>
          </div>
        </div>
        <div>
          <p className="text-[10px] uppercase tracking-wide text-muted">
            Projected departure
          </p>
          <p className={`mt-1 text-sm tabular-nums ${late ? "text-warning" : "text-ink"}`}>
            {formatTime(data.projected_departure)}
            {late ? ` (+${data.projected_delay_minutes} min)` : ""}
          </p>
        </div>
        <div>
          <p className="text-[10px] uppercase tracking-wide text-muted">Blocked</p>
          <p className="mt-1 text-sm tabular-nums text-ink">{data.blocked_tasks}</p>
        </div>
      </div>

      {feedback && (
        <p role="status" className="px-4 pb-2 text-xs text-success">
          {feedback}
        </p>
      )}

      {blocking && (
        <div className="mx-4 mb-3 rounded-ctl border border-danger/40 bg-danger/5 p-3">
          <p className="text-xs font-medium text-danger">
            Blocking {blocking.task_name} — what is the reason?
          </p>
          <div className="mt-2 flex flex-wrap gap-2">
            <input
              value={reason}
              onChange={(event) => setReason(event.target.value)}
              placeholder="e.g. Catering truck delayed"
              className="min-w-0 flex-1 rounded-ctl border border-line bg-surface px-3 py-1.5 text-sm text-ink focus:border-accent focus:outline-none"
            />
            <Button
              variant="danger"
              busy={busyId === blocking.id}
              disabled={reason.trim().length < 3}
              onClick={() =>
                update(blocking, { status: "blocked", blocker: reason })
              }
            >
              Save blocker
            </Button>
            <Button variant="ghost" onClick={() => setBlocking(null)}>
              Cancel
            </Button>
          </div>
        </div>
      )}

      <div className="overflow-x-auto border-t border-line">
        <table className="w-full min-w-[720px] text-left text-sm">
          <thead className="text-xs uppercase tracking-wide text-muted">
            <tr>
              <th scope="col" className="px-4 py-2.5 font-medium">Milestone</th>
              <th scope="col" className="px-4 py-2.5 font-medium">Owner</th>
              <th scope="col" className="px-4 py-2.5 font-medium">Target</th>
              <th scope="col" className="px-4 py-2.5 font-medium">Actual</th>
              <th scope="col" className="px-4 py-2.5 font-medium">Status</th>
              <th scope="col" className="px-4 py-2.5 text-right font-medium">Action</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-line">
            {data.tasks.map((task) => (
              <tr key={task.id}>
                <td className="px-4 py-2.5">
                  <span className="text-ink">{task.task_name}</span>
                  {task.blocker && (
                    <span className="mt-0.5 block text-xs text-danger">
                      {task.blocker}
                    </span>
                  )}
                </td>
                <td className="px-4 py-2.5 text-ink-muted">{task.owner}</td>
                <td className="px-4 py-2.5 tabular-nums text-ink-muted">
                  {formatTime(task.target_time)}
                </td>
                <td className="px-4 py-2.5 tabular-nums text-ink-muted">
                  {task.actual_time ? formatTime(task.actual_time) : "—"}
                </td>
                <td className="px-4 py-2.5">
                  <Badge tone={STATUS_TONES[task.status] ?? "neutral"} size="xs">
                    {STATUS_LABELS[task.status] ?? task.status}
                  </Badge>
                </td>
                <td className="px-4 py-2.5">
                  <div className="flex flex-wrap justify-end gap-1.5">
                    {task.status === "blocked" ? (
                      <button
                        type="button"
                        onClick={() => update(task, { status: "pending" })}
                        className="text-xs text-accent hover:underline"
                      >
                        Clear blocker
                      </button>
                    ) : task.status === "completed" ? (
                      <button
                        type="button"
                        onClick={() => update(task, { status: "pending" })}
                        className="text-xs text-muted hover:text-ink hover:underline"
                      >
                        Reopen
                      </button>
                    ) : (
                      <>
                        <button
                          type="button"
                          disabled={busyId === task.id}
                          onClick={() => update(task, { status: "completed" })}
                          className="text-xs font-medium text-success hover:underline disabled:opacity-50"
                        >
                          Complete
                        </button>
                        <button
                          type="button"
                          onClick={() => {
                            setBlocking(task);
                            setReason("");
                            setFeedback(null);
                          }}
                          className="text-xs text-danger hover:underline"
                        >
                          Block
                        </button>
                      </>
                    )}
                  </div>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </section>
  );
}

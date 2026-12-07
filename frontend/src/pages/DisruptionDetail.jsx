import { useState } from "react";
import { Link, useParams } from "react-router-dom";
import AgentCard from "../components/AgentCard";
import Badge from "../components/Badge";
import Button from "../components/Button";
import CancellationPanel from "../components/CancellationPanel";
import CascadePanel from "../components/CascadePanel";
import EmptyState from "../components/EmptyState";
import ErrorState from "../components/ErrorState";
import PageSkeleton from "../components/LoadingState";
import SeverityBadge from "../components/SeverityBadge";
import { useApi } from "../hooks/useApi";
import { apiPost } from "../services/api";
import { formatDateTime, formatTime } from "../utils/format";

// Cards appear in the pipeline order required for the demo.
const AGENT_CARDS = [
  { agent: "Flight Monitoring Agent", icon: "✈️" },
  { agent: "Passenger Impact Agent", icon: "👥" },
  { agent: "Gate Management Agent", icon: "🚪" },
  { agent: "Baggage Management Agent", icon: "🧳" },
  { agent: "Crew Management Agent", icon: "👨‍✈️" },
];

const IDLE_RUN = { busy: false, error: null, message: null };

function StepCell({ index, title, helper, status, action, run }) {
  const shell =
    status === "done"
      ? "border-success/45 bg-surface"
      : status === "next"
        ? "border-accent/60 bg-accent/5"
        : "border-line";

  return (
    <div className={`flex flex-col rounded-card border p-4 ${shell}`}>
      <div className="flex items-center justify-between gap-2">
        <p className="text-[11px] font-semibold uppercase tracking-wide text-muted">
          Step {index}
        </p>
        {status === "done" ? (
          <Badge tone="success" size="xs">
            Done
          </Badge>
        ) : status === "next" ? (
          <Badge tone="accent" size="xs">
            Next
          </Badge>
        ) : (
          <Badge tone="neutral" size="xs">
            Waiting
          </Badge>
        )}
      </div>
      <p className="mt-1 text-sm font-medium text-ink">{title}</p>
      <p className="mt-1 text-xs leading-relaxed text-muted">{helper}</p>
      <div className="mt-3">{action}</div>
      {run?.message && (
        <p role="status" className="mt-2 text-xs leading-relaxed text-success">
          {run.message}
        </p>
      )}
      {run?.error && (
        <p role="alert" className="mt-2 text-xs leading-relaxed text-danger">
          {run.error}
        </p>
      )}
    </div>
  );
}

export default function DisruptionDetail() {
  const { disruptionId } = useParams();
  const { data, error, loading, reload } = useApi(
    `/api/disruptions/${disruptionId}`
  );

  const [analysisRun, setAnalysisRun] = useState(IDLE_RUN);
  const [cascadeRun, setCascadeRun] = useState(IDLE_RUN);
  const [planRun, setPlanRun] = useState(IDLE_RUN);

  async function runStep(setRun, path) {
    setRun({ busy: true, error: null, message: null });
    try {
      const payload = await apiPost(path, {});
      await reload();
      setRun({ busy: false, error: null, message: payload.message });
    } catch (err) {
      setRun({ busy: false, error: err.message, message: null });
    }
  }

  if (loading && !data) {
    return <PageSkeleton rows={3} />;
  }

  if (error) {
    return (
      <div className="flex flex-col gap-4">
        <ErrorState message={error.message} code={error.code} onRetry={reload} />
        <Link to="/disruptions" className="text-sm text-accent hover:underline">
          ← Back to disruptions
        </Link>
      </div>
    );
  }

  if (!data) {
    return <PageSkeleton rows={3} />;
  }

  const {
    disruption,
    flight,
    impacts,
    analysis,
    cascade,
    cancellation,
    recovery_plan: plan,
  } = data;
  const impactsByAgent = Object.fromEntries(
    impacts.map((impact) => [impact.agent_type, impact])
  );

  // Exactly one step is emphasised at a time, in dependency order.
  const nextStep = !analysis.analyzed
    ? "analyze"
    : !cascade
      ? "trace"
      : !plan
        ? "plan"
        : null;
  const statusOf = (key, done) =>
    done ? "done" : nextStep === key ? "next" : "idle";
  const variantOf = (key) => (nextStep === key ? "primary" : "secondary");

  return (
    <div className="flex flex-col gap-6">
      <div>
        <Link to="/disruptions" className="text-xs text-muted hover:text-accent">
          ← Back to disruptions
        </Link>
        <div className="mt-2 flex flex-wrap items-center gap-3">
          <h1 className="text-2xl font-semibold text-ink">
            Disruption #{disruption.id}
          </h1>
          <SeverityBadge severity={disruption.severity} />
          <Badge tone="neutral" className="capitalize">
            {disruption.disruption_type}
          </Badge>
          <Badge tone={disruption.status === "active" ? "accent" : "neutral"} size="xs">
            {disruption.status}
          </Badge>
        </div>
        <p className="mt-1 text-sm text-ink-muted">
          {disruption.flight_number ? (
            <>
              <Link
                to={`/flights/${flight.id}`}
                className="font-mono text-accent hover:underline"
              >
                {disruption.flight_number}
              </Link>{" "}
              · {disruption.route} · {disruption.delay_minutes} min delay · recorded{" "}
              {formatDateTime(disruption.created_at)} IST
            </>
          ) : (
            <>Not linked to a flight · recorded {formatDateTime(disruption.created_at)} IST</>
          )}
        </p>
        {flight && (
          <p className="mt-1 text-xs text-muted">
            Flight {flight.status} · departure {formatTime(flight.scheduled_departure)} →
            estimated {formatTime(flight.estimated_departure)} · gate{" "}
            {flight.gate_code ?? "—"}
          </p>
        )}
      </div>

      <CancellationPanel cancellation={cancellation} />

      <section className="grid gap-3 md:grid-cols-3">
        <StepCell
          index={1}
          title="Analyze the impact"
          helper="Five agents record structured findings for this disruption."
          status={statusOf("analyze", analysis.analyzed)}
          run={analysisRun}
          action={
            <Button
              variant={variantOf("analyze")}
              busy={analysisRun.busy}
              onClick={() => runStep(setAnalysisRun, `/api/agents/run/${disruptionId}`)}
            >
              {analysisRun.busy
                ? "Running agents…"
                : analysis.analyzed
                  ? "Re-run analysis"
                  : "Run agent analysis"}
            </Button>
          }
        />
        <StepCell
          index={2}
          title="Trace the cascade"
          helper="Walk gates, connections, baggage and aircraft rotations."
          status={statusOf("trace", Boolean(cascade))}
          run={cascadeRun}
          action={
            <Button
              variant={variantOf("trace")}
              busy={cascadeRun.busy}
              disabled={!analysis.analyzed}
              onClick={() => runStep(setCascadeRun, `/api/agents/cascade/${disruptionId}`)}
            >
              {cascadeRun.busy
                ? "Tracing…"
                : cascade
                  ? "Re-trace cascade"
                  : "Trace cascade"}
            </Button>
          }
        />
        <StepCell
          index={3}
          title="Plan the recovery"
          helper="Turn the findings into prioritised actions and notifications."
          status={statusOf("plan", Boolean(plan))}
          run={planRun}
          action={
            <Button
              variant={variantOf("plan")}
              busy={planRun.busy}
              disabled={!analysis.analyzed}
              onClick={() => runStep(setPlanRun, `/api/agents/recovery/${disruptionId}`)}
            >
              {planRun.busy
                ? "Planning…"
                : plan
                  ? "Regenerate plan"
                  : "Generate recovery plan"}
            </Button>
          }
        />
      </section>

      <section className="flex flex-col gap-3">
        <div className="flex flex-wrap items-baseline justify-between gap-3">
          <h2 className="text-base font-semibold text-ink">Agent findings</h2>
          <p className="text-xs text-muted">
            {analysis.analyzed
              ? `${analysis.agent_count} findings · last run ${formatDateTime(analysis.last_run_at)} IST`
              : "Not analyzed yet"}
          </p>
        </div>

        {analysis.analyzed ? (
          <div className="flex flex-col gap-3">
            {AGENT_CARDS.map(({ agent, icon }) => {
              const impact = impactsByAgent[agent];
              if (!impact) return null;
              return (
                <AgentCard
                  key={agent}
                  icon={icon}
                  agent={impact.agent}
                  status={impact.status}
                  severity={impact.severity}
                  finding={impact.impact_description}
                  details={impact.details}
                  source={impact.source}
                  timestamp={impact.timestamp}
                  badge={impact.verified ? "VERIFIED" : "CALCULATED"}
                />
              );
            })}
          </div>
        ) : (
          <EmptyState title="No findings yet">
            Run the agent analysis to see what this disruption affects.
          </EmptyState>
        )}
      </section>

      <CascadePanel cascade={cascade} />

      <section className="flex flex-col gap-3">
        <div className="flex flex-wrap items-baseline justify-between gap-3">
          <h2 className="text-base font-semibold text-ink">Recovery plan</h2>
          <p className="text-xs text-muted">
            {analysis.analyzed
              ? "Groq LLM when configured, deterministic fallback otherwise."
              : "Run the agent analysis first; the plan is built only from those findings."}
          </p>
        </div>

        {plan ? (
          <AgentCard
            icon="🤖"
            agent="Recovery Planning Agent"
            status="GENERATED"
            finding={plan.summary}
            details={{
              generation_method:
                plan.generation_method === "groq_llm"
                  ? "Groq LLM"
                  : "Deterministic fallback",
              actions: plan.actions.length,
              notifications: data.notifications.length,
            }}
            items={plan.actions.map(
              (action) =>
                `P${action.priority} · ${action.department}: ${action.action_description}`
            )}
            badge={plan.generation_method === "groq_llm" ? "AI SUGGESTED" : "FALLBACK"}
            timestamp={plan.created_at}
            source="recovery_plans + recovery_actions tables"
          />
        ) : (
          <EmptyState title="No recovery plan yet">
            Generate one after the analysis; every notification it creates is
            simulated.
          </EmptyState>
        )}
      </section>

      <section className="rounded-card border border-line bg-surface p-5 shadow-card">
        <h2 className="text-base font-semibold text-ink">
          Simulated notifications ({data.notifications.length})
        </h2>
        {data.notifications.length === 0 ? (
          <p className="mt-2 text-sm text-muted">
            No notifications recorded. They are created together with the recovery
            plan and always labelled [SIMULATED].
          </p>
        ) : (
          <ul className="mt-3 space-y-2 text-sm">
            {data.notifications.map((notification) => (
              <li key={notification.id} className="text-ink-muted">
                {/* The stored message already starts with the [SIMULATED] label. */}
                {notification.message}
              </li>
            ))}
          </ul>
        )}
      </section>
    </div>
  );
}

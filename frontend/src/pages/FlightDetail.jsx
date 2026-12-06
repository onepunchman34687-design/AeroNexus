import { useEffect, useState } from "react";
import { Link, useParams, useSearchParams } from "react-router-dom";
import ConfirmDialog from "../components/ConfirmDialog";
import Button from "../components/Button";
import ErrorState from "../components/ErrorState";
import PageSkeleton from "../components/LoadingState";
import StatusBadge from "../components/StatusBadge";
import { useApi } from "../hooks/useApi";
import { apiPost } from "../services/api";
import { formatDate, formatDateTime, formatTime } from "../utils/format";

const FEEDBACK_TONES = {
  success: "border-success/40 bg-success/10 text-success",
  danger: "border-danger/40 bg-danger/10 text-danger",
};

function Field({ label, value, hint }) {
  return (
    <div>
      <dt className="text-xs uppercase tracking-wide text-muted">{label}</dt>
      <dd className="mt-1 text-sm tabular-nums text-slate-200">{value}</dd>
      {hint && <p className="mt-1 text-xs text-muted">{hint}</p>}
    </div>
  );
}

export default function FlightDetail() {
  const { flightId } = useParams();
  const { data: flight, error, loading, reload } = useApi(
    `/api/flights/${flightId}`
  );

  const [dialog, setDialog] = useState(null); // "delay" | "cancel" | null
  const [delayMinutes, setDelayMinutes] = useState(45);
  const [busy, setBusy] = useState(false);
  const [feedback, setFeedback] = useState(null);
  const [disruptionId, setDisruptionId] = useState(null);
  const [searchParams, setSearchParams] = useSearchParams();

  // The dashboard launchpad links here with ?simulate=delay so the demo is one click.
  useEffect(() => {
    if (!flight || searchParams.get("simulate") !== "delay") return;
    if (["cancelled", "departed", "arrived"].includes(flight.status)) return;
    setDelayMinutes(45);
    setDialog("delay");
    setSearchParams({}, { replace: true });
  }, [flight, searchParams, setSearchParams]);

  async function submit(path, body) {
    setBusy(true);
    setFeedback(null);
    try {
      const payload = await apiPost(path, body);
      setFeedback({ tone: "success", text: payload.message });
      setDisruptionId(payload.data?.disruption?.id ?? null);
      await reload();
    } catch (err) {
      setFeedback({ tone: "danger", text: err.message });
    } finally {
      setDialog(null);
      setBusy(false);
    }
  }

  if (loading && !flight) {
    return <PageSkeleton rows={2} />;
  }

  if (error) {
    return (
      <div className="flex flex-col gap-4">
        <ErrorState message={error.message} code={error.code} onRetry={reload} />
        <Link to="/flights" className="text-sm text-accent hover:underline">
          ← Back to flights
        </Link>
      </div>
    );
  }

  if (!flight) return null;

  const locked = ["cancelled", "departed", "arrived"].includes(flight.status);
  const delayValue = Number(delayMinutes);
  const delayValid =
    Number.isInteger(delayValue) && delayValue >= 1 && delayValue <= 720;
  const delayText =
    flight.estimated_departure !== flight.scheduled_departure
      ? `${formatTime(flight.estimated_departure)} (was ${formatTime(flight.scheduled_departure)})`
      : formatTime(flight.estimated_departure);

  return (
    <div className="flex flex-col gap-6">
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div>
          <Link to="/flights" className="text-xs text-muted hover:text-accent">
            ← Back to flights
          </Link>
          <div className="mt-2 flex flex-wrap items-center gap-3">
            <h1 className="font-mono text-2xl font-semibold text-white">
              {flight.flight_number}
            </h1>
            <StatusBadge status={flight.status} />
          </div>
          <p className="mt-1 text-sm text-slate-400">
            {flight.route} · {flight.airline} · departure{" "}
            {formatTime(flight.scheduled_departure)} IST
          </p>
        </div>
      </div>

      {feedback && (
        <div
          role="status"
          className={`flex flex-wrap items-center justify-between gap-3 rounded-lg border p-3 text-sm ${FEEDBACK_TONES[feedback.tone] ?? FEEDBACK_TONES.success}`}
        >
          <span>{feedback.text}</span>
          {disruptionId && (
            <Link
              to={`/disruptions/${disruptionId}`}
              className="font-medium underline"
            >
              Open agent analysis →
            </Link>
          )}
        </div>
      )}

      <section className="rounded-lg border border-navy-soft bg-navy-soft/20 p-5">
        <h2 className="text-base font-semibold text-white">Simulate a disruption</h2>
        <p className="mt-2 text-sm text-slate-400">
          These actions only change simulated data. Open the recorded disruption to
          run the agents and generate a recovery plan.
        </p>
        <p className="mt-3 text-xs text-muted">
          Start here — this creates a disruption you can analyze.
        </p>
        <div className="mt-3 flex flex-wrap gap-3">
          <Button
            variant="primary"
            disabled={locked}
            onClick={() => {
              setFeedback(null);
              setDisruptionId(null);
              setDelayMinutes(45);
              setDialog("delay");
            }}
          >
            Simulate 45-minute delay
          </Button>
          <Button
            variant="dangerOutline"
            disabled={locked}
            onClick={() => {
              setFeedback(null);
              setDisruptionId(null);
              setDialog("cancel");
            }}
          >
            Simulate cancellation
          </Button>
        </div>
        {locked && (
          <p className="mt-3 text-xs text-muted">
            This flight is {flight.status}; further simulation is disabled. Reseed
            the demo data to start again.
          </p>
        )}
      </section>

      <section className="rounded-lg border border-navy-soft p-5">
        <h2 className="text-base font-semibold text-white">Flight details</h2>
        <dl className="mt-4 grid grid-cols-2 gap-5 md:grid-cols-4">
          <Field
            label="Gate"
            value={flight.gate_code ?? "—"}
            hint={
              flight.gate_note ??
              (flight.gate?.terminal ? `Terminal ${flight.gate.terminal}` : null)
            }
          />
          <Field
            label="Scheduled departure"
            value={formatTime(flight.scheduled_departure)}
          />
          <Field label="Estimated departure" value={delayText} />
          <Field
            label="Scheduled arrival"
            value={formatTime(flight.scheduled_arrival)}
          />
          <Field
            label="Estimated arrival"
            value={formatTime(flight.estimated_arrival)}
          />
          <Field
            label="Passengers (estimated)"
            value={flight.passenger_count}
            hint="From the flight record, not a verified booking count"
          />
          <Field
            label="Bookings on record"
            value={`${flight.bookings_summary.total} (${flight.bookings_summary.connecting} connecting)`}
          />
          <Field label="Date (IST)" value={formatDate(flight.scheduled_departure)} />
        </dl>
      </section>

      {flight.disruptions.length > 0 && (
        <section className="rounded-lg border border-warning/30 p-5">
          <h2 className="text-base font-semibold text-warning">
            Recorded disruptions
          </h2>
          <ul className="mt-3 space-y-2 text-sm">
            {flight.disruptions.map((disruption) => (
              <li key={disruption.id} className="text-slate-300">
                <span className="font-mono text-xs text-muted">
                  #{disruption.id}
                </span>{" "}
                <span className="capitalize">{disruption.disruption_type}</span> ·{" "}
                <span className="capitalize text-warning">{disruption.severity}</span>{" "}
                · {disruption.description}
                <span className="text-xs text-muted">
                  {" "}
                  ({formatDateTime(disruption.created_at)})
                </span>
              </li>
            ))}
          </ul>
        </section>
      )}

      <section className="rounded-lg border border-navy-soft">
        <div className="border-b border-navy-soft px-4 py-3">
          <h2 className="text-base font-semibold text-white">
            Bookings on record ({flight.bookings_summary.total})
          </h2>
          <p className="mt-1 text-xs text-muted">
            Sample booking data. The flight carries an estimated{" "}
            {flight.passenger_count} passengers in total.
          </p>
        </div>
        <div className="overflow-x-auto">
        <table className="w-full min-w-[640px] text-left text-sm">
          <thead className="text-xs uppercase tracking-wide text-muted">
            <tr>
              <th scope="col" className="px-4 py-2.5 font-medium">Booking</th>
              <th scope="col" className="px-4 py-2.5 font-medium">Passenger</th>
              <th scope="col" className="px-4 py-2.5 font-medium">Seat</th>
              <th scope="col" className="px-4 py-2.5 font-medium">Connecting to</th>
              <th scope="col" className="px-4 py-2.5 font-medium">Status</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-navy-soft/60">
            {flight.bookings_summary.records.map((record) => (
              <tr key={record.booking_reference}>
                <td className="px-4 py-3 font-mono tabular-nums text-slate-300">
                  {record.booking_reference}
                </td>
                <td className="px-4 py-3 text-slate-200">
                  {record.passenger_name}
                  <span className="ml-2 font-mono text-xs text-muted">
                    {record.passenger_reference}
                  </span>
                </td>
                <td className="px-4 py-3 tabular-nums text-slate-400">{record.seat_number}</td>
                <td className="px-4 py-3 tabular-nums text-slate-300">
                  {record.connecting_flight_number ?? "—"}
                </td>
                <td className="px-4 py-3 capitalize text-slate-400">
                  {record.booking_status}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
        </div>
      </section>

      <div className="grid gap-4 lg:grid-cols-2">
        <section className="rounded-lg border border-navy-soft">
          <div className="border-b border-navy-soft px-4 py-3">
            <h2 className="text-base font-semibold text-white">
              Crew on duty ({flight.crew.length})
            </h2>
          </div>
          {flight.crew.length === 0 ? (
            <p className="p-5 text-sm text-muted">No crew assigned.</p>
          ) : (
            <div className="overflow-x-auto">
            <table className="w-full min-w-[520px] text-left text-sm">
              <thead className="text-xs uppercase tracking-wide text-muted">
                <tr>
                  <th scope="col" className="px-4 py-2.5 font-medium">Crew</th>
                  <th scope="col" className="px-4 py-2.5 font-medium">Role</th>
                  <th scope="col" className="px-4 py-2.5 font-medium">Duty</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-navy-soft/60">
                {flight.crew.map((assignment) => (
                  <tr key={assignment.id}>
                    <td className="px-4 py-3 text-slate-200">
                      {assignment.crew_name}
                      <span className="ml-2 font-mono text-xs text-muted">
                        {assignment.crew_reference}
                      </span>
                    </td>
                    <td className="px-4 py-3 capitalize text-slate-400">
                      {assignment.role?.replace("_", " ")}
                    </td>
                    <td className="px-4 py-3 tabular-nums text-slate-300">
                      {formatTime(assignment.duty_start)}–
                      {formatTime(assignment.duty_end)}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
            </div>
          )}
        </section>

        <section className="rounded-lg border border-navy-soft">
          <div className="border-b border-navy-soft px-4 py-3">
            <h2 className="text-base font-semibold text-white">
              Baggage transfers ({flight.baggage_transfers.length})
            </h2>
          </div>
          {flight.baggage_transfers.length === 0 ? (
            <p className="p-5 text-sm text-muted">
              No baggage transfers recorded for this flight.
            </p>
          ) : (
            <ul className="divide-y divide-navy-soft/60 text-sm">
              {flight.baggage_transfers.map((transfer) => (
                <li
                  key={transfer.id}
                  className="flex items-center justify-between px-4 py-2 text-slate-300"
                >
                  <span>
                    {transfer.passenger_reference} →{" "}
                    {transfer.connecting_flight_number}
                  </span>
                  <span className="text-muted">
                    {transfer.scheduled_transfer_time} min available ·{" "}
                    <span className="capitalize">{transfer.transfer_status}</span>
                  </span>
                </li>
              ))}
            </ul>
          )}
        </section>
      </div>

      <ConfirmDialog
        open={dialog === "delay"}
        title={`Delay ${flight.flight_number}?`}
        description="The simulated schedule moves and a disruption record is created with an activity log entry."
        confirmLabel={`Delay ${delayMinutes} min`}
        tone="warning"
        busy={busy}
        confirmDisabled={!delayValid}
        onCancel={() => setDialog(null)}
        onConfirm={() => {
          if (!delayValid) return;
          submit("/api/disruptions/delay", {
            flight_id: flight.id,
            delay_minutes: delayValue,
          });
        }}
      >
        <label className="mt-4 block">
          <span className="mb-1 block text-xs uppercase tracking-wide text-muted">
            Delay (minutes)
          </span>
          <input
            type="number"
            min={1}
            max={720}
            value={delayMinutes}
            onChange={(event) => setDelayMinutes(event.target.value)}
            aria-invalid={!delayValid}
            className={`w-full rounded-md border bg-navy-soft/40 px-3 py-2 text-sm tabular-nums text-slate-100 focus:outline-none ${
              delayValid ? "border-navy-soft focus:border-accent" : "border-danger/60 focus:border-danger"
            }`}
          />
          {!delayValid && (
            <span role="alert" className="mt-1 block text-xs text-danger">
              Enter a whole number of minutes between 1 and 720.
            </span>
          )}
        </label>
      </ConfirmDialog>

      <ConfirmDialog
        open={dialog === "cancel"}
        title={`Cancel ${flight.flight_number}?`}
        description="This marks the flight cancelled in the simulated dataset and records a critical disruption. No real notification is sent."
        confirmLabel="Cancel flight"
        tone="danger"
        busy={busy}
        onCancel={() => setDialog(null)}
        onConfirm={() =>
          submit("/api/disruptions/cancel", { flight_id: flight.id })
        }
      />
    </div>
  );
}

import { useEffect, useState } from "react";
import { useLocation, useNavigate } from "react-router-dom";
import Badge from "./Badge";
import Button from "./Button";
import GuideAvatar from "./GuideAvatar";

const SEEN_KEY = "aeronexus-guide-seen";
const STEP_KEY = "aeronexus-guide-step";

function read(key, fallback) {
  try {
    return localStorage.getItem(key) ?? fallback;
  } catch {
    return fallback;
  }
}

function write(key, value) {
  try {
    localStorage.setItem(key, value);
  } catch {
    /* storage can be unavailable; the tour still works for this session */
  }
}

const STEPS = [
  {
    id: "welcome",
    title: "Welcome to the operations desk",
    body: "I’m the onboarding guide. I’ll walk you through the same loop an operations controller uses: find a flight, simulate a disruption, run the five agents, trace the cascade and plan recovery.",
    tips: [
      "Everything here is simulated — no real flight, passenger or notification is touched.",
      "About five minutes. Close me any time and reopen with the Guide button.",
    ],
  },
  {
    id: "dashboard",
    title: "Start with the shift overview",
    to: "/",
    cta: "Go to dashboard",
    match: "exact",
    body: "The dashboard is your shift picture: open disruptions, recovery plans, flights, airports, carriers and the airport/status breakdowns.",
    tips: [
      "Read FLIGHTS, AIRPORTS and CARRIERS first to see the scale of the day.",
      "“Run a cascade demo” performs delay → agents → cascade → plan in one click.",
    ],
  },
  {
    id: "flights",
    title: "Read the operating schedule",
    to: "/flights",
    cta: "Open flights",
    match: "exact",
    body: "One full operating day of 78 movements. Filter by airport, country, carrier, date or status; each row carries the carrier, aircraft and tail, gate, AHM 730 delay code and domestic/international flag.",
    tips: [
      "Search AI101 to find the scripted demo flight.",
      "Click any row to open the full flight record.",
    ],
  },
  {
    id: "delay",
    title: "Simulate a delay on AI101",
    to: "/flights/1",
    cta: "Open AI101",
    match: "exact",
    body: "AI101 (HYD → BOM) is the demo flight. Scroll to “Simulate a disruption”, choose “Simulate 45-minute delay”, then confirm.",
    tips: [
      "45 minutes moves departure to 10:45 and creates the Gate B4 conflict with AI102.",
      "The success banner links straight to the recorded disruption.",
    ],
  },
  {
    id: "disruption",
    title: "Open the recorded disruption",
    to: "/disruptions",
    cta: "Open disruptions",
    match: "prefix",
    body: "The newest disruption is at the top of the list. Open it, or follow the “Open agent analysis” link from the flight page.",
    tips: [
      "Delays and cancellations share the same disruption detail page.",
      "The three steps always run in order: analyze → trace → plan.",
    ],
  },
  {
    id: "agents",
    title: "Analyze, trace, then plan",
    to: "/disruptions",
    cta: "Back to disruptions",
    match: "prefix",
    body: "On the disruption page, work top to bottom: “Run agent analysis” records the five findings, “Trace cascade” walks gates, connections, baggage, crew and aircraft, and “Generate recovery plan” turns findings into prioritised actions.",
    tips: [
      "Each agent card shows the finding, its source and whether it is calculated or verified.",
      "The cascade tree separates direct impacts from propagated ones.",
      "Every notification is labelled [SIMULATED].",
    ],
  },
  {
    id: "cancellation",
    title: "Try a cancellation flow",
    to: "/flights/9",
    cta: "Open AI301",
    match: "exact",
    body: "Cancellation is more than a status: cause, affected passengers and bags, the broken rotation and unverified rebooking candidates. Open AI301 and choose “Simulate cancellation”.",
    tips: [
      "AI301 is the first leg of the VT-ANA rotation, so it also breaks AI101 and AI201.",
      "The cancellation panel then appears on the disruption detail page.",
    ],
  },
  {
    id: "network",
    title: "Know where the data comes from",
    to: "/network",
    cta: "Open network reference",
    match: "exact",
    body: "The reference desk holds the real identifiers behind the demo: 18 airports in 13 countries with IATA/ICAO codes and UTC offsets, 10 carriers, all 82 AHM 730 delay codes by group, and the four BTS cancellation causes.",
    tips: [
      "Delay code 93 is RA — late arrival of the aircraft from a previous sector.",
      "Use “Schedule →” beside an airport to see its movements.",
    ],
  },
];

const QUICK_ANSWERS = [
  { label: "Delay a flight", step: 3 },
  { label: "Run the agents", step: 5 },
  { label: "Cancellation flow", step: 6 },
];

export default function TutorialBot() {
  const [open, setOpen] = useState(() => read(SEEN_KEY, "false") !== "true");
  const [stepIndex, setStepIndex] = useState(() => {
    const stored = Number(read(STEP_KEY, "0"));
    return Number.isInteger(stored) && stored >= 0 && stored < STEPS.length
      ? stored
      : 0;
  });
  const [finished, setFinished] = useState(false);
  const { pathname } = useLocation();
  const navigate = useNavigate();

  useEffect(() => {
    if (!open) return undefined;
    const onKey = (event) => {
      if (event.key === "Escape") {
        setOpen(false);
        write(SEEN_KEY, "true");
      }
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [open]);

  useEffect(() => {
    if (open) write(STEP_KEY, String(stepIndex));
  }, [open, stepIndex]);

  const step = STEPS[stepIndex];
  const atStep =
    step.to &&
    (step.match === "prefix"
      ? pathname.startsWith(step.to)
      : pathname === step.to);

  function close() {
    setOpen(false);
    write(SEEN_KEY, "true");
  }

  function finish() {
    write(SEEN_KEY, "true");
    setFinished(true);
  }

  function restart() {
    setFinished(false);
    setStepIndex(0);
  }

  function goTo(index) {
    setFinished(false);
    setStepIndex(index);
  }

  return (
    <div className="fixed bottom-4 right-4 z-50 flex flex-col items-end gap-2">
      {open && (
        <aside
          aria-label="Onboarding guide"
          className="w-[min(92vw,380px)] overflow-hidden rounded-card border border-line bg-surface shadow-pop"
        >
          <div className="flex items-start justify-between gap-3 border-b border-line px-4 py-3">
            <div className="flex items-center gap-2">
              <GuideAvatar
                active={open}
                className="h-10 w-[30px] drop-shadow-sm"
              />
              <div>
                <p className="text-sm font-semibold text-ink">AeroNexus Guide</p>
                <p className="text-[11px] text-muted">New-starter walkthrough</p>
              </div>
            </div>
            <button
              type="button"
              onClick={close}
              aria-label="Close guide"
              className="rounded-full px-2 py-1 text-xs text-muted hover:bg-surface-2 hover:text-ink"
            >
              ✕
            </button>
          </div>

          {!finished ? (
            <>
              <div className="border-b border-line px-4 py-3">
                <div className="flex items-center justify-between text-[11px] uppercase tracking-wide text-muted">
                  <span>
                    Step {stepIndex + 1} of {STEPS.length}
                  </span>
                  {atStep ? (
                    <Badge tone="success" size="xs">
                      You’re here
                    </Badge>
                  ) : null}
                </div>
                <div className="mt-2 h-1 overflow-hidden rounded-full bg-surface-3">
                  <div
                    className="h-full rounded-full bg-accent transition-[width] duration-300"
                    style={{
                      width: `${((stepIndex + 1) / STEPS.length) * 100}%`,
                    }}
                  />
                </div>
              </div>

              <div className="max-h-[46vh] overflow-y-auto px-4 py-4">
                <h3 className="text-sm font-semibold text-ink">{step.title}</h3>
                <p className="mt-2 text-sm leading-relaxed text-ink-muted">
                  {step.body}
                </p>
                <ul className="mt-3 space-y-1.5">
                  {step.tips.map((tip) => (
                    <li
                      key={tip}
                      className="flex gap-2 text-xs leading-relaxed text-muted"
                    >
                      <span aria-hidden className="text-accent">
                        •
                      </span>
                      {tip}
                    </li>
                  ))}
                </ul>

                {step.to && !atStep && (
                  <Button
                    variant="secondary"
                    className="mt-4"
                    onClick={() => navigate(step.to)}
                  >
                    {step.cta} →
                  </Button>
                )}
              </div>

              <div className="border-t border-line px-4 py-2.5">
                <p className="text-[10px] uppercase tracking-wide text-muted">
                  Quick answers
                </p>
                <div className="mt-1.5 flex flex-wrap gap-1.5">
                  {QUICK_ANSWERS.map((item) => (
                    <button
                      key={item.label}
                      type="button"
                      onClick={() => goTo(item.step)}
                      className="rounded-full border border-line bg-surface-2 px-2.5 py-1 text-[11px] text-ink-muted hover:border-accent/40 hover:text-ink"
                    >
                      {item.label}
                    </button>
                  ))}
                </div>
              </div>

              <div className="flex items-center justify-between gap-2 border-t border-line px-4 py-3">
                <button
                  type="button"
                  onClick={() => setStepIndex((current) => Math.max(0, current - 1))}
                  disabled={stepIndex === 0}
                  className="text-xs text-ink-muted hover:text-ink disabled:cursor-not-allowed disabled:opacity-40"
                >
                  ← Back
                </button>
                <div className="flex items-center gap-2">
                  <button
                    type="button"
                    onClick={close}
                    className="text-xs text-muted hover:text-ink"
                  >
                    Skip
                  </button>
                  {stepIndex === STEPS.length - 1 ? (
                    <Button variant="primary" onClick={finish}>
                      Finish
                    </Button>
                  ) : (
                    <Button
                      variant="primary"
                      onClick={() =>
                        setStepIndex((current) =>
                          Math.min(STEPS.length - 1, current + 1)
                        )
                      }
                    >
                      Next →
                    </Button>
                  )}
                </div>
              </div>
            </>
          ) : (
            <div className="px-4 py-5">
              <h3 className="text-sm font-semibold text-ink">
                You’re ready to work the desk
              </h3>
              <p className="mt-2 text-sm leading-relaxed text-ink-muted">
                You’ve seen the full loop: a delay, five agent findings, the
                cascade, a recovery plan and a cancellation flow. Use the
                dashboard’s “Run a cascade demo” whenever you want the whole
                sequence in one click.
              </p>
              <div className="mt-4 flex items-center justify-between gap-2">
                <Button variant="ghost" onClick={restart}>
                  Restart tour
                </Button>
                <Button variant="primary" onClick={close}>
                  Close
                </Button>
              </div>
            </div>
          )}
        </aside>
      )}

      <button
        type="button"
        onClick={() => {
          setOpen((current) => !current);
          write(SEEN_KEY, "true");
        }}
        aria-label={open ? "Close onboarding guide" : "Open onboarding guide"}
        className="flex items-center gap-2 rounded-full border border-line bg-surface px-3.5 py-2 text-sm font-medium text-ink shadow-pop transition-colors hover:bg-surface-2"
      >
        <span aria-hidden>🧭</span>
        {open ? "Hide guide" : "Guide"}
      </button>
    </div>
  );
}

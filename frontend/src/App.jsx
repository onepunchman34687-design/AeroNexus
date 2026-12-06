import { useEffect, useState } from "react";
import {
  BrowserRouter,
  Link,
  NavLink,
  Route,
  Routes,
  useLocation,
} from "react-router-dom";
import Badge from "./components/Badge";
import ConfirmDialog from "./components/ConfirmDialog";
import Dashboard from "./pages/Dashboard";
import DisruptionDetail from "./pages/DisruptionDetail";
import Disruptions from "./pages/Disruptions";
import FlightDetail from "./pages/FlightDetail";
import Flights from "./pages/Flights";
import Timeline from "./pages/Timeline";
import { apiPost } from "./services/api";

const NAV_ITEMS = [
  { to: "/", label: "Dashboard", end: true },
  { to: "/flights", label: "Flights" },
  { to: "/disruptions", label: "Disruptions" },
  { to: "/activity", label: "Timeline" },
];

const PAGE_TITLES = {
  "/": "Operations overview",
  "/flights": "Flights",
  "/disruptions": "Disruptions",
  "/activity": "Timeline",
};

function DocumentTitle() {
  const { pathname } = useLocation();

  useEffect(() => {
    const section = pathname.startsWith("/flights/")
      ? "Flight detail"
      : pathname.startsWith("/disruptions/")
        ? "Disruption detail"
        : PAGE_TITLES[pathname] ?? "Not found";
    document.title = `${section} · AeroNexus`;
  }, [pathname]);

  return null;
}

function NotFound() {
  return (
    <div className="rounded-lg border border-dashed border-navy-soft p-8 text-center text-sm text-muted">
      Page not found.{" "}
      <Link to="/" className="text-accent hover:underline">
        Back to dashboard
      </Link>
    </div>
  );
}

function Shell() {
  const [resetOpen, setResetOpen] = useState(false);
  const [resetting, setResetting] = useState(false);
  const [resetError, setResetError] = useState(null);

  async function confirmReset() {
    setResetting(true);
    setResetError(null);
    try {
      await apiPost("/api/admin/reset-seed", {});
      // Full reload so every page refetches the restored baseline.
      window.location.assign("/");
    } catch (err) {
      setResetError(err.message);
      setResetting(false);
    }
  }

  return (
    <div className="flex min-h-screen flex-col bg-navy">
      <DocumentTitle />
      <header className="sticky top-0 z-40 border-b border-navy-soft/80 bg-navy/90 backdrop-blur">
        <div className="mx-auto flex max-w-6xl flex-wrap items-center gap-x-4 gap-y-2 px-6 py-3">
          <Link to="/" className="order-1 flex shrink-0 items-baseline gap-3">
            <span className="text-xl font-semibold tracking-tight text-white">
              AeroNexus
            </span>
            <span className="hidden text-xs text-slate-400 xl:inline">
              AI-Powered Airport Disruption Management
            </span>
          </Link>

          <nav className="order-3 -mx-1 flex w-full items-center gap-1 overflow-x-auto sm:order-2 sm:ml-4 sm:w-auto">
            {NAV_ITEMS.map((item) => (
              <NavLink
                key={item.to}
                to={item.to}
                end={item.end}
                className={({ isActive }) =>
                  `whitespace-nowrap rounded-md px-3 py-1.5 text-sm font-medium transition ${
                    isActive
                      ? "bg-navy-soft text-white"
                      : "text-slate-400 hover:text-slate-200"
                  }`
                }
              >
                {item.label}
              </NavLink>
            ))}
          </nav>

          <div className="order-2 ml-auto flex shrink-0 items-center gap-2 sm:order-3">
            <details className="relative">
              <summary className="flex cursor-pointer list-none items-center gap-1 rounded-md border border-navy-soft px-2.5 py-1.5 text-xs font-medium text-slate-300 marker:content-none hover:bg-navy-soft/60 [&::-webkit-details-marker]:hidden">
                Demo controls
                <span aria-hidden className="text-muted">
                  ⋯
                </span>
              </summary>
              <div className="absolute right-0 z-50 mt-2 w-44 rounded-md border border-navy-soft bg-navy p-1 shadow-xl">
                <button
                  type="button"
                  onClick={() => setResetOpen(true)}
                  className="w-full rounded px-3 py-2 text-left text-xs text-slate-300 hover:bg-navy-soft/60"
                >
                  Reset demo data
                </button>
              </div>
            </details>
            <Badge tone="warning" size="xs">
              Simulated data
            </Badge>
          </div>
        </div>
      </header>

      <main className="mx-auto w-full max-w-6xl flex-1 px-6 py-8">
        <Routes>
          <Route path="/" element={<Dashboard />} />
          <Route path="/flights" element={<Flights />} />
          <Route path="/flights/:flightId" element={<FlightDetail />} />
          <Route path="/disruptions" element={<Disruptions />} />
          <Route path="/activity" element={<Timeline />} />
          <Route
            path="/disruptions/:disruptionId"
            element={<DisruptionDetail />}
          />
          <Route path="*" element={<NotFound />} />
        </Routes>
      </main>

      <footer className="border-t border-navy-soft px-6 py-4 text-center text-xs text-muted">
        Demonstration prototype — all flights, passengers and notifications are
        simulated. Flight search, disruption simulation, the five analysis agents
        and the recovery planner (Groq or deterministic fallback) are live; no
        real notification is ever sent.
      </footer>

      <ConfirmDialog
        open={resetOpen}
        title="Reset demo data?"
        description="Every simulated disruption, agent finding, recovery plan and notification is discarded, and the 2025-08-15 baseline dataset is restored. This cannot be undone."
        confirmLabel="Reset demo data"
        tone="danger"
        busy={resetting}
        onConfirm={confirmReset}
        onCancel={() => {
          setResetOpen(false);
          setResetError(null);
        }}
      >
        {resetError && (
          <p role="alert" className="mt-3 text-sm text-danger">
            {resetError}
          </p>
        )}
      </ConfirmDialog>
    </div>
  );
}

export default function App() {
  return (
    <BrowserRouter>
      <Shell />
    </BrowserRouter>
  );
}

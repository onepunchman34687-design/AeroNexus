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
import ThemeToggle from "./components/ThemeToggle";
import TutorialBot from "./components/TutorialBot";
import Dashboard from "./pages/Dashboard";
import DisruptionDetail from "./pages/DisruptionDetail";
import Disruptions from "./pages/Disruptions";
import FlightDetail from "./pages/FlightDetail";
import Flights from "./pages/Flights";
import Network from "./pages/Network";
import Resources from "./pages/Resources";
import Timeline from "./pages/Timeline";
import Turnaround from "./pages/Turnaround";
import { apiPost } from "./services/api";

const NAV_ITEMS = [
  { to: "/", label: "Dashboard", end: true },
  { to: "/flights", label: "Flights" },
  { to: "/turnaround", label: "Turnaround" },
  { to: "/resources", label: "Resources" },
  { to: "/network", label: "Network" },
  { to: "/disruptions", label: "Disruptions" },
  { to: "/activity", label: "Timeline" },
];

const PAGE_TITLES = {
  "/": "Operations overview",
  "/flights": "Flights",
  "/turnaround": "Turnaround board",
  "/resources": "Resource planning",
  "/network": "Network reference",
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
    <div className="rounded-card border border-dashed border-line-strong bg-surface/60 p-8 text-center text-sm text-ink-muted">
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
    <div className="min-h-screen bg-backdrop p-3 sm:p-4 lg:p-6">
      <div className="mx-auto flex min-h-[calc(100vh-1.5rem)] max-w-[1320px] flex-col overflow-clip rounded-shell border border-line bg-canvas shadow-card">
        <DocumentTitle />

        <header className="relative z-20 border-b border-line bg-surface">
          <div className="mx-auto flex max-w-6xl flex-wrap items-center gap-x-4 gap-y-2 px-5 py-3 sm:px-6">
            <Link to="/" className="order-1 flex shrink-0 items-baseline gap-3">
              <span className="text-xl font-semibold tracking-tight text-ink">
                AeroNexus
              </span>
              <span className="hidden text-xs text-ink-subtle xl:inline">
                AI-Powered Airport Disruption Management
              </span>
            </Link>

            <nav className="order-3 -mx-1 grid w-full grid-cols-2 gap-1 sm:order-2 sm:ml-4 sm:flex sm:w-auto sm:items-center">
              {NAV_ITEMS.map((item) => (
                <NavLink
                  key={item.to}
                  to={item.to}
                  end={item.end}
                  className={({ isActive }) =>
                    `whitespace-nowrap rounded-full px-3.5 py-1.5 text-sm font-medium transition-colors ${
                      isActive
                        ? "bg-surface-3 text-ink shadow-card"
                        : "text-ink-muted hover:bg-surface-2 hover:text-ink"
                    }`
                  }
                >
                  {item.label}
                </NavLink>
              ))}
            </nav>

            <div className="order-2 ml-auto flex shrink-0 items-center gap-2 sm:order-3">
              <Badge tone="warning" size="xs">
                Simulated data
              </Badge>
              <details className="relative">
                <summary className="flex cursor-pointer list-none items-center gap-1 rounded-full border border-line bg-surface px-3 py-1.5 text-xs font-medium text-ink-muted marker:content-none hover:bg-surface-2 hover:text-ink [&::-webkit-details-marker]:hidden">
                  Demo controls
                  <span aria-hidden className="text-ink-subtle">
                    ⋯
                  </span>
                </summary>
                <div className="absolute right-0 z-50 mt-2 w-44 rounded-ctl border border-line bg-surface p-1 shadow-pop">
                  <button
                    type="button"
                    onClick={() => setResetOpen(true)}
                    className="w-full rounded-xs2 px-3 py-2 text-left text-xs text-ink-muted hover:bg-surface-2 hover:text-ink"
                  >
                    Reset demo data
                  </button>
                </div>
              </details>
              <ThemeToggle />
            </div>
          </div>
        </header>

        <main className="mx-auto w-full max-w-6xl flex-1 px-5 py-8 sm:px-6">
          <Routes>
            <Route path="/" element={<Dashboard />} />
            <Route path="/flights" element={<Flights />} />
            <Route path="/flights/:flightId" element={<FlightDetail />} />
            <Route path="/turnaround" element={<Turnaround />} />
            <Route path="/resources" element={<Resources />} />
            <Route path="/network" element={<Network />} />
            <Route path="/disruptions" element={<Disruptions />} />
            <Route path="/activity" element={<Timeline />} />
            <Route
              path="/disruptions/:disruptionId"
              element={<DisruptionDetail />}
            />
            <Route path="*" element={<NotFound />} />
          </Routes>
        </main>

        <footer className="mt-auto border-t border-line px-6 py-5 text-center text-xs text-ink-subtle">
          Demonstration prototype — all flights, passengers and notifications are
          simulated. Flight search, disruption simulation, the five analysis agents
          and the recovery planner (Groq or deterministic fallback) are live; no
          real notification is ever sent.
        </footer>

        <TutorialBot />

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

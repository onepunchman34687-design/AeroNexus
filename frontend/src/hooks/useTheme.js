import { useCallback, useEffect, useState } from "react";

const STORAGE_KEY = "aeronexus-theme";
const OPTIONS = ["light", "dark", "system"];
const DURATION = 460;
const EASING = "cubic-bezier(0.65, 0, 0.35, 1)";

function readPreference() {
  try {
    const stored = localStorage.getItem(STORAGE_KEY);
    return OPTIONS.includes(stored) ? stored : "system";
  } catch {
    return "system";
  }
}

function systemTheme() {
  return window.matchMedia("(prefers-color-scheme: dark)").matches
    ? "dark"
    : "light";
}

/**
 * Theme preference: "light" | "dark" | "system" (persisted).
 * Switching uses the View Transitions API for a circular reveal from the
 * toggle, and falls back to an instant switch where it is unsupported.
 */
export function useTheme() {
  const [preference, setPreferenceState] = useState(readPreference);
  const [resolved, setResolved] = useState(() => {
    const stored = readPreference();
    return stored === "system" ? systemTheme() : stored;
  });

  useEffect(() => {
    const media = window.matchMedia("(prefers-color-scheme: dark)");

    const apply = () => {
      const next =
        preference === "system" ? (media.matches ? "dark" : "light") : preference;
      document.documentElement.dataset.theme = next;
      setResolved(next);
    };

    apply();
    if (preference !== "system") return undefined;
    media.addEventListener("change", apply);
    return () => media.removeEventListener("change", apply);
  }, [preference]);

  const setPreference = useCallback(
    (next, origin) => {
      if (!OPTIONS.includes(next) || next === preference) return;

      const nextResolved = next === "system" ? systemTheme() : next;
      const apply = () => {
        document.documentElement.dataset.theme = nextResolved;
      };

      try {
        localStorage.setItem(STORAGE_KEY, next);
      } catch {
        /* storage can be unavailable; the theme still applies for this session */
      }

      const reduceMotion = window.matchMedia("(prefers-reduced-motion: reduce)")
        .matches;

      if (!document.startViewTransition || nextResolved === resolved || reduceMotion) {
        apply();
      } else {
        const x = origin?.x ?? window.innerWidth - 48;
        const y = origin?.y ?? 48;
        const radius = Math.hypot(
          Math.max(x, window.innerWidth - x),
          Math.max(y, window.innerHeight - y)
        );

        try {
          const transition = document.startViewTransition(apply);
          transition.ready
            .then(() => {
              document.documentElement.animate(
                {
                  clipPath: [
                    `circle(0px at ${x}px ${y}px)`,
                    `circle(${radius}px at ${x}px ${y}px)`,
                  ],
                },
                { duration: DURATION, easing: EASING, pseudoElement: "::view-transition-new(root)" }
              );
            })
            .catch(() => {});
        } catch {
          apply();
        }
      }

      setPreferenceState(next);
      setResolved(nextResolved);
    },
    [preference, resolved]
  );

  return { preference, resolved, setPreference };
}

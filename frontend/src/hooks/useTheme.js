import { useCallback, useEffect, useState } from "react";

const STORAGE_KEY = "aeronexus-theme";
const OPTIONS = ["light", "dark", "system"];
// Matches the view-transition / theme-fade duration in index.css.
const FADE_MS = 260;

let fadeTimer;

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
 * Switching cross-fades the two rendered states with the View Transitions API
 * (a compositor-friendly opacity fade), or briefly enables CSS colour
 * transitions where that API is unavailable. Reduced motion switches instantly.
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
    (next) => {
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

      if (reduceMotion || nextResolved === resolved) {
        apply();
      } else if (document.startViewTransition) {
        try {
          document.startViewTransition(apply);
        } catch {
          apply();
        }
      } else {
        // No View Transitions: fade the affected colours instead of snapping.
        const root = document.documentElement;
        root.classList.add("theme-fade");
        apply();
        window.clearTimeout(fadeTimer);
        fadeTimer = window.setTimeout(
          () => root.classList.remove("theme-fade"),
          FADE_MS + 40
        );
      }

      setPreferenceState(next);
      setResolved(nextResolved);
    },
    [preference, resolved]
  );

  return { preference, resolved, setPreference };
}

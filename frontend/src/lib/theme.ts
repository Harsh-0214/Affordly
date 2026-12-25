import { useSyncExternalStore } from "react";
import { parseTheme, type Theme, THEME_COOKIE } from "./theme-cookie";

export type ThemeChoice = Theme | "system";

const ONE_YEAR = 31_536_000;
const CHANGED = "themechange";
const DARK = "(prefers-color-scheme: dark)";

function subscribe(onChange: () => void): () => void {
  const device = matchMedia(DARK);
  device.addEventListener("change", onChange);
  addEventListener(CHANGED, onChange);
  return () => {
    device.removeEventListener("change", onChange);
    removeEventListener(CHANGED, onChange);
  };
}

function currentChoice(): ThemeChoice {
  return parseTheme(document.documentElement.dataset.theme) ?? "system";
}

function currentTheme(): Theme {
  const choice = currentChoice();
  if (choice !== "system") return choice;
  return matchMedia(DARK).matches ? "dark" : "light";
}

/** What the person picked. */
export function useThemeChoice(): ThemeChoice {
  return useSyncExternalStore(subscribe, currentChoice, () => "system");
}

/** What is on screen now, after following the device if nothing was picked. */
export function useTheme(): Theme {
  return useSyncExternalStore(subscribe, currentTheme, () => "light");
}

function apply(choice: ThemeChoice) {
  const root = document.documentElement;
  // A cookie, not local storage, so the server can send the right colours from the first paint.
  if (choice === "system") {
    delete root.dataset.theme;
    document.cookie = `${THEME_COOKIE}=; path=/; max-age=0; samesite=lax`;
  } else {
    root.dataset.theme = choice;
    document.cookie = `${THEME_COOKIE}=${choice}; path=/; max-age=${ONE_YEAR}; samesite=lax`;
  }
  dispatchEvent(new Event(CHANGED));
}

/** Changes the theme. Where the browser can, the new colours spread out from the given point. */
export function setTheme(choice: ThemeChoice, from?: { x: number; y: number }) {
  const still = matchMedia("(prefers-reduced-motion: reduce)").matches;
  if (!from || still || !document.startViewTransition) {
    apply(choice);
    return;
  }
  const { x, y } = from;
  const reach = Math.hypot(Math.max(x, innerWidth - x), Math.max(y, innerHeight - y));
  const spread = document.startViewTransition(() => apply(choice));
  spread.ready
    .then(() =>
      document.documentElement.animate(
        { clipPath: [`circle(0 at ${x}px ${y}px)`, `circle(${reach}px at ${x}px ${y}px)`] },
        {
          duration: 550,
          easing: "cubic-bezier(0.22, 1, 0.36, 1)",
          pseudoElement: "::view-transition-new(root)",
        },
      ),
    )
    .catch(() => undefined);
}

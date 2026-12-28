import { useSyncExternalStore } from "react";
import { paletteFor, TODAY } from "./palette";
import {
  COLOUR_COOKIE,
  OLD_COLOUR_COOKIE,
  parseColour,
  parseTheme,
  type Theme,
  THEME_COOKIE,
} from "./theme-cookie";

export type ThemeChoice = Theme | "system";

const ONE_YEAR = 31_536_000;
const CHANGED = "themechange";
const DARK = "(prefers-color-scheme: dark)";

// Cookies, not local storage, so the server can send the right colours from the first paint.
function keep(cookie: string, value: string) {
  document.cookie = `${cookie}=${value}; path=/; max-age=${ONE_YEAR}; samesite=lax`;
}

function forget(cookie: string) {
  document.cookie = `${cookie}=; path=/; max-age=0; samesite=lax`;
}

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
  if (choice === "system") {
    delete root.dataset.theme;
    forget(THEME_COOKIE);
  } else {
    root.dataset.theme = choice;
    keep(THEME_COOKIE, choice);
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

function colourIn(cookie: string): string | undefined {
  const pair = document.cookie.split("; ").find((part) => part.startsWith(`${cookie}=`));
  return parseColour(pair?.slice(cookie.length + 1));
}

/** The colour this device had before colours belonged to accounts. It can be taken only once. */
export function takeOldColour(): string | undefined {
  const old = colourIn(OLD_COLOUR_COOKIE);
  forget(OLD_COLOUR_COOKIE);
  return old;
}

/** Puts the app in the colour of the account that is signed in. */
export function matchColour(hex: string | null) {
  if (hex) saveColour(hex);
  else clearColour();
}

/** Puts the whole app in this colour, without keeping it yet. */
export function showColour(hex: string) {
  const { style } = document.documentElement;
  for (const [name, value] of Object.entries(paletteFor(hex))) {
    style.setProperty(name, value);
  }
}

export function saveColour(hex: string) {
  showColour(hex);
  keep(COLOUR_COOKIE, hex);
}

/** Back to the colours the app comes in. */
export function clearColour() {
  forget(COLOUR_COOKIE);
  const root = document.documentElement;
  for (const token of Object.keys(TODAY)) root.style.removeProperty(`--color-${token}`);
  if (root.style.length === 0) root.removeAttribute("style");
}

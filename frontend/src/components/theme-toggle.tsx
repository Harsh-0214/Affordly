"use client";

import type { MouseEvent } from "react";
import { setTheme, useTheme } from "@/lib/theme";
import { Icon } from "./ui/icon";

export function ThemeToggle({ className, showLabel }: { className: string; showLabel?: boolean }) {
  const next = useTheme() === "dark" ? "light" : "dark";
  const label = next === "dark" ? "Dark mode" : "Light mode";

  function change(event: MouseEvent<HTMLButtonElement>) {
    const box = event.currentTarget.getBoundingClientRect();
    setTheme(next, { x: box.left + box.width / 2, y: box.top + box.height / 2 });
  }

  return (
    <button
      type="button"
      onClick={change}
      aria-label={showLabel ? undefined : label}
      className={className}
    >
      <Icon name={next === "dark" ? "moon" : "sun"} />
      {showLabel && label}
    </button>
  );
}

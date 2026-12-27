const PATHS = {
  overview: "M4 17l5-6 4 3 7-9M4 21h16",
  spending: "M6 3h12v18l-3-2-3 2-3-2-3 2zM9.5 8h5M9.5 12h5",
  ask: "M4 5h16v11h-9l-5 4v-4H4zM8.5 10.5h.01M12 10.5h.01M15.5 10.5h.01",
  afford: "M12 3l8 4v5c0 5-3.5 8-8 9-4.5-1-8-4-8-9V7zM9 12l2.2 2.2L15.5 10",
  budget: "M4 7h9M17 7h3M4 17h3M11 17h9M15 5v4M9 15v4",
  scale: "M12 4v16M8 20h8M5 7h14M5 7l-2.5 6a2.7 2.7 0 0 0 5 0zM19 7l-2.5 6a2.7 2.7 0 0 0 5 0z",
  months: "M4 5h16v15H4zM4 10h16M9.5 10v10M15 10v10M8 3v4M16 3v4",
  invest: "M4 20V4M4 20h16M8 15l3.5-4 3 2.5L20 7M16 7h4v4",
  plus: "M12 5v14M5 12h14",
  left: "M14.5 6 8.5 12l6 6",
  right: "M9.5 6l6 6-6 6",
  up: "M6 14.5l6-6 6 6",
  down: "M6 9.5l6 6 6-6",
  file: "M6 3h8l4 4v14H6zM14 3v4h4M9 12h6M9 16h6",
  layout: "M4 4h7v9H4zM13 4h7v5h-7zM13 11h7v9h-7zM4 15h7v5H4z",
  alert: "M12 4 2.5 20h19zM12 10v4.5M12 17.5h.01",
  accounts:
    "M4 7.5A2.5 2.5 0 0 1 6.5 5H17v3M4 7.5A2.5 2.5 0 0 0 6.5 10H20v9H6.5A2.5 2.5 0 0 1 4 16.5zM16 14.5h.01",
  goals: "M6 21V4M6 5h12l-2.5 4L18 13H6",
  house: "M4 11l8-7 8 7M6 9.5V20h12V9.5M10 20v-6h4v6",
  import: "M12 4v11M7.5 10.5 12 15l4.5-4.5M4 20h16",
  settings:
    "M12 9a3 3 0 1 0 0 6 3 3 0 0 0 0-6M12 3v3M12 18v3M3 12h3M18 12h3M5.6 5.6l2.2 2.2M16.2 16.2l2.2 2.2M18.4 5.6l-2.2 2.2M7.8 16.2l-2.2 2.2",
  more: "M5 12h.01M12 12h.01M19 12h.01",
  exit: "M14 4H5v16h9M10 12h10M16.5 8.5 20 12l-3.5 3.5",
  sun: "M12 8a4 4 0 1 0 0 8 4 4 0 0 0 0-8M12 2.5v2M12 19.5v2M2.5 12h2M19.5 12h2M5.3 5.3l1.4 1.4M17.3 17.3l1.4 1.4M18.7 5.3l-1.4 1.4M6.7 17.3l-1.4 1.4",
  moon: "M20 14.5A8.5 8.5 0 0 1 9.5 4 8.5 8.5 0 1 0 20 14.5",
  check: "M5 12.5l4.5 4.5L19 7.5",
  clock: "M12 3a9 9 0 1 0 0 18 9 9 0 0 0 0-18M12 7v5l3.5 2",
  cross: "M7 7l10 10M17 7 7 17",
} as const;

export type IconName = keyof typeof PATHS;

/** Always decoration. The words beside an icon carry the meaning. */
export function Icon({
  name,
  className = "size-5",
  draw = false,
}: {
  name: IconName;
  className?: string;
  draw?: boolean;
}) {
  return (
    <svg
      aria-hidden
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth={name === "more" ? 2.6 : 1.8}
      strokeLinecap="round"
      strokeLinejoin="round"
      className={`shrink-0 ${className}`}
    >
      <path
        d={PATHS[name]}
        {...(draw && { pathLength: 1, strokeDasharray: 1, className: "animate-draw" })}
      />
    </svg>
  );
}

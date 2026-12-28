import Link from "next/link";
import type { ReactNode } from "react";
import { Icon, type IconName } from "./ui/icon";

/** One line that leads somewhere, in the list of small things to do. */
export function Nudge({
  href,
  icon,
  title,
  children,
}: {
  href: string;
  icon: IconName;
  title: string;
  children: ReactNode;
}) {
  return (
    <li>
      <Link
        href={href}
        className="group -mx-3 flex min-h-15 items-center gap-4 rounded-sm px-3 py-2 transition-colors hover:bg-canvas"
      >
        <span
          aria-hidden
          className="flex size-10 shrink-0 items-center justify-center rounded-sm bg-tint text-accent"
        >
          <Icon name={icon} />
        </span>
        <span className="min-w-0 grow">
          <strong className="block">{title}</strong>{" "}
          <span className="block text-sm break-words text-ink-soft">{children}</span>
        </span>
        <Icon
          name="right"
          className="shrink-0 text-ink-soft transition-transform duration-150 group-hover:translate-x-0.5"
        />
      </Link>
    </li>
  );
}

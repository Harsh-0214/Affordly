"use client";

import Link from "next/link";
import { type ReactNode, useState } from "react";
import { Button } from "../ui/button";
import { Icon } from "../ui/icon";

/** One line in a list, with its amount, that opens in place to be edited or removed. */
export function Row({
  name,
  href,
  amount,
  lead,
  detail,
  editForm,
  confirm,
}: {
  name: string;
  /** A page with more about it. */
  href?: string;
  amount: ReactNode;
  lead?: ReactNode;
  detail: ReactNode;
  editForm: (close: () => void, remove: () => void) => ReactNode;
  confirm: (close: () => void) => ReactNode;
}) {
  const [panel, setPanel] = useState<"edit" | "remove">();
  const close = () => setPanel(undefined);
  return (
    <li className="py-4">
      <div className="flex items-start gap-4">
        {lead}
        <div className="min-w-0 grow">
          <h3 className="text-base break-words">
            {href ? (
              <Link
                href={href}
                className="group -my-2 inline-flex min-h-11 max-w-full items-center gap-1.5 underline-offset-4 hover:underline"
              >
                <span className="min-w-0">{name}</span>
                <Icon
                  name="right"
                  className="size-4 text-accent transition-transform duration-150 ease-glide group-hover:translate-x-0.5"
                />
              </Link>
            ) : (
              name
            )}
          </h3>
          <div className="text-sm text-ink-soft">{detail}</div>
        </div>
        <div className="flex shrink-0 flex-col items-end">
          <p>{amount}</p>
          {!panel && (
            <Button
              look="quiet"
              className="-mr-3 px-3! font-normal!"
              aria-label={`Edit ${name}`}
              onClick={() => setPanel("edit")}
            >
              Edit
            </Button>
          )}
        </div>
      </div>
      {panel && (
        <div className="mt-4 animate-rise">
          {panel === "edit" ? editForm(close, () => setPanel("remove")) : confirm(close)}
        </div>
      )}
    </li>
  );
}

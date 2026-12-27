"use client";

import { Dialog as Radix } from "radix-ui";
import type { ReactNode } from "react";
import { Icon } from "./icon";

/** A sheet from the bottom on a phone, and a window in the middle on anything wider. */
export function Dialog({
  title,
  about,
  wide = false,
  close,
  children,
}: {
  title: string;
  about?: ReactNode;
  wide?: boolean;
  close: () => void;
  children: ReactNode;
}) {
  return (
    <Radix.Root open onOpenChange={(open) => !open && close()}>
      <Radix.Portal>
        <Radix.Overlay className="fixed inset-0 z-30 animate-fade bg-black/60" />
        <Radix.Content
          {...(!about && { "aria-describedby": undefined })}
          className={`fixed inset-x-0 bottom-0 z-40 max-h-[92dvh] animate-sheet-in overflow-y-auto rounded-t-md bg-surface p-5 pb-8 sm:inset-0 sm:m-auto sm:h-fit sm:animate-rise sm:rounded-md sm:p-7 ${wide ? "sm:max-w-4xl" : "sm:max-w-lg"}`}
        >
          <div className="mb-5 flex items-start justify-between gap-4">
            <div>
              <Radix.Title className="text-xl">{title}</Radix.Title>
              {about && (
                <Radix.Description className="mt-1.5 text-ink-soft">{about}</Radix.Description>
              )}
            </div>
            <Radix.Close
              aria-label="Close"
              className="-mt-2 -mr-2 flex size-11 shrink-0 items-center justify-center rounded-sm hover:bg-canvas"
            >
              <Icon name="cross" />
            </Radix.Close>
          </div>
          {children}
        </Radix.Content>
      </Radix.Portal>
    </Radix.Root>
  );
}

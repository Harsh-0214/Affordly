import type { ReactNode } from "react";
import { type ApiError, messageFrom } from "@/lib/api";
import { Button } from "./button";
import { Icon } from "./icon";

export function ErrorNote({ children }: { children: ReactNode }) {
  return (
    <div role="alert" className="animate-rise rounded-sm bg-stop-pale px-4 py-3 text-stop">
      <span className="font-bold">Problem: </span>
      {children}
    </div>
  );
}

export function SuccessNote({ children }: { children: ReactNode }) {
  return (
    <div
      role="status"
      className="flex animate-rise items-center gap-3 rounded-sm bg-go-pale px-4 py-3 text-go"
    >
      <Icon name="check" draw />
      <p>{children}</p>
    </div>
  );
}

export function LoadFailed({ error, retry }: { error: ApiError; retry: () => void }) {
  return (
    <div className="max-w-prose space-y-4">
      <ErrorNote>{messageFrom(error)}</ErrorNote>
      <Button look="secondary" onClick={retry}>
        Try again
      </Button>
    </div>
  );
}

const SHIMMER =
  "animate-shimmer bg-[linear-gradient(100deg,var(--color-line)_35%,var(--color-canvas)_50%,var(--color-line)_65%)] bg-[length:200%_100%]";

export function Loading({ what }: { what: string }) {
  return (
    <div role="status" className="space-y-4">
      <span className="sr-only">Loading {what}</span>
      <div aria-hidden className="animate-fade space-y-4 [animation-delay:120ms]">
        <div className={`h-12 w-3/4 max-w-lg rounded-sm ${SHIMMER}`} />
        <div className={`h-5 w-1/2 max-w-sm rounded-full ${SHIMMER}`} />
        <div className={`mt-8 h-64 rounded-md ${SHIMMER}`} />
      </div>
    </div>
  );
}

export function EmptyState({
  title,
  children,
  action,
}: {
  title: string;
  children: ReactNode;
  action: ReactNode;
}) {
  return (
    <section className="max-w-xl animate-rise rounded-md border border-line bg-surface p-7 sm:p-10">
      <h2 className="text-2xl">{title}</h2>
      <div className="mt-2 text-ink-soft">{children}</div>
      <div className="mt-6">{action}</div>
    </section>
  );
}

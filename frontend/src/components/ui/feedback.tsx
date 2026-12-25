import type { ReactNode } from "react";
import { type ApiError, messageFrom } from "@/lib/api";
import { Button } from "./button";

export function ErrorNote({ children }: { children: ReactNode }) {
  return (
    <div role="alert" className="rounded-sm bg-stop-pale px-4 py-3 text-stop">
      <span className="font-bold">Problem: </span>
      {children}
    </div>
  );
}

export function SuccessNote({ children }: { children: ReactNode }) {
  return (
    <div role="status" className="rounded-sm bg-go px-4 py-3 text-white">
      {children}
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

export function Loading({ what }: { what: string }) {
  return (
    <div role="status" className="space-y-4">
      <span className="sr-only">Loading {what}</span>
      <div aria-hidden className="animate-pulse space-y-4">
        <div className="h-9 w-3/4 max-w-lg rounded-sm bg-line" />
        <div className="h-5 w-1/2 max-w-sm rounded-sm bg-line" />
        <div className="h-56 rounded-md bg-line/60" />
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
    <section className="max-w-xl rounded-md bg-paper p-6 sm:p-8">
      <h2 className="text-xl">{title}</h2>
      <div className="mt-2 text-ink-soft">{children}</div>
      <div className="mt-6">{action}</div>
    </section>
  );
}

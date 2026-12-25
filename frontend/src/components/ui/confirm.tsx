import type { ReactNode } from "react";
import { useAction } from "@/lib/hooks";
import { Button } from "./button";
import { ErrorNote } from "./feedback";

/** Asks in place, right where the person pressed, before something is gone for good. */
export function Confirm({
  title,
  confirmLabel,
  action,
  close,
  children,
}: {
  title: string;
  confirmLabel: string;
  action: () => Promise<unknown>;
  close: () => void;
  children: ReactNode;
}) {
  const { run, busy, error } = useAction();
  return (
    <div role="group" aria-label={title} className="animate-rise space-y-3">
      <p>{children}</p>
      {error && <ErrorNote>{error}</ErrorNote>}
      <div className="flex flex-wrap gap-3">
        <Button look="danger" busy={busy} onClick={() => run(action)} autoFocus>
          {confirmLabel}
        </Button>
        <Button look="quiet" onClick={close}>
          Keep it
        </Button>
      </div>
    </div>
  );
}

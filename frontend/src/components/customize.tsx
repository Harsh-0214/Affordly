"use client";

import { useState } from "react";
import { api } from "@/lib/api";
import { useAction } from "@/lib/hooks";
import { movePart, type Part, PART_NAMES, USUAL_LAYOUT } from "@/lib/layout";
import { Button } from "./ui/button";
import { Dialog } from "./ui/dialog";
import { ErrorNote } from "./ui/feedback";
import { Icon } from "./ui/icon";

const MOVE =
  "flex size-11 items-center justify-center rounded-sm hover:bg-canvas disabled:cursor-not-allowed disabled:opacity-30";

/** Pick what the overview shows, and in which order. It is kept with the account. */
export function Customize({ layout, close }: { layout: Part[]; close: () => void }) {
  const { run, busy, error } = useAction();
  const [shown, setShown] = useState(layout);
  const hidden = USUAL_LAYOUT.filter((part) => !shown.includes(part));

  async function save() {
    if (await run(() => api("/me", "PATCH", { overview_layout: shown }))) close();
  }

  return (
    <Dialog
      title="Customize the overview"
      about="Tick what you want to see. The arrows change the order."
      close={close}
    >
      <ul className="divide-y divide-line">
        {[...shown, ...hidden].map((part) => {
          const place = shown.indexOf(part);
          const name = PART_NAMES[part];
          return (
            <li key={part} className="flex min-h-12 items-center">
              <label className="flex min-h-11 grow items-center gap-3">
                <input
                  type="checkbox"
                  checked={place >= 0}
                  onChange={() =>
                    setShown(
                      place >= 0 ? shown.filter((other) => other !== part) : [...shown, part],
                    )
                  }
                  className="size-5 accent-accent"
                />
                {name}
              </label>
              {place >= 0 && (
                <>
                  <button
                    type="button"
                    aria-label={`Move ${name} up`}
                    disabled={place === 0}
                    onClick={() => setShown(movePart(shown, part, -1))}
                    className={MOVE}
                  >
                    <Icon name="up" />
                  </button>
                  <button
                    type="button"
                    aria-label={`Move ${name} down`}
                    disabled={place === shown.length - 1}
                    onClick={() => setShown(movePart(shown, part, 1))}
                    className={MOVE}
                  >
                    <Icon name="down" />
                  </button>
                </>
              )}
            </li>
          );
        })}
      </ul>
      {error && <ErrorNote>{error}</ErrorNote>}
      <div className="mt-6 flex flex-wrap gap-3">
        <Button busy={busy} onClick={save}>
          Save
        </Button>
        <Button look="quiet" onClick={() => setShown(USUAL_LAYOUT)}>
          Back to the usual
        </Button>
      </div>
    </Dialog>
  );
}

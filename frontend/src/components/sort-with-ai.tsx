"use client";

import { api, type Schemas } from "@/lib/api";
import { plural } from "@/lib/format";
import { useAction, useApi } from "@/lib/hooks";
import { Button } from "./ui/button";
import { ErrorNote } from "./ui/feedback";

export function SortWithAi({ onDone }: { onDone: (notice: string) => void }) {
  const { data: me } = useApi<Schemas["Me"]>("/me");
  const { run, busy, error } = useAction();
  if (!me?.ai_available || !me.ai_enabled) return null;

  const sort = () =>
    run(async () => {
      const { updated } = await api<Schemas["CategoryUpdated"]>(
        "/transactions/sort-with-ai",
        "POST",
      );
      onDone(
        updated > 0
          ? `The AI helper sorted ${plural(updated, "purchase")}. Change any that look wrong.`
          : "The AI helper was not sure about any of these, so nothing changed.",
      );
    });

  return (
    <div className="mb-4 rounded-md border border-line bg-surface p-5">
      <p className="mb-3 max-w-prose">
        The AI helper can suggest categories. It sees only the shop names. E-transfers are left out.
      </p>
      <Button look="secondary" busy={busy} onClick={sort}>
        {busy ? "Sorting" : "Sort these with AI"}
      </Button>
      {error && (
        <div className="mt-3">
          <ErrorNote>{error}</ErrorNote>
        </div>
      )}
    </div>
  );
}

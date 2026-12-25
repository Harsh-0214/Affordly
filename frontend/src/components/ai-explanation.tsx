"use client";

import { useState } from "react";
import { api, messageFrom, type Schemas } from "@/lib/api";
import { useApi } from "@/lib/hooks";
import { Explanation } from "./explanation";
import { Button } from "./ui/button";
import { ErrorNote } from "./ui/feedback";

/** Shown only when the server has an AI set up and the person has turned it on. */
export function AiExplanation({
  path,
  body,
  round,
}: {
  path: string;
  body?: unknown;
  round?: boolean;
}) {
  const { data: me } = useApi<Schemas["Me"]>("/me");
  const [reply, setReply] = useState<Schemas["AiExplanationRead"]>();
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string>();
  if (!me?.ai_available || !me.ai_enabled) return null;

  async function ask() {
    setBusy(true);
    setError(undefined);
    try {
      setReply(await api<Schemas["AiExplanationRead"]>(path, "POST", body));
    } catch (caught) {
      setError(messageFrom(caught));
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="mt-4" aria-live="polite">
      {reply?.by_ai && (
        <div className="mb-3 border-t border-line pt-4">
          <Explanation explanation={reply.explanation} round={round} />
          <p className="mt-2 text-sm text-ink-soft">
            Worded by AI. Every figure comes from our own calculations.
          </p>
        </div>
      )}
      {reply && !reply.by_ai && (
        <p className="mb-3">
          The AI did not give a clear answer this time. The explanation above still holds.
        </p>
      )}
      {error && <ErrorNote>{error}</ErrorNote>}
      {!reply?.by_ai && (
        <Button look="secondary" busy={busy} onClick={ask}>
          {busy ? "Finding other words" : "Explain it another way"}
        </Button>
      )}
    </div>
  );
}

"use client";

import { useRouter } from "next/navigation";
import { useState } from "react";
import { api, messageFrom } from "@/lib/api";
import { useForget } from "@/lib/hooks";
import { Button, type ButtonLook } from "./ui/button";
import { ErrorNote } from "./ui/feedback";

export function DemoButton({ look = "primary" }: { look?: ButtonLook }) {
  const router = useRouter();
  const forget = useForget();
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string>();

  async function start() {
    setBusy(true);
    setError(undefined);
    try {
      const time_zone = Intl.DateTimeFormat().resolvedOptions().timeZone;
      await api("/demo", "POST", { time_zone });
      await forget();
      router.push("/overview");
    } catch (caught) {
      setError(messageFrom(caught));
      setBusy(false);
    }
  }

  return (
    <div className="space-y-3">
      <Button look={look} busy={busy} onClick={start}>
        {busy ? "Setting up the demo" : "Try the demo"}
      </Button>
      {error && <ErrorNote>{error}</ErrorNote>}
    </div>
  );
}

"use client";

import { type DragEvent, useId, useState } from "react";
import { api, messageFrom, type Schemas } from "@/lib/api";
import { decodeStatement, fileProblem } from "@/lib/statement-file";
import { ErrorNote } from "../ui/feedback";

export function ChooseFile({
  onReady,
}: {
  onReady: (content: string, preview: Schemas["Preview"]) => void;
}) {
  const inputId = useId();
  const [busy, setBusy] = useState(false);
  const [over, setOver] = useState(false);
  const [error, setError] = useState<string>();

  async function read(file: File | undefined) {
    if (!file) return;
    const problem = fileProblem(file);
    if (problem) {
      setError(problem);
      return;
    }
    setBusy(true);
    setError(undefined);
    try {
      const content = decodeStatement(await file.arrayBuffer());
      onReady(content, await api<Schemas["Preview"]>("/imports/preview", "POST", { content }));
    } catch (caught) {
      setError(messageFrom(caught));
      setBusy(false);
    }
  }

  function drop(event: DragEvent) {
    event.preventDefault();
    setOver(false);
    void read(event.dataTransfer.files[0]);
  }

  return (
    <div className="max-w-2xl space-y-5">
      {error && <ErrorNote>{error}</ErrorNote>}
      <div
        onDragOver={(event) => {
          event.preventDefault();
          setOver(true);
        }}
        onDragLeave={() => setOver(false)}
        onDrop={drop}
        className={`rounded-md border-2 border-dashed p-10 text-center transition duration-300 ease-glide sm:p-16 ${
          over ? "scale-[1.02] border-accent bg-mint" : "border-line-strong bg-surface"
        }`}
      >
        <input
          id={inputId}
          type="file"
          accept=".csv,.txt,text/csv"
          disabled={busy}
          onChange={(event) => {
            void read(event.target.files?.[0]);
            event.target.value = "";
          }}
          className="peer sr-only"
        />
        <label
          htmlFor={inputId}
          className="inline-flex min-h-12 cursor-pointer items-center rounded-full bg-action px-6 font-semibold text-on-action transition duration-200 ease-glide hover:bg-action-deep active:scale-[0.97] peer-focus-visible:outline-3 peer-focus-visible:outline-offset-2 peer-focus-visible:outline-fresh hover:bg-mint-deep"
        >
          {busy ? "Reading your file" : "Choose a CSV file"}
        </label>
        <p className="mt-3 text-ink-soft">or drop it here. Up to 2 MB.</p>
      </div>
      <details className="rounded-md bg-surface p-5 sm:px-7">
        <summary className="font-bold">Where do I get this file?</summary>
        <ol className="mt-3 list-decimal space-y-1 pl-5">
          <li>Log in to your bank or card website on a computer or phone browser.</li>
          <li>Open the account and look for “Download” or “Export” near the transactions.</li>
          <li>Pick the longest date range you can, and choose CSV or spreadsheet.</li>
        </ol>
      </details>
    </div>
  );
}

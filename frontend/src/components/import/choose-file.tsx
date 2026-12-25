"use client";

import { type DragEvent, useId, useState } from "react";
import { api, messageFrom, type Schemas } from "@/lib/api";
import { today } from "@/lib/format";
import { readPdf } from "@/lib/pdf/read-pdf";
import { PdfProblem, type PdfStatement, toCsv } from "@/lib/pdf/statement";
import { decodeStatement, fileProblem, isPdf } from "@/lib/statement-file";
import { ErrorNote } from "../ui/feedback";

export function ChooseFile({
  onReady,
}: {
  onReady: (ready: { content: string; preview: Schemas["Preview"]; pdf?: PdfStatement }) => void;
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
      const bytes = await file.arrayBuffer();
      const pdf = isPdf(file) ? await readPdf(bytes, today()) : undefined;
      const content = pdf ? toCsv(pdf) : decodeStatement(bytes);
      const preview = await api<Schemas["Preview"]>("/imports/preview", "POST", { content });
      onReady({ content, preview, pdf });
    } catch (caught) {
      setError(caught instanceof PdfProblem ? caught.message : messageFrom(caught));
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
          accept=".csv,.txt,.pdf,text/csv,application/pdf"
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
          {busy ? "Reading your file" : "Choose a file"}
        </label>
        <p className="mt-3 text-ink-soft">or drop it here. CSV or PDF.</p>
      </div>
      <p className="text-sm text-ink-soft">
        CSV is the most reliable, so choose it if your bank offers it. A PDF is read here in your
        browser. Only its transactions are sent to us, never the file, your address or your account
        number.
      </p>
      <details className="rounded-md bg-surface p-5 sm:px-7">
        <summary className="font-bold">Where do I get this file?</summary>
        <ol className="mt-3 list-decimal space-y-1 pl-5">
          <li>Log in to your bank or card website on a computer or phone browser.</li>
          <li>Open the account and look for “Download” or “Export” near the transactions.</li>
          <li>Pick the longest date range you can, and choose CSV or spreadsheet.</li>
          <li>
            If there is no CSV, download the PDF from “Statements” or “Documents”. Photos and scans
            will not work.
          </li>
        </ol>
      </details>
    </div>
  );
}

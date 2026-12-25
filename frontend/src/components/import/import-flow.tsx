"use client";

import { useState } from "react";
import type { Schemas } from "@/lib/api";
import type { PdfStatement } from "@/lib/pdf/statement";
import { PageHeader } from "../ui/page";
import { CheckColumns } from "./check-columns";
import { ChooseFile } from "./choose-file";
import { ImportDone } from "./import-done";

type Step =
  | { name: "choose" }
  | { name: "check"; content: string; preview: Schemas["Preview"]; pdf?: PdfStatement }
  | { name: "done"; summary: Schemas["ImportSummary"] };

export function ImportFlow() {
  const [step, setStep] = useState<Step>({ name: "choose" });
  const restart = () => setStep({ name: "choose" });

  return (
    <>
      <PageHeader title="Import a statement">
        {step.name === "choose" &&
          "Bring in a CSV or PDF statement from your bank or credit card. We keep the transactions and discard the file."}
        {step.name === "check" &&
          (step.pdf
            ? "Check these rows against your statement, then import."
            : "We guessed what each column means. Check it against your file, then import.")}
      </PageHeader>
      {step.name === "choose" && (
        <ChooseFile onReady={(ready) => setStep({ name: "check", ...ready })} />
      )}
      {step.name === "check" && (
        <CheckColumns
          content={step.content}
          pdf={step.pdf}
          preview={step.preview}
          onBack={restart}
          onImported={(summary) => setStep({ name: "done", summary })}
        />
      )}
      {step.name === "done" && <ImportDone summary={step.summary} onAnother={restart} />}
    </>
  );
}

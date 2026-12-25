"use client";

import { useState } from "react";
import type { Schemas } from "@/lib/api";
import { PageHeader } from "../ui/page";
import { CheckColumns } from "./check-columns";
import { ChooseFile } from "./choose-file";
import { ImportDone } from "./import-done";

type Step =
  | { name: "choose" }
  | { name: "check"; content: string; preview: Schemas["Preview"] }
  | { name: "done"; summary: Schemas["ImportSummary"] };

export function ImportFlow() {
  const [step, setStep] = useState<Step>({ name: "choose" });
  const restart = () => setStep({ name: "choose" });

  return (
    <>
      <PageHeader title="Import a statement">
        {step.name === "choose" &&
          "Bring in a CSV file from your bank or credit card. We read it once, keep the transactions and discard the file."}
        {step.name === "check" &&
          "We guessed what each column means. Check it against your file, then import."}
      </PageHeader>
      {step.name === "choose" && (
        <ChooseFile onReady={(content, preview) => setStep({ name: "check", content, preview })} />
      )}
      {step.name === "check" && (
        <CheckColumns
          content={step.content}
          preview={step.preview}
          onBack={restart}
          onImported={(summary) => setStep({ name: "done", summary })}
        />
      )}
      {step.name === "done" && <ImportDone summary={step.summary} onAnother={restart} />}
    </>
  );
}

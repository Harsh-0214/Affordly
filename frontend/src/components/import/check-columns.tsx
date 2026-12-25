"use client";

import { type FormEvent, useState } from "react";
import { KIND_LABELS } from "@/lib/accounts";
import { api, messageFrom, type Schemas } from "@/lib/api";
import { useApi, useRefresh } from "@/lib/hooks";
import type { PdfStatement } from "@/lib/pdf/statement";
import { Button } from "../ui/button";
import { ErrorNote } from "../ui/feedback";
import { SelectField, TextField } from "../ui/field";
import { PdfRows } from "./pdf-rows";

type Props = {
  content: string;
  /** Set when the content came from a PDF, whose columns we named ourselves. */
  pdf?: PdfStatement;
  preview: Schemas["Preview"];
  onBack: () => void;
  onImported: (summary: Schemas["ImportSummary"]) => void;
};

type AmountStyle = "negative" | "positive" | "split";

export function CheckColumns({ content, pdf, preview, onBack, onImported }: Props) {
  const refresh = useRefresh();
  const accounts = useApi<Schemas["AccountList"]>("/accounts").data?.accounts;
  const [date, setDate] = useState(preview.date_column ?? 0);
  const [description, setDescription] = useState(preview.description_column ?? 1);
  const [amount, setAmount] = useState(preview.amount_column ?? 2);
  const [out, setOut] = useState(preview.out_column ?? 2);
  const [into, setInto] = useState(preview.in_column ?? 3);
  const [style, setStyle] = useState<AmountStyle>(
    preview.out_column != null ? "split" : preview.positive_is_spending ? "positive" : "negative",
  );
  const datesAreClear = preview.date_formats.length === 1;
  const [dateFormat, setDateFormat] = useState(
    datesAreClear ? (preview.date_formats[0]?.value ?? "") : "",
  );
  const [name, setName] = useState("");
  const [kind, setKind] = useState<Schemas["ImportRequest"]["account_kind"]>(
    preview.positive_is_spending ? "credit_card" : "chequing",
  );
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string>();

  async function submit(event: FormEvent) {
    event.preventDefault();
    setBusy(true);
    setError(undefined);
    const isSplit = style === "split";
    const body: Schemas["ImportRequest"] = {
      content,
      account_name: name,
      account_kind: kind,
      mapping: {
        has_header: preview.has_header,
        date_column: date,
        description_column: description,
        date_format: dateFormat,
        amount_column: isSplit ? null : amount,
        out_column: isSplit ? out : null,
        in_column: isSplit ? into : null,
        positive_is_spending: style === "positive",
      },
    };
    try {
      const summary = await api<Schemas["ImportSummary"]>("/imports", "POST", body);
      await refresh();
      onImported(summary);
    } catch (caught) {
      setError(messageFrom(caught));
      setBusy(false);
    }
  }

  const columnSelect = (label: string, value: number, set: (value: number) => void) => (
    <SelectField label={label} value={value} onChange={(event) => set(Number(event.target.value))}>
      {preview.columns.map((column, index) => (
        <option key={index} value={index}>
          {column}
        </option>
      ))}
    </SelectField>
  );
  const roles = new Map<number, string>([
    [date, "Date"],
    [description, "Description"],
    ...(style === "split"
      ? ([
          [out, "Money out"],
          [into, "Money in"],
        ] as const)
      : ([[amount, "Amount"]] as const)),
  ]);

  return (
    <form onSubmit={submit} className="space-y-8">
      {pdf ? (
        <PdfRows statement={pdf} positiveIsSpending={style === "positive"} />
      ) : (
        <section aria-labelledby="sample-title">
          <h2 id="sample-title" className="mb-3 text-lg">
            The first rows of your file
          </h2>
          <div
            role="region"
            aria-labelledby="sample-title"
            tabIndex={0}
            className="overflow-x-auto rounded-md bg-surface"
          >
            <table className="w-full min-w-max text-left text-sm">
              <thead>
                <tr>
                  {preview.columns.map((column, index) => (
                    <th
                      key={index}
                      scope="col"
                      className={`px-4 py-3 align-bottom ${roles.has(index) ? "bg-mint" : "font-normal text-ink-soft"}`}
                    >
                      {roles.has(index) && <span className="block">{roles.get(index)}</span>}
                      <span className="block font-normal">{column}</span>
                    </th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {preview.sample.map((row, index) => (
                  <tr key={index} className="border-t border-line">
                    {row.map((cell, column) => (
                      <td key={column} className="px-4 py-2 whitespace-nowrap">
                        {cell}
                      </td>
                    ))}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </section>
      )}

      <div className="grid gap-5 sm:grid-cols-2 lg:grid-cols-3">
        {!pdf && columnSelect("Date column", date, setDate)}
        {!pdf && columnSelect("Description column", description, setDescription)}
        {!pdf?.isSplit && (
          <SelectField
            label="How are amounts shown?"
            value={style}
            onChange={(event) => setStyle(event.target.value as AmountStyle)}
          >
            <option value="negative">Spending is negative (-12.00)</option>
            <option value="positive">Spending is positive (12.00)</option>
            {!pdf && <option value="split">Money out and money in are separate</option>}
          </SelectField>
        )}
        {pdf ? null : style === "split" ? (
          <>
            {columnSelect("Money out column", out, setOut)}
            {columnSelect("Money in column", into, setInto)}
          </>
        ) : (
          columnSelect("Amount column", amount, setAmount)
        )}
        {(!pdf || !datesAreClear) && (
          <SelectField
            label="Date style"
            required
            value={dateFormat}
            onChange={(event) => setDateFormat(event.target.value)}
            hint={
              datesAreClear
                ? undefined
                : "These dates can be read more than one way. Which one matches your bank?"
            }
          >
            {!datesAreClear && <option value="">Choose one</option>}
            {preview.date_formats.map((format) => (
              <option key={format.value} value={format.value}>
                {format.label}
              </option>
            ))}
          </SelectField>
        )}
      </div>

      <fieldset className="grid gap-5 sm:grid-cols-2 lg:grid-cols-3">
        <legend className="mb-3 text-lg font-semibold">Which account is this?</legend>
        <TextField
          label="Account name"
          value={name}
          onChange={(event) => {
            const existing = accounts?.find((account) => account.name === event.target.value);
            setName(event.target.value);
            if (existing) setKind(existing.kind);
          }}
          required
          maxLength={60}
          list="known-accounts"
          placeholder="Everyday chequing"
          hint={
            pdf
              ? "Use the same name each time. If you already imported these dates as CSV, skip this file, or they will count twice."
              : "Use the same name each time so we can skip duplicates."
          }
        />
        <datalist id="known-accounts">
          {accounts?.map((account) => (
            <option key={account.id} value={account.name} />
          ))}
        </datalist>
        <SelectField
          label="Type"
          value={kind}
          onChange={(event) => setKind(event.target.value as typeof kind)}
          hint="You can add its balance later, under Accounts."
        >
          {Object.entries(KIND_LABELS).map(([value, label]) => (
            <option key={value} value={value}>
              {label}
            </option>
          ))}
        </SelectField>
      </fieldset>

      {error && <ErrorNote>{error}</ErrorNote>}
      <div className="flex flex-wrap gap-4">
        <Button type="submit" busy={busy}>
          {busy ? "Importing" : `Import ${preview.row_count.toLocaleString("en-CA")} rows`}
        </Button>
        <Button look="quiet" onClick={onBack}>
          Choose another file
        </Button>
      </div>
    </form>
  );
}

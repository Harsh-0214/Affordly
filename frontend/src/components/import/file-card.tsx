import type { ReactNode } from "react";
import type { MoneyGroup } from "@/lib/accounts";
import type { Schemas } from "@/lib/api";
import { longDate, money, plural } from "@/lib/format";
import { type Mapping, type StatementFile, swapDirection } from "@/lib/import";
import { Button } from "../ui/button";
import { ErrorNote } from "../ui/feedback";
import { SelectField } from "../ui/field";
import { Icon } from "../ui/icon";
import { ColumnPicker } from "./column-picker";

const BALANCE_NOTES = {
  matches: "Every row adds up with the balances printed on your statement.",
  differs:
    "These rows do not add up with the balances on your statement, so we may have misread or missed one. Compare them before you import.",
  none: "Your statement prints no running balance, so we could not check this ourselves. Compare the totals with your statement.",
};

function Rows({ check, group }: { check: Schemas["ImportCheck"]; group: MoneyGroup }) {
  const heading = "px-4 py-3";
  return (
    <details>
      <summary className="cursor-pointer font-semibold">See the rows</summary>
      <div
        role="region"
        aria-label="Rows in this file"
        tabIndex={0}
        className="mt-3 max-h-96 overflow-auto rounded-sm bg-surface"
      >
        <table className="w-full text-left text-sm">
          <thead className="sticky top-0 bg-tint">
            <tr>
              <th scope="col" className={heading}>
                Date
              </th>
              <th scope="col" className={heading}>
                Description
              </th>
              <th scope="col" className={`${heading} text-right`}>
                {group.outLabel}
              </th>
              <th scope="col" className={`${heading} text-right`}>
                {group.inLabel}
              </th>
            </tr>
          </thead>
          <tbody>
            {check.rows.map(({ posted_on, description, amount_cents: cents }, index) => (
              <tr key={index} className="border-t border-line">
                <td className="px-4 py-2 whitespace-nowrap">{posted_on}</td>
                <td className="px-4 py-2 break-words">{description}</td>
                <td className="figure px-4 py-2 text-right">{cents < 0 && money(-cents)}</td>
                <td className="figure px-4 py-2 text-right text-go">{cents > 0 && money(cents)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      {check.row_count > check.rows.length && (
        <p className="mt-2 text-sm text-ink-soft">
          Showing the first {check.rows.length} of {plural(check.row_count, "row")}.
        </p>
      )}
    </details>
  );
}

function Totals({
  check,
  group,
  swap,
}: {
  check: Schemas["ImportCheck"];
  group: MoneyGroup;
  swap?: () => void;
}) {
  return (
    <>
      <p className="text-sm text-ink-soft">
        {plural(check.row_count, "transaction")}, {longDate(check.first_date)} to{" "}
        {longDate(check.last_date)}
      </p>
      <dl className="flex flex-wrap gap-x-10 gap-y-2">
        <div>
          <dt className="text-sm text-ink-soft">{group.outLabel}</dt>
          <dd className="figure text-xl font-bold">{money(check.out_cents)}</dd>
        </div>
        <div>
          <dt className="text-sm text-ink-soft">{group.inLabel}</dt>
          <dd className="figure text-xl font-bold text-go">{money(check.in_cents)}</dd>
        </div>
      </dl>
      {swap && (
        <p className="text-sm">
          {group.id !== "savings" && check.out_cents === 0 && (
            <strong>There is no spending in this file, which is unusual. </strong>
          )}
          Are these two the wrong way round?{" "}
          <button type="button" onClick={swap} className="min-h-6 underline underline-offset-4">
            Swap them
          </button>
        </p>
      )}
    </>
  );
}

/** One file: what we read from it in plain words, and a way to fix it if that is wrong. */
export function FileCard({
  file,
  group,
  onMapping,
  onRemove,
  children,
}: {
  file: StatementFile;
  /** Settles what plus and minus mean. Missing until we know which account the file is for. */
  group?: MoneyGroup;
  onMapping?: (mapping: Mapping) => void;
  onRemove: () => void;
  children?: ReactNode;
}) {
  const { mapping, preview, check, error, balanceCheck, missed = [] } = file;
  const datesUnclear = preview && preview.date_formats.length > 1;
  const isReading = !check && !error && !(mapping && !mapping.date_format);
  return (
    <li className="animate-rise space-y-3 rounded-sm bg-canvas p-4 sm:p-5">
      <div className="flex items-start justify-between gap-4">
        <h4 className="min-w-0 font-semibold break-all">{file.fileName}</h4>
        <Button
          look="quiet"
          className="-my-2.5 -mr-3 px-3! font-normal!"
          aria-label={`Remove ${file.fileName}`}
          onClick={onRemove}
        >
          Remove
        </Button>
      </div>
      {children}
      {isReading && (
        <p role="status" className="text-ink-soft">
          Reading this file
        </p>
      )}
      {error && <ErrorNote>{error}</ErrorNote>}
      {mapping && onMapping && datesUnclear && (
        <div className="max-w-md">
          <SelectField
            label="Date style"
            required
            value={mapping.date_format}
            onChange={(event) => onMapping({ ...mapping, date_format: event.target.value })}
            hint="These dates can be read more than one way. Which one matches your bank?"
          >
            <option value="">Choose one</option>
            {preview.date_formats.map((format) => (
              <option key={format.value} value={format.value}>
                {format.label}
              </option>
            ))}
          </SelectField>
        </div>
      )}
      {check && mapping && group && onMapping && (
        <>
          <Totals
            check={check}
            group={group}
            swap={
              file.isPdf && mapping.amount_column == null
                ? undefined
                : () => onMapping(swapDirection(mapping))
            }
          />
          {balanceCheck && (
            <p
              className={`flex items-start gap-2 text-sm ${balanceCheck === "matches" ? "text-go" : "text-wait"}`}
            >
              <Icon
                name={balanceCheck === "matches" ? "check" : "clock"}
                className="mt-0.5 size-4"
              />
              {BALANCE_NOTES[balanceCheck]}
            </p>
          )}
          {missed.length > 0 && (
            <p className="flex items-start gap-2 text-sm text-wait">
              <Icon name="clock" className="mt-0.5 size-4" />
              <span>
                We could not read {plural(missed.length, "row")}, so{" "}
                {missed.length === 1 ? "it" : "they"} will not be imported: {missed.join(", ")}.
              </span>
            </p>
          )}
          <Rows check={check} group={group} />
        </>
      )}
      {mapping && onMapping && preview && !file.isPdf && (
        <ColumnPicker
          preview={preview}
          mapping={mapping}
          onChange={onMapping}
          startOpen={Boolean(error)}
        />
      )}
    </li>
  );
}

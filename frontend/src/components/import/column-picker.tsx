import { useState } from "react";
import type { Schemas } from "@/lib/api";
import type { Mapping } from "@/lib/import";
import { SelectField } from "../ui/field";

type ColumnKey =
  "date_column" | "description_column" | "amount_column" | "out_column" | "in_column";

/** For the rare file whose columns we guessed wrong. Closed unless something failed. */
export function ColumnPicker({
  preview,
  mapping,
  onChange,
  startOpen,
}: {
  preview: Schemas["Preview"];
  mapping: Mapping;
  onChange: (mapping: Mapping) => void;
  startOpen: boolean;
}) {
  const [open, setOpen] = useState(startOpen);
  if (startOpen && !open) setOpen(true);
  const isSplit = mapping.amount_column == null;
  const pick = (label: string, key: ColumnKey) => (
    <SelectField
      label={label}
      value={mapping[key] ?? 0}
      onChange={(event) => onChange({ ...mapping, [key]: Number(event.target.value) })}
    >
      {preview.columns.map((column, index) => (
        <option key={index} value={index}>
          {column}
        </option>
      ))}
    </SelectField>
  );

  function setSplit(split: boolean) {
    onChange({
      ...mapping,
      amount_column: split ? null : (preview.amount_column ?? 2),
      out_column: split ? (preview.out_column ?? 2) : null,
      in_column: split ? (preview.in_column ?? 3) : null,
      positive_is_spending: false,
    });
  }

  return (
    <details open={open} onToggle={(event) => setOpen(event.currentTarget.open)}>
      <summary className="cursor-pointer text-sm">Something looks wrong? Fix the columns</summary>
      <div
        role="region"
        aria-label="First rows of the file"
        tabIndex={0}
        className="mt-3 overflow-x-auto rounded-sm bg-surface"
      >
        <table className="w-full min-w-max text-left text-sm">
          <thead>
            <tr>
              {preview.columns.map((column, index) => (
                <th key={index} scope="col" className="px-4 py-3">
                  {column}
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
      <div className="mt-4 grid items-end gap-5 sm:grid-cols-2 lg:grid-cols-3">
        {pick("Date column", "date_column")}
        {pick("Description column", "description_column")}
        <SelectField
          label="Amounts are in"
          value={isSplit ? "split" : "single"}
          onChange={(event) => setSplit(event.target.value === "split")}
        >
          <option value="single">One column</option>
          <option value="split">Two columns, out and in</option>
        </SelectField>
        {isSplit ? (
          <>
            {pick("Money out column", "out_column")}
            {pick("Money in column", "in_column")}
          </>
        ) : (
          pick("Amount column", "amount_column")
        )}
      </div>
    </details>
  );
}

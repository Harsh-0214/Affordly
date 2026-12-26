"use client";

import { type DragEvent, useId, useState } from "react";
import { type AccountKind, KIND_LABELS, type MoneyGroup } from "@/lib/accounts";
import type { Schemas } from "@/lib/api";
import { longDate } from "@/lib/format";
import type { Mapping, Slot, StatementFile } from "@/lib/import";
import { buttonClass } from "../ui/button";
import { SelectField, TextField } from "../ui/field";
import { Icon } from "../ui/icon";
import { FileCard } from "./file-card";

/** One account, and the statements waiting to go into it. */
export function AccountSlot({
  slot,
  group,
  files,
  gaps,
  onFiles,
  onChange,
  onMapping,
  onRemoveFile,
}: {
  slot: Slot;
  group: MoneyGroup;
  files: StatementFile[];
  gaps: Schemas["GapRead"][];
  onFiles: (files: File[]) => void;
  onChange: (slot: Slot) => void;
  onMapping: (file: StatementFile, mapping: Mapping) => void;
  onRemoveFile: (id: string) => void;
}) {
  const inputId = useId();
  const [over, setOver] = useState(false);
  // A ready-made first account stays one simple line until it has a file.
  const showFields = slot.isNew && (files.length > 0 || !slot.key.startsWith("first-"));
  const name = slot.name.trim() || "the new account";

  function drop(event: DragEvent) {
    event.preventDefault();
    setOver(false);
    if (event.dataTransfer.files.length > 0) onFiles([...event.dataTransfer.files]);
  }

  function changeKind(kind: AccountKind) {
    const untouched = !slot.name || Object.values(KIND_LABELS).includes(slot.name);
    onChange({ ...slot, kind, name: untouched ? KIND_LABELS[kind] : slot.name });
  }

  return (
    <li
      onDragOver={(event) => {
        event.preventDefault();
        setOver(true);
      }}
      onDragLeave={() => setOver(false)}
      onDrop={drop}
      className={`py-4 transition-colors ${over ? "rounded-sm bg-mint" : ""}`}
    >
      <div className="flex flex-wrap items-center justify-between gap-x-4 gap-y-3">
        <div className="min-w-0">
          <h3 className="text-base break-words">{slot.name.trim() || "New account"}</h3>
          {!slot.isNew && KIND_LABELS[slot.kind].toLowerCase() !== slot.name.toLowerCase() && (
            <p className="text-sm text-ink-soft">{KIND_LABELS[slot.kind]}</p>
          )}
        </div>
        <div>
          <input
            id={inputId}
            type="file"
            multiple
            accept=".csv,.txt,.pdf,text/csv,application/pdf"
            onChange={(event) => {
              const chosen = [...(event.target.files ?? [])];
              event.target.value = "";
              if (chosen.length > 0) onFiles(chosen);
            }}
            className="peer sr-only"
          />
          <label
            htmlFor={inputId}
            className={buttonClass(
              "secondary",
              "cursor-pointer peer-focus-visible:outline-3 peer-focus-visible:outline-offset-2 peer-focus-visible:outline-accent",
            )}
          >
            {files.length > 0 ? "Add more files" : "Choose files"}
            <span className="sr-only"> for {name}</span>
          </label>
        </div>
      </div>
      {gaps.length > 0 && (
        <p className="mt-3 flex items-start gap-2 text-sm text-wait">
          <Icon name="clock" className="mt-0.5 size-4" />
          <span>
            Nothing here from{" "}
            {gaps
              .map(({ first_day, last_day }) => `${longDate(first_day)} to ${longDate(last_day)}`)
              .join(", or from ")}
            . You may have missed a statement.
          </span>
        </p>
      )}
      {showFields && (
        <div className="mt-4 grid max-w-2xl items-end gap-5 sm:grid-cols-2">
          {group.kinds.length > 1 && (
            <SelectField
              label="Type"
              value={slot.kind}
              onChange={(event) => changeKind(event.target.value as AccountKind)}
            >
              {group.kinds.map((kind) => (
                <option key={kind} value={kind}>
                  {KIND_LABELS[kind]}
                </option>
              ))}
            </SelectField>
          )}
          <TextField
            label="Account name"
            value={slot.name}
            onChange={(event) => onChange({ ...slot, name: event.target.value })}
            required={files.length > 0}
            maxLength={60}
            autoComplete="off"
          />
        </div>
      )}
      {files.length > 0 && (
        <ul className="mt-4 space-y-4">
          {files.map((file) => (
            <FileCard
              key={file.id}
              file={file}
              group={group}
              onMapping={(mapping) => onMapping(file, mapping)}
              onRemove={() => onRemoveFile(file.id)}
            />
          ))}
        </ul>
      )}
    </li>
  );
}

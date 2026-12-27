"use client";

import { type AccountKind, KIND_LABELS } from "@/lib/accounts";
import { groupOf, type Mapping, NEW_ACCOUNT, type Slot, type StatementFile } from "@/lib/import";
import { SelectField, TextField } from "../ui/field";
import { Icon } from "../ui/icon";
import { Panel } from "../ui/page";
import { FileCard } from "./file-card";

const KINDS = Object.entries(KIND_LABELS) as [AccountKind, string][];

/** Where one file goes. Right most of the time, so it is a small line and not a question. */
function GoesInto({
  file,
  slot,
  slots,
  onMove,
}: {
  file: StatementFile;
  slot: Slot;
  slots: Slot[];
  onMove: (target: string) => void;
}) {
  return (
    <div className="space-y-2">
      <label className="flex flex-wrap items-center gap-x-3 gap-y-1">
        <span className="text-sm text-ink-soft">
          Goes into<span className="sr-only"> for {file.fileName}</span>
        </span>
        <select
          value={slot.key}
          onChange={(event) => onMove(event.target.value)}
          className="chevron min-h-11 max-w-full rounded-sm border border-line-strong bg-surface px-3.5 font-semibold"
        >
          {slots.map(({ key, name }) => (
            <option key={key} value={key}>
              {name || "New account"}
            </option>
          ))}
          <optgroup label="A new account">
            {KINDS.map(([kind, label]) => (
              <option key={kind} value={`${NEW_ACCOUNT}${kind}`}>
                New: {label}
              </option>
            ))}
          </optgroup>
        </select>
      </label>
      {file.sure === false && (
        <p className="flex items-start gap-2 text-sm text-wait">
          <Icon name="alert" className="mt-0.5 size-4" />
          This is our best guess. Check that it is the right account.
        </p>
      )}
    </div>
  );
}

/** One account, and the statements about to go into it. */
export function AccountSlot({
  slot,
  slots,
  files,
  onChange,
  onMove,
  onMapping,
  onRemoveFile,
}: {
  slot: Slot;
  slots: Slot[];
  files: StatementFile[];
  onChange: (slot: Slot) => void;
  onMove: (file: StatementFile, target: string) => void;
  onMapping: (file: StatementFile, mapping: Mapping) => void;
  onRemoveFile: (id: string) => void;
}) {
  function changeKind(kind: AccountKind) {
    const untouched = !slot.name || Object.values(KIND_LABELS).includes(slot.name);
    onChange({
      ...slot,
      kind,
      group: groupOf(kind).id,
      name: untouched ? KIND_LABELS[kind] : slot.name,
    });
  }

  return (
    <Panel
      title={slot.name.trim() || "New account"}
      aside={
        <p className="text-sm text-ink-soft">
          {slot.isNew ? "New account" : KIND_LABELS[slot.kind]}
        </p>
      }
    >
      {slot.isNew && (
        <div className="mb-5 grid max-w-2xl items-end gap-4 sm:grid-cols-2">
          <TextField
            label="Account name"
            value={slot.name}
            onChange={(event) => onChange({ ...slot, name: event.target.value })}
            required
            maxLength={60}
            autoComplete="off"
          />
          <SelectField
            label="Type"
            value={slot.kind}
            onChange={(event) => changeKind(event.target.value as AccountKind)}
          >
            {KINDS.map(([kind, label]) => (
              <option key={kind} value={kind}>
                {label}
              </option>
            ))}
          </SelectField>
        </div>
      )}
      <ul className="space-y-3">
        {files.map((file) => (
          <FileCard
            key={file.id}
            file={file}
            group={groupOf(slot.kind)}
            onMapping={(mapping) => onMapping(file, mapping)}
            onRemove={() => onRemoveFile(file.id)}
          >
            <GoesInto
              file={file}
              slot={slot}
              slots={slots}
              onMove={(target) => onMove(file, target)}
            />
          </FileCard>
        ))}
      </ul>
    </Panel>
  );
}

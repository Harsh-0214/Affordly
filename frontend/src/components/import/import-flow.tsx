"use client";

import { type FormEvent, useRef, useState } from "react";
import { type AccountKind, KIND_LABELS } from "@/lib/accounts";
import { api, messageFrom, type Schemas } from "@/lib/api";
import { plural, today } from "@/lib/format";
import { guessAccount, rememberFile } from "@/lib/guess-account";
import { useApi, useRefresh } from "@/lib/hooks";
import {
  firstMapping,
  groupOf,
  type Mapping,
  moveMapping,
  NEW_ACCOUNT,
  type Slot,
  type StatementFile,
} from "@/lib/import";
import { readPdf } from "@/lib/pdf/read-pdf";
import { PdfProblem, toCsv } from "@/lib/pdf/statement";
import { decodeStatement, fileProblem, isPdf, isPicture } from "@/lib/statement-file";
import { PictureReview } from "../investments/picture-review";
import { Button } from "../ui/button";
import { DropZone } from "../ui/drop-zone";
import { ErrorNote, LoadFailed, Loading } from "../ui/feedback";
import { PageHeader } from "../ui/page";
import { AccountSlot } from "./account-slot";
import { FileCard } from "./file-card";
import { Gaps } from "./gaps";
import { ImportDone } from "./import-done";
import { WhereToFind } from "./where-to-find";

const MAX_FILES = 40;

const explain = (caught: unknown) =>
  caught instanceof PdfProblem ? caught.message : messageFrom(caught);

/** What happened to the purchases nobody recognised, once all files are in. */
export type Sorted = { left: number };

function known(account: Schemas["AccountRead"]): Slot {
  const { id, name, kind } = account;
  return { key: id, group: groupOf(kind).id, name, kind, isNew: false };
}

function newSlot(kind: AccountKind, name: string, taken: Slot[]): Slot {
  const names = taken.map((slot) => slot.name.trim().toLowerCase());
  let free = name;
  for (let count = 2; names.includes(free.toLowerCase()); count++) free = `${name} ${count}`;
  return { key: crypto.randomUUID(), group: groupOf(kind).id, name: free, kind, isNew: true };
}

export function ImportFlow() {
  const refresh = useRefresh();
  const accountList = useApi<Schemas["AccountList"]>("/accounts");
  const [files, setFiles] = useState<StatementFile[]>([]);
  const [added, setAdded] = useState<Slot[]>([]);
  const [pictures, setPictures] = useState<{ id: string; file: File }[]>([]);
  const [importing, setImporting] = useState<number>();
  const [problem, setProblem] = useState<string>();
  const [finished, setFinished] = useState<Sorted>();
  const me = useApi<Schemas["Me"]>("/me").data;
  // Files are read one after another, so each one has to see the accounts the last one added.
  const newest = useRef<Slot[]>([]);
  // Only the newest answer about a file counts, if its columns change while we wait.
  const latest = useRef(new Map<string, Mapping>());

  if (accountList.error) {
    return <LoadFailed error={accountList.error} retry={() => accountList.mutate()} />;
  }
  if (!accountList.data) return <Loading what="your accounts" />;
  const { accounts } = accountList.data;
  const slots = [...accounts.map(known), ...added];

  const patch = (id: string, change: Partial<StatementFile>) =>
    setFiles((all) => all.map((file) => (file.id === id ? { ...file, ...change } : file)));

  async function check(id: string, content: string, mapping: Mapping) {
    latest.current.set(id, mapping);
    patch(id, { mapping, check: undefined, error: undefined });
    if (!mapping.date_format) return;
    let answer: Partial<StatementFile>;
    try {
      answer = {
        check: await api<Schemas["ImportCheck"]>("/imports/check", "POST", { content, mapping }),
      };
    } catch (caught) {
      answer = { error: messageFrom(caught) };
    }
    if (latest.current.get(id) === mapping) patch(id, answer);
  }

  function setSlots(change: (all: Slot[]) => Slot[]) {
    newest.current = change(newest.current);
    setAdded(newest.current);
  }

  /** The account that was here before, one added a moment ago, or a new one. */
  function place(guess: ReturnType<typeof guessAccount>): Slot {
    const all = [...accounts.map(known), ...newest.current];
    const same = all.find(({ key, guessed }) => key === guess.accountId || guessed === guess.name);
    if (same) return same;
    const slot = { ...newSlot(guess.kind, guess.name, all), guessed: guess.name };
    setSlots((slots) => [...slots, slot]);
    return slot;
  }

  async function read(id: string, file: File) {
    const refused = fileProblem(file);
    if (refused) return patch(id, { error: refused });
    try {
      const bytes = await file.arrayBuffer();
      const pdf = isPdf(file) ? await readPdf(bytes, today()) : undefined;
      const content = pdf ? toCsv(pdf) : decodeStatement(bytes);
      const preview = await api<Schemas["Preview"]>("/imports/preview", "POST", { content });
      const guess = guessAccount({ fileName: file.name, heading: pdf?.heading, preview }, accounts);
      const slot = place(guess);
      patch(id, {
        slot: slot.key,
        sure: guess.sure,
        content,
        preview,
        isPdf: Boolean(pdf),
        balanceCheck: pdf?.balanceCheck,
        missed: pdf?.missed,
        closing: pdf?.closing,
      });
      await check(id, content, firstMapping(preview, slot.group));
    } catch (caught) {
      patch(id, { error: explain(caught) });
    }
  }

  async function addFiles(chosen: File[]) {
    setProblem(undefined);
    const images = chosen.filter(isPicture);
    setPictures((all) => [...all, ...images.map((file) => ({ id: crypto.randomUUID(), file }))]);
    const statements = chosen.filter((file) => !isPicture(file));
    const room = MAX_FILES - files.length;
    if (statements.length > room) {
      setProblem(`You can import ${MAX_FILES} files at a time. Import these, then add the rest.`);
    }
    const waiting = statements.slice(0, room).map((file) => ({ id: crypto.randomUUID(), file }));
    setFiles((all) => [...all, ...waiting.map(({ id, file }) => ({ id, fileName: file.name }))]);
    // One at a time, so a year of PDFs does not freeze a phone.
    for (const { id, file } of waiting) await read(id, file);
  }

  /** Plus and minus can mean something else in another kind of account, so we read it again. */
  function reread(file: StatementFile, slot: Slot) {
    if (!file.content || !file.preview || !file.mapping) return;
    const mapping = moveMapping(file.mapping, file.preview, slot.group);
    if (mapping.positive_is_spending !== file.mapping.positive_is_spending) {
      void check(file.id, file.content, mapping);
    }
  }

  function changeSlot(slot: Slot) {
    setSlots((all) => all.map((other) => (other.key === slot.key ? slot : other)));
    for (const file of files) if (file.slot === slot.key) reread(file, slot);
  }

  function moveFile(file: StatementFile, target: string) {
    let slot = slots.find(({ key }) => key === target);
    if (!slot) {
      const kind = target.replace(NEW_ACCOUNT, "") as AccountKind;
      slot = newSlot(kind, KIND_LABELS[kind], slots);
      const added = slot;
      setSlots((all) => [...all, added]);
    }
    patch(file.id, { slot: slot.key, sure: true });
    reread(file, slot);
  }

  function changeMapping(file: StatementFile, mapping: Mapping) {
    if (!file.content) return;
    void check(file.id, file.content, mapping);
    if (mapping.date_format === file.mapping?.date_format) return;
    // Statements for one account share a date style, so one answer does for all of them.
    for (const other of files) {
      if (other.id === file.id || other.slot !== file.slot || !other.content) continue;
      const fits = other.preview?.date_formats.some(({ value }) => value === mapping.date_format);
      if (other.mapping && !other.mapping.date_format && fits) {
        void check(other.id, other.content, { ...other.mapping, date_format: mapping.date_format });
      }
    }
  }

  const ready = files.filter((file) => file.check && !file.summary);
  const reading = files.some((file) => !file.check && !file.error && !needsDate(file));

  async function submit(event: FormEvent) {
    event.preventDefault();
    const used = slots.filter(({ key }) => ready.some((file) => file.slot === key));
    const clash = used.find(
      (slot) =>
        slot.isNew &&
        slots.some(
          (other) =>
            other.key !== slot.key &&
            (!other.isNew || used.includes(other)) &&
            other.name.trim().toLowerCase() === slot.name.trim().toLowerCase(),
        ),
    );
    if (clash) {
      setProblem(`Two accounts are called “${clash.name.trim()}”. Give one a different name.`);
      return;
    }
    setProblem(undefined);
    let unsorted = 0;
    for (const [index, file] of ready.entries()) {
      setImporting(index + 1);
      const slot = used.find(({ key }) => key === file.slot)!;
      try {
        const summary = await api<Schemas["ImportSummary"]>("/imports", "POST", {
          content: file.content,
          mapping: file.mapping,
          account_name: slot.name,
          account_kind: slot.kind,
          balance: file.closing && { cents: file.closing.cents, as_of: file.closing.date },
        });
        patch(file.id, { summary });
        unsorted += summary.unsorted;
        rememberFile(file.fileName, slot.name);
      } catch (caught) {
        patch(file.id, { check: undefined, error: messageFrom(caught) });
      }
    }
    if (unsorted > 0 && me?.ai_available && me.ai_enabled) {
      // A bonus. If the helper is busy, the shops simply stay on the list to sort.
      const { updated } = await api<Schemas["CategoryUpdated"]>(
        "/transactions/sort-with-ai",
        "POST",
      ).catch(() => ({ updated: 0 }));
      unsorted = Math.max(0, unsorted - updated);
    }
    await refresh();
    setImporting(undefined);
    setFinished({ left: unsorted });
  }

  function restart() {
    setFiles([]);
    setSlots(() => []);
    setFinished(undefined);
  }

  const inUse = slots.filter(({ key }) => files.some((file) => file.slot === key));
  const unplaced = files.filter(({ slot }) => !slot);
  const removeFile = (id: string) => setFiles((all) => all.filter((file) => file.id !== id));

  return (
    <>
      {finished ? (
        <ImportDone files={files} accounts={accounts} left={finished.left} onMore={restart} />
      ) : (
        <PageHeader title="Import files">
          Put everything in here at once. We work out which account each file belongs to and sort
          the purchases.
        </PageHeader>
      )}
      <div className="space-y-4 empty:hidden not-first:mt-4">
        {!finished && (
          <DropZone
            label={files.length > 0 ? "Add more files" : "Choose files"}
            accept=".csv,.txt,.pdf,.png,.jpg,.jpeg,.webp,text/csv,application/pdf,image/png,image/jpeg,image/webp"
            compact={files.length > 0 || pictures.length > 0}
            disabled={importing !== undefined}
            onFiles={addFiles}
          >
            {files.length === 0 && (
              <div>
                <h2 className="text-xl">Drop your files here</h2>
                <p className="mt-1 max-w-md text-ink-soft">
                  Credit card, chequing and savings statements as CSV or PDF, and screenshots of
                  your investments.
                </p>
              </div>
            )}
          </DropZone>
        )}
        {files.length === 0 && <Gaps accounts={accounts} />}
        {pictures.map(({ id, file }) => (
          <PictureReview
            key={id}
            file={file}
            onRemove={() => setPictures((all) => all.filter((picture) => picture.id !== id))}
          />
        ))}
      </div>
      {!finished && (
        <form onSubmit={submit} className="mt-4">
          <fieldset disabled={importing !== undefined} className="min-w-0 space-y-4">
            {unplaced.length > 0 && (
              <ul aria-label="Files being read" className="space-y-3">
                {unplaced.map((file) => (
                  <FileCard key={file.id} file={file} onRemove={() => removeFile(file.id)} />
                ))}
              </ul>
            )}
            {inUse.map((slot) => (
              <AccountSlot
                key={slot.key}
                slot={slot}
                slots={slots.filter((other) => !other.isNew || inUse.includes(other))}
                files={files.filter((file) => file.slot === slot.key)}
                onChange={changeSlot}
                onMove={moveFile}
                onMapping={changeMapping}
                onRemoveFile={removeFile}
              />
            ))}
          </fieldset>
          {files.length === 0 ? (
            <WhereToFind />
          ) : (
            <div className="sticky bottom-20 z-10 mt-6 space-y-3 rounded-md border border-line bg-surface p-4 sm:px-7 lg:bottom-4">
              {problem && <ErrorNote>{problem}</ErrorNote>}
              <div className="flex flex-wrap items-center gap-x-5 gap-y-2">
                <Button
                  type="submit"
                  busy={importing !== undefined || reading}
                  disabled={ready.length === 0}
                >
                  {importing !== undefined
                    ? `Importing ${importing} of ${ready.length}`
                    : reading
                      ? "Reading your files"
                      : `Import ${plural(ready.length, "statement")}`}
                </Button>
                <p className="text-sm text-ink-soft">Rows you already have are skipped.</p>
              </div>
            </div>
          )}
        </form>
      )}
    </>
  );
}

const needsDate = (file: StatementFile) => Boolean(file.mapping && !file.mapping.date_format);

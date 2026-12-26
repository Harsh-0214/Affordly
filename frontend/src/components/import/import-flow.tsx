"use client";

import { type FormEvent, useRef, useState } from "react";
import { type GroupId, MONEY_GROUPS } from "@/lib/accounts";
import { api, messageFrom, type Schemas } from "@/lib/api";
import { plural, today } from "@/lib/format";
import { useApi, useRefresh } from "@/lib/hooks";
import { firstMapping, type Mapping, type Slot, type StatementFile } from "@/lib/import";
import { readPdf } from "@/lib/pdf/read-pdf";
import { PdfProblem, toCsv } from "@/lib/pdf/statement";
import { decodeStatement, fileProblem, isPdf } from "@/lib/statement-file";
import { Button } from "../ui/button";
import { ErrorNote, LoadFailed, Loading } from "../ui/feedback";
import { PageHeader } from "../ui/page";
import { AccountSlot } from "./account-slot";
import { ImportDone } from "./import-done";
import { WhereToFind } from "./where-to-find";

const MAX_FILES = 40;

const explain = (caught: unknown) =>
  caught instanceof PdfProblem ? caught.message : messageFrom(caught);

function newSlot(group: GroupId, isFirst: boolean): Slot {
  const { kinds, firstName } = MONEY_GROUPS.find(({ id }) => id === group)!;
  return {
    key: isFirst ? `first-${group}` : crypto.randomUUID(),
    group,
    name: isFirst ? firstName : "",
    kind: kinds[0]!,
    isNew: true,
  };
}

/** Accounts already here, then new ones. A group with none starts with one ready to use. */
function slotsIn(group: GroupId, accounts: Schemas["AccountRead"][], added: Slot[]): Slot[] {
  const { kinds } = MONEY_GROUPS.find(({ id }) => id === group)!;
  const mine = added.filter((slot) => slot.group === group);
  const known = accounts
    .filter((account) => kinds.includes(account.kind))
    .map(({ id, name, kind }): Slot => ({ key: id, group, name, kind, isNew: false }));
  const first = newSlot(group, true);
  const needsFirst = known.length === 0 && !mine.some(({ key }) => key === first.key);
  return [...known, ...(needsFirst ? [first] : []), ...mine];
}

export function ImportFlow() {
  const refresh = useRefresh();
  const accountList = useApi<Schemas["AccountList"]>("/accounts");
  const [files, setFiles] = useState<StatementFile[]>([]);
  const [added, setAdded] = useState<Slot[]>([]);
  const [importing, setImporting] = useState<number>();
  const [problem, setProblem] = useState<string>();
  const [finished, setFinished] = useState(false);
  // Only the newest answer about a file counts, if its columns change while we wait.
  const latest = useRef(new Map<string, Mapping>());

  if (accountList.error) {
    return <LoadFailed error={accountList.error} retry={() => accountList.mutate()} />;
  }
  if (!accountList.data) return <Loading what="your accounts" />;
  const { accounts } = accountList.data;
  const slots = MONEY_GROUPS.flatMap(({ id }) => slotsIn(id, accounts, added));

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

  async function read(id: string, file: File, group: GroupId) {
    const refused = fileProblem(file);
    if (refused) return patch(id, { error: refused });
    try {
      const bytes = await file.arrayBuffer();
      const pdf = isPdf(file) ? await readPdf(bytes, today()) : undefined;
      const content = pdf ? toCsv(pdf) : decodeStatement(bytes);
      const preview = await api<Schemas["Preview"]>("/imports/preview", "POST", { content });
      patch(id, {
        content,
        preview,
        isPdf: Boolean(pdf),
        balanceCheck: pdf?.balanceCheck,
        missed: pdf?.missed,
        closing: pdf?.closing,
      });
      await check(id, content, firstMapping(preview, group));
    } catch (caught) {
      patch(id, { error: explain(caught) });
    }
  }

  async function addFiles(slot: Slot, chosen: File[]) {
    setProblem(undefined);
    const room = MAX_FILES - files.length;
    if (chosen.length > room) {
      setProblem(`You can import ${MAX_FILES} files at a time. Import these, then add the rest.`);
    }
    const waiting = chosen.slice(0, room).map((file) => ({ id: crypto.randomUUID(), file }));
    if (slot.isNew) keep(slot);
    setFiles((all) => [
      ...all,
      ...waiting.map(({ id, file }) => ({ id, slot: slot.key, fileName: file.name })),
    ]);
    // One at a time, so a year of PDFs does not freeze a phone.
    for (const { id, file } of waiting) await read(id, file, slot.group);
  }

  /** Remember a new account, or a change to one. */
  const keep = (slot: Slot) =>
    setAdded((all) =>
      all.some(({ key }) => key === slot.key)
        ? all.map((other) => (other.key === slot.key ? slot : other))
        : [...all, slot],
    );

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
      } catch (caught) {
        patch(file.id, { check: undefined, error: messageFrom(caught) });
      }
    }
    await refresh();
    setImporting(undefined);
    setFinished(true);
  }

  function restart() {
    setFiles([]);
    setAdded([]);
    setFinished(false);
  }

  if (finished) return <ImportDone files={files} accounts={accounts} onMore={restart} />;

  return (
    <form onSubmit={submit}>
      <PageHeader title="Import statements">
        Add files under the account they came from. You can pick several at once, as CSV or PDF.
      </PageHeader>
      <fieldset disabled={importing !== undefined} className="min-w-0 space-y-6">
        {MONEY_GROUPS.map((group) => {
          const mine = slots.filter((slot) => slot.group === group.id);
          return (
            <section
              key={group.id}
              aria-labelledby={`group-${group.id}`}
              className="rounded-md bg-surface p-5 sm:p-7"
            >
              <h2 id={`group-${group.id}`} className="text-xl">
                {group.title}
              </h2>
              <p className="mt-1 text-ink-soft">{group.about}</p>
              <ul className="mt-4 divide-y divide-line">
                {mine.map((slot) => (
                  <AccountSlot
                    key={slot.key}
                    slot={slot}
                    group={group}
                    files={files.filter((file) => file.slot === slot.key)}
                    gaps={accounts.find(({ id }) => id === slot.key)?.gaps ?? []}
                    onFiles={(chosen) => addFiles(slot, chosen)}
                    onChange={keep}
                    onMapping={changeMapping}
                    onRemoveFile={(id) => setFiles((all) => all.filter((file) => file.id !== id))}
                  />
                ))}
              </ul>
              <Button
                look="quiet"
                className="-ml-3 px-3! font-normal!"
                onClick={() => keep(newSlot(group.id, false))}
              >
                {group.another}
              </Button>
            </section>
          );
        })}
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
  );
}

const needsDate = (file: StatementFile) => Boolean(file.mapping && !file.mapping.date_format);

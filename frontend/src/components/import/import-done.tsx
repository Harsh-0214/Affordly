import Link from "next/link";
import type { Schemas } from "@/lib/api";
import { longDate, money, plural } from "@/lib/format";
import type { StatementFile } from "@/lib/import";
import { Button, buttonClass } from "../ui/button";
import { Icon } from "../ui/icon";

function result({ summary, error, closing }: StatementFile): string {
  if (!summary) return error ?? "Not imported.";
  const { added, duplicates, skipped_lines: skipped } = summary;
  const parts = [`${added} added`];
  if (duplicates > 0) parts.push(`${duplicates} you already had`);
  if (skipped.length > 0) {
    parts.push(`could not read ${skipped.length === 1 ? "line" : "lines"} ${skipped.join(", ")}`);
  }
  const balance =
    summary.balance_updated && closing
      ? ` Balance set to ${money(closing.cents)}, as of ${longDate(closing.date)}.`
      : "";
  return `${parts.join(", ")}.${balance}`;
}

export function ImportDone({
  files,
  accounts,
  onMore,
}: {
  files: StatementFile[];
  accounts: Schemas["AccountRead"][];
  onMore: () => void;
}) {
  const total = (key: "added" | "unsorted") =>
    files.reduce((sum, { summary }) => sum + (summary?.[key] ?? 0), 0);
  const added = total("added");
  const failed = files.filter(({ summary }) => !summary).length;
  const needsBalance = accounts.some((account) => account.balance_cents === null);
  return (
    <section role="status" className="max-w-2xl animate-rise rounded-md bg-surface p-7 sm:p-10">
      {added > 0 && (
        <span className="mb-5 flex size-14 animate-pop items-center justify-center rounded-full bg-go-pale text-go">
          <Icon name="check" draw className="size-8" />
        </span>
      )}
      <h1 className="text-3xl">
        {added > 0 ? `${plural(added, "transaction")} added` : "Nothing new to add"}
      </h1>
      {failed > 0 && (
        <p className="mt-3 font-semibold text-stop">
          {plural(failed, "file was", "files were")} not imported. Add{" "}
          {failed === 1 ? "it" : "them"} again to retry.
        </p>
      )}
      <ul className="mt-5 divide-y divide-line">
        {files.map((file) => (
          <li key={file.id} className="py-3">
            <p className="font-semibold break-all">{file.fileName}</p>
            <p className={`text-sm ${file.summary ? "text-ink-soft" : "text-stop"}`}>
              {result(file)}
            </p>
          </li>
        ))}
      </ul>
      {total("unsorted") > 0 && (
        <p className="mt-3">
          {plural(total("unsorted"), "purchase")} still need a category.{" "}
          <Link href="/spending?category=uncategorized" className="underline underline-offset-4">
            Sort them
          </Link>
        </p>
      )}
      {needsBalance && (
        <p className="mt-3">
          <strong>Next, add your balances.</strong> Statements show what moved, not how much is in
          each account today.
        </p>
      )}
      <div className="mt-6 flex flex-wrap gap-4">
        {needsBalance && (
          <Link href="/accounts" className={buttonClass()}>
            Add my balances
          </Link>
        )}
        <Link href="/overview" className={buttonClass(needsBalance ? "secondary" : "primary")}>
          See my overview
        </Link>
        <Button look="quiet" onClick={onMore}>
          Import more
        </Button>
      </div>
      <p className="mt-5 text-sm text-ink-soft">
        If something looks wrong, you can remove an account in{" "}
        <Link href="/accounts" className="underline underline-offset-4">
          Accounts
        </Link>{" "}
        and import it again.
      </p>
    </section>
  );
}

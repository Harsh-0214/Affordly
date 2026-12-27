import Link from "next/link";
import { useState } from "react";
import type { Schemas } from "@/lib/api";
import { longDate, money, plural } from "@/lib/format";
import type { StatementFile } from "@/lib/import";
import { QuickBalances } from "../accounts/quick-balances";
import { PayNote } from "../pay-note";
import { ShopsToSort, useUnsorted } from "../sort-shops";
import { Button, buttonClass } from "../ui/button";
import { Icon } from "../ui/icon";

function result({ summary, error, closing }: StatementFile): string {
  if (!summary) return error ?? "Not imported.";
  const { added, duplicates, replaced, skipped_lines: skipped } = summary;
  const parts = [`${added} added`];
  if (duplicates > 0) parts.push(`${duplicates} you already had`);
  if (replaced > 0) parts.push(`${replaced} took the place of ones you typed in`);
  if (skipped.length > 0) {
    parts.push(`could not read ${skipped.length === 1 ? "line" : "lines"} ${skipped.join(", ")}`);
  }
  const balance =
    summary.balance_updated && closing
      ? ` Balance set to ${money(closing.cents)}, as of ${longDate(closing.date)}.`
      : "";
  return `${parts.join(", ")}.${balance}`;
}

/** Few enough to answer right here. The rest wait behind one press. */
const SHOPS_AT_ONCE = 6;

function FileResults({ files }: { files: StatementFile[] }) {
  return (
    <ul className="divide-y divide-line">
      {files.map((file) => (
        <li key={file.id} className="py-3">
          <p className="font-semibold break-all">{file.fileName}</p>
          <p className={`text-sm ${file.summary ? "text-ink-soft" : "text-stop"}`}>
            {result(file)}
          </p>
        </li>
      ))}
    </ul>
  );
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
  const { data: unsorted } = useUnsorted();
  // Kept on screen once the last one is answered, to say so.
  const [hadShops, setHadShops] = useState(false);
  const shops = unsorted?.shops.length ?? 0;
  if (shops > 0 && !hadShops) setHadShops(true);
  const added = files.reduce((sum, { summary }) => sum + (summary?.added ?? 0), 0);
  const failed = files.filter(({ summary }) => !summary).length;
  // One line each is enough, unless a file needs a closer look.
  const allGood =
    files.length > 1 && files.every(({ summary }) => summary?.skipped_lines.length === 0);
  return (
    <div className="space-y-4">
      <section className="animate-rise rounded-md bg-surface p-7 sm:p-10">
        <div role="status">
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
          {unsorted && (added > 0 || shops > 0) && (
            <p className="mt-3 text-lg">
              {shops === 0
                ? "Every one of them is sorted into a category."
                : `Only ${plural(shops, "shop")} left that we don't know. Tell us once and we'll remember.`}
            </p>
          )}
        </div>
        <div className="mt-5">
          {allGood ? (
            <details>
              <summary className="cursor-pointer font-semibold">
                See all {files.length} files
              </summary>
              <FileResults files={files} />
            </details>
          ) : (
            <FileResults files={files} />
          )}
        </div>
        <div className="mt-6 flex flex-wrap gap-4">
          <Link href="/overview" className={buttonClass(shops > 0 ? "secondary" : "primary")}>
            See my overview
          </Link>
          <Button look="quiet" onClick={onMore}>
            Import more
          </Button>
        </div>
      </section>
      {unsorted && hadShops && (
        <section aria-labelledby="left-to-sort">
          <h2 id="left-to-sort" className="mt-8 mb-4 text-2xl">
            {shops > 0 ? "Where do these belong?" : "All sorted"}
          </h2>
          <ShopsToSort data={unsorted} most={SHOPS_AT_ONCE}>
            <p className="rounded-md bg-surface p-5 sm:px-7">
              That was the last one. Your overview is ready when you are.
            </p>
          </ShopsToSort>
        </section>
      )}
      <div className="grid gap-4 *:mb-0! empty:hidden">
        <QuickBalances accounts={accounts} />
        <PayNote />
      </div>
      <p className="text-sm text-ink-soft">
        If something looks wrong, you can remove an account in{" "}
        <Link href="/accounts" className="underline underline-offset-4">
          Accounts
        </Link>{" "}
        and import it again.
      </p>
    </div>
  );
}

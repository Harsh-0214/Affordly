import Link from "next/link";
import type { Schemas } from "@/lib/api";
import { longDate, plural } from "@/lib/format";
import { Button, buttonClass } from "../ui/button";

export function ImportDone({
  summary,
  onAnother,
}: {
  summary: Schemas["ImportSummary"];
  onAnother: () => void;
}) {
  const { added, duplicates, unsorted, skipped_lines: skipped } = summary;
  return (
    <section role="status" className="max-w-xl rounded-md bg-paper p-6 sm:p-8">
      <h2 className="text-xl">
        {added > 0 ? `${plural(added, "transaction")} added` : "Nothing new to add"}
      </h2>
      <ul className="mt-3 space-y-1 text-ink-soft">
        <li>
          From {longDate(summary.first_date)} to {longDate(summary.last_date)}.
        </li>
        {duplicates > 0 && <li>We skipped {plural(duplicates, "transaction")} you already had.</li>}
        {unsorted > 0 && <li>{plural(unsorted, "purchase")} still need a category.</li>}
        {skipped.length > 0 && (
          <li>
            We could not read {skipped.length === 1 ? "line" : "lines"} {skipped.join(", ")}. This
            is often a total, a note or a date that has not happened yet.
          </li>
        )}
      </ul>
      {added > 0 && (
        <p className="mt-3 text-sm text-ink-soft">
          If something looks wrong, you can remove this account in{" "}
          <Link href="/settings" className="underline underline-offset-4">
            Settings
          </Link>{" "}
          and import it again.
        </p>
      )}
      <div className="mt-6 flex flex-wrap gap-4">
        <Link href="/overview" className={buttonClass()}>
          See my overview
        </Link>
        <Button look="secondary" onClick={onAnother}>
          Import another
        </Button>
      </div>
    </section>
  );
}

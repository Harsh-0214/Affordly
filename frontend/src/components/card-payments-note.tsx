"use client";

import { useId, useState } from "react";
import { api, type Schemas } from "@/lib/api";
import { useCategories } from "@/lib/categories";
import { money, plural, readable, shortDate } from "@/lib/format";
import { useAction, useApi } from "@/lib/hooks";
import { Button } from "./ui/button";
import { ErrorNote, SuccessNote } from "./ui/feedback";
import { Icon } from "./ui/icon";

type Review = Schemas["TransferReview"];

function Rows({ id, review }: { id: string; review: Review }) {
  const { label } = useCategories();
  return (
    <div id={id} className="mt-5">
      <ul
        // Long lists scroll on their own, so the keyboard needs a way in.
        tabIndex={0}
        aria-label="What we found"
        className="max-h-80 divide-y divide-line overflow-y-auto border-y border-line"
      >
        {review.items.map((item) => (
          <li key={item.id} className="flex items-baseline justify-between gap-4 py-3">
            <span className="min-w-0 break-words">
              <span className="font-semibold">{readable(item.description)}</span>
              <span className="block text-sm text-ink-soft">
                {shortDate(item.posted_on)}, now under {label(item.category)}
              </span>
            </span>
            <span className="figure shrink-0 pr-2 font-bold">
              {money(Math.abs(item.amount_cents))}
            </span>
          </li>
        ))}
      </ul>
      {review.count > review.items.length && (
        <p className="mt-2 text-sm text-ink-soft">
          These are the newest {review.items.length} of {review.count}.
        </p>
      )}
    </div>
  );
}

/** Asks about card payments the person once sorted as something else. */
export function CardPaymentsNote() {
  const { data } = useApi<Review>("/transfers/review");
  const { run, busy, error } = useAction();
  const [open, setOpen] = useState(false);
  const [notice, setNotice] = useState<string>();
  const id = useId();

  const answer = (accept: boolean) =>
    run(async () => {
      const { updated } = await api<Schemas["ReviewAnswered"]>("/transfers/review", "POST", {
        accept,
      });
      setNotice(
        accept
          ? `Done! ${plural(updated, "payment")} now ${updated === 1 ? "counts" : "count"} as transfers, so your spending is only what you really spent.`
          : "No problem. Everything stays where you put it, and we won't ask about these again.",
      );
    });

  if (!data?.count)
    return notice ? (
      <div className="mb-4">
        <SuccessNote>{notice}</SuccessNote>
      </div>
    ) : null;

  const one = data.count === 1;
  return (
    <section
      aria-labelledby={`${id}-title`}
      className="mb-4 flex animate-rise gap-4 rounded-md bg-surface p-5 sm:p-7"
    >
      <span
        aria-hidden
        className="flex size-10 shrink-0 items-center justify-center rounded-sm bg-tint text-accent max-sm:hidden"
      >
        <Icon name="card" />
      </span>
      <div className="min-w-0 grow">
        <h2 id={`${id}-title`} className="card-title">
          {one ? "Is this just you paying yourself?" : "Are these just you paying yourself?"}
        </h2>
        <p className="mt-1.5 max-w-prose">
          {one ? "This one looks" : `These ${data.count} look`} like{" "}
          {one ? "a payment to your own card or a move" : "payments to your own card or moves"}{" "}
          between your accounts, <strong className="figure">{money(data.total_cents)}</strong>
          {one ? "" : " in all"}. Count {one ? "it as a transfer" : "them as transfers"}, so{" "}
          {one ? "it doesn't" : "they don't"} look like spending?
        </p>
        {open && <Rows id={`${id}-rows`} review={data} />}
        {error && (
          <div className="mt-4">
            <ErrorNote>{error}</ErrorNote>
          </div>
        )}
        <div className="mt-5 flex flex-wrap items-center gap-3">
          <Button busy={busy} onClick={() => answer(true)}>
            {one ? "Yes, it's a transfer" : "Yes, they're transfers"}
          </Button>
          <Button look="secondary" disabled={busy} onClick={() => answer(false)}>
            {one ? "No, leave it" : "No, leave them"}
          </Button>
          <Button
            look="quiet"
            className="px-2!"
            aria-expanded={open}
            aria-controls={open ? `${id}-rows` : undefined}
            onClick={() => setOpen(!open)}
          >
            {open ? "Hide" : "Show me"}
          </Button>
        </div>
      </div>
    </section>
  );
}

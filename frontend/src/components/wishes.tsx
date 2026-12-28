"use client";

import Link from "next/link";
import { useState } from "react";
import { api, type Schemas } from "@/lib/api";
import { longDate, money, plural } from "@/lib/format";
import { useAction, useApi } from "@/lib/hooks";
import { Button } from "./ui/button";
import { ErrorNote } from "./ui/feedback";
import { Icon } from "./ui/icon";

type Wish = Schemas["WishRead"];
type Decision = "bought" | "skipped";

function WishRow({
  wish,
  onDecided,
}: {
  wish: Wish;
  onDecided: (wish: Wish, decision: Decision) => void;
}) {
  const { run, busy, error } = useAction();
  const decide = async (decision: Decision) => {
    if (await run(() => api(`/wishes/${wish.id}/decision`, "POST", { decision })))
      onDecided(wish, decision);
  };
  const isReady = wish.days_left === 0;
  return (
    <li className="flex flex-wrap items-center justify-between gap-x-6 gap-y-3 py-4">
      <div className="min-w-0">
        <p className="font-semibold break-words">
          {wish.name} <span className="figure">{money(wish.price_cents)}</span>
        </p>
        <p className="text-sm text-ink-soft">
          {isReady ? (
            <strong className="text-ink">You slept on it. Still want it?</strong>
          ) : (
            `${plural(wish.days_left, "more night")}, then decide on ${longDate(wish.ready_on)}.`
          )}
        </p>
        {error && <ErrorNote>{error}</ErrorNote>}
      </div>
      <div className="flex flex-wrap gap-2">
        <Button
          look={isReady ? "primary" : "secondary"}
          className="px-4!"
          disabled={busy}
          aria-label={`Not anymore: ${wish.name}`}
          onClick={() => decide("skipped")}
        >
          Not anymore
        </Button>
        <Button
          look="secondary"
          className="px-4!"
          disabled={busy}
          aria-label={`I bought it: ${wish.name}`}
          onClick={() => decide("bought")}
        >
          I bought it
        </Button>
      </div>
    </li>
  );
}

/** Things the person wants, waiting for the first rush to pass. */
export function WishesPanel() {
  const { data } = useApi<Schemas["WishList"]>("/wishes");
  const { run, busy, error } = useAction();
  const [last, setLast] = useState<{ wish: Wish; decision: Decision }>();
  if (!data || (data.waiting.length === 0 && data.skipped_count === 0 && !last)) return null;
  return (
    <section
      id="wishes"
      aria-labelledby="wishes-title"
      className="mt-6 scroll-mt-20 animate-rise rounded-md bg-surface p-5 sm:p-7"
    >
      <h2 id="wishes-title" className="text-xl">
        Sleeping on it
      </h2>
      {data.skipped_count > 0 && (
        <p className="mt-1">
          You let {plural(data.skipped_count, "thing")} go, and{" "}
          <strong className="figure">{money(data.skipped_cents)}</strong> stayed yours.{" "}
          <Link href="/goals" className="font-bold underline underline-offset-4">
            Give it a goal
          </Link>
        </p>
      )}
      <div role="status">
        {last && (
          <p className="mt-3 flex flex-wrap items-center gap-x-3 rounded-sm bg-tint px-4 py-1">
            <span className="py-1.5">
              {last.decision === "skipped"
                ? `${money(last.wish.price_cents)} back in your corner. Nice one.`
                : `Enjoy it! You gave it some thought, so no second-guessing.`}
            </span>
            <Button
              look="quiet"
              className="px-2!"
              busy={busy}
              onClick={async () => {
                const path = `/wishes/${last.wish.id}/decision`;
                if (await run(() => api(path, "POST", { decision: null }))) setLast(undefined);
              }}
            >
              Undo
            </Button>
          </p>
        )}
      </div>
      {error && <ErrorNote>{error}</ErrorNote>}
      <ul className="mt-1 divide-y divide-line">
        {data.waiting.map((wish) => (
          <WishRow
            key={wish.id}
            wish={wish}
            onDecided={(decided, decision) => setLast({ wish: decided, decision })}
          />
        ))}
      </ul>
    </section>
  );
}

/** Shown on the overview when the waiting is over for something. */
export function WishLink() {
  const { data } = useApi<Schemas["WishList"]>("/wishes");
  const [first, ...rest] = data?.waiting.filter((wish) => wish.days_left === 0) ?? [];
  if (!first) return null;
  return (
    <Link
      href="/afford#wishes"
      className="group flex animate-rise items-center gap-4 rounded-md bg-tint px-5 py-4 transition-colors hover:bg-tint-deep sm:px-7"
    >
      <Icon name="moon" className="size-6 shrink-0 text-accent" />
      <span className="min-w-0 grow break-words">
        <strong>Slept on it?</strong> {first.name}
        {rest.length > 0 && ` and ${rest.length} more`}: still want it?
      </span>
      <Icon
        name="arrow"
        className="shrink-0 transition-transform duration-150 group-hover:translate-x-0.5"
      />
    </Link>
  );
}

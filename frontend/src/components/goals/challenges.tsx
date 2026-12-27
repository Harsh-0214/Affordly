"use client";

import Link from "next/link";
import { useState } from "react";
import { api, type Schemas } from "@/lib/api";
import { useCategories } from "@/lib/categories";
import { money, nearDate, plural, today } from "@/lib/format";
import { useAction, useApi } from "@/lib/hooks";
import { Button } from "../ui/button";
import { ErrorNote } from "../ui/feedback";
import { SelectField } from "../ui/field";
import { Icon, type IconName } from "../ui/icon";
import { ProgressBar } from "../ui/progress";

type Offer = Schemas["OfferRead"];
type Challenge = Schemas["ChallengeRead"];
type Naming = (key: string) => string;

const ICONS: Record<Challenge["kind"], IconName> = { trim: "budget", skip: "clock", quiet: "moon" };

function useChallenges() {
  return useApi<Schemas["ChallengeList"]>("/challenges").data;
}

function title(
  { kind, category, target_cents, target_days }: Offer | Challenge,
  label: Naming,
): string {
  const name = category ? label(category) : "";
  if (kind === "trim") return `${name} under ${money(target_cents, { round: true })} for 30 days`;
  if (kind === "skip") return `A week without: ${name.toLowerCase()}`;
  return `${plural(target_days, "treat-free day")} in a week`;
}

function pitch({ kind, usual_cents: usual, target_cents: target }: Offer): string {
  const worth = money(usual - target, { round: true });
  if (kind === "trim") {
    return `You usually spend about ${money(usual, { round: true })}. Pull it off and you keep ${worth}.`;
  }
  if (kind === "skip") return `Seven days, that is all. It is worth about ${worth} to you.`;
  return "Bills, groceries and getting around don't count. Eating out, shopping and fun do.";
}

function headline(challenge: Challenge): string {
  const { status, starts_on: start, ends_on: end, saved_cents: saved } = challenge;
  if (status === "won") {
    return saved > 0 ? `You did it! ${money(saved, { round: true })} kept.` : "You did it!";
  }
  if (status === "missed") return "Not this time. You tried, and that already beats most people.";
  if (status === "waiting") {
    return "Time is up! Import your newest statements and we will tell you how it went.";
  }
  return start > today() ? `Starts ${nearDate(start)}. Rest up.` : `On until ${nearDate(end)}.`;
}

function progress(challenge: Challenge): { percent: number; words: string } {
  const { kind, starts_on: start, ends_on: end, known_through: known } = challenge;
  const days = (from: string, to: string) => (Date.parse(to) - Date.parse(from)) / 86_400_000 + 1;
  if (kind === "trim") {
    const { spent_cents: spent, target_cents: target } = challenge;
    return {
      percent: target ? (spent / target) * 100 : 0,
      words: `${money(spent, { round: true })} of ${money(target, { round: true })} spent`,
    };
  }
  if (kind === "quiet") {
    const { quiet_days: quiet, target_days: target } = challenge;
    return { percent: (quiet / target) * 100, words: `${quiet} of ${plural(target, "day")}` };
  }
  const all = days(start, end);
  const seen = known ? Math.min(Math.max(days(start, known), 0), all) : 0;
  return { percent: (seen / all) * 100, words: `${seen} of ${plural(all, "day")} checked` };
}

/** Decide what happens with what was not spent. */
function Winnings({ challenge, goals }: { challenge: Challenge; goals: Schemas["GoalRead"][] }) {
  const { run, busy, error } = useAction();
  const open = goals.filter(({ remaining_cents: left }) => left > 0);
  const [goal, setGoal] = useState(open[0]?.id ?? "");
  const settle = (goal_id: string | null) =>
    run(() => api(`/challenges/${challenge.id}/settle`, "POST", { goal_id }));
  const amount = money(challenge.saved_cents, { round: true });
  if (challenge.saved_cents === 0 || open.length === 0) {
    return (
      <>
        <Button look="secondary" busy={busy} onClick={() => settle(null)}>
          Take a bow
        </Button>
        {error && <ErrorNote>{error}</ErrorNote>}
      </>
    );
  }
  return (
    <div className="space-y-3">
      <SelectField
        label={`Put the ${amount} toward`}
        value={goal}
        onChange={({ target }) => setGoal(target.value)}
      >
        {open.map(({ id, name }) => (
          <option key={id} value={id}>
            {name}
          </option>
        ))}
      </SelectField>
      <div className="flex flex-wrap gap-3">
        <Button busy={busy} onClick={() => settle(goal)}>
          Add it to my goal
        </Button>
        <Button look="quiet" disabled={busy} onClick={() => settle(null)}>
          No thanks
        </Button>
      </div>
      <p className="text-sm text-ink-soft">
        This updates your goal here. Move the money at your bank to make it real.
      </p>
      {error && <ErrorNote>{error}</ErrorNote>}
    </div>
  );
}

function ChallengeCard({
  challenge,
  goals,
}: {
  challenge: Challenge;
  goals: Schemas["GoalRead"][];
}) {
  const { label } = useCategories();
  const { run, busy, error } = useAction();
  const { status, kind } = challenge;
  const { percent, words } = progress(challenge);
  const won = status === "won";
  const name = title(challenge, label);
  const near = kind === "trim" && percent >= 80;
  return (
    <li
      className={`flex animate-rise flex-col gap-4 rounded-md p-5 sm:p-7 ${won ? "bg-tint" : "bg-surface"}`}
    >
      <div className="flex items-start gap-3">
        <span
          aria-hidden
          className={`flex size-10 shrink-0 items-center justify-center rounded-sm text-accent ${won ? "bg-surface" : "bg-tint"}`}
        >
          <Icon name={won ? "trophy" : ICONS[kind]} />
        </span>
        <div>
          <h3 className="text-lg">{name}</h3>
          <p className="mt-0.5">{headline(challenge)}</p>
        </div>
      </div>
      {!won && (
        <div>
          <ProgressBar
            percent={Math.min(percent, 100)}
            tone={status === "missed" ? "bg-stop" : near ? "bg-wait" : undefined}
          />
          <p className="mt-1.5 text-sm text-ink-soft">{words}</p>
        </div>
      )}
      {won ? (
        <Winnings challenge={challenge} goals={goals} />
      ) : (
        <div className="mt-auto flex flex-wrap items-center gap-3">
          {status === "waiting" && (
            <Link href="/import" className="font-semibold text-accent underline underline-offset-4">
              Import files
            </Link>
          )}
          <Button
            look="quiet"
            className="px-0!"
            busy={busy}
            aria-label={`${status === "missed" ? "Clear it away" : "Drop this one"}: ${name}`}
            onClick={() => run(() => api(`/challenges/${challenge.id}`, "DELETE"))}
          >
            {status === "missed" ? "Clear it away" : "Drop this one"}
          </Button>
        </div>
      )}
      {error && <ErrorNote>{error}</ErrorNote>}
    </li>
  );
}

function OfferCard({ offer }: { offer: Offer }) {
  const { label } = useCategories();
  const { run, busy, error } = useAction();
  const { kind, category } = offer;
  const name = title(offer, label);
  return (
    <li className="flex animate-rise flex-col items-start gap-4 rounded-md bg-surface p-5 sm:p-7">
      <div className="flex items-start gap-3">
        <span
          aria-hidden
          className="flex size-10 shrink-0 items-center justify-center rounded-sm bg-tint text-accent"
        >
          <Icon name={ICONS[kind]} />
        </span>
        <div>
          <h3 className="text-lg">{name}</h3>
          <p className="mt-0.5 text-ink-soft">{pitch(offer)}</p>
        </div>
      </div>
      <Button
        look="secondary"
        className="mt-auto"
        busy={busy}
        aria-label={`I'm in: ${name}`}
        onClick={() => run(() => api("/challenges", "POST", { kind, category }))}
      >
        I&apos;m in
      </Button>
      {error && <ErrorNote>{error}</ErrorNote>}
    </li>
  );
}

/** Small challenges sized by real spending. The statements say how they went, so nobody has to. */
export function ChallengePanel({ goals }: { goals: Schemas["GoalRead"][] }) {
  const data = useChallenges();
  if (!data || data.offers.length + data.challenges.length === 0) return null;
  const open = data.challenges.filter(({ is_settled: settled }) => !settled);
  const won = data.challenges.filter(({ status }) => status === "won");
  const kept = won.reduce((sum, { saved_cents: cents }) => sum + cents, 0);
  return (
    <section aria-labelledby="challenges" className="mt-12">
      <h2 id="challenges" className="text-2xl sm:text-3xl">
        Small challenges
      </h2>
      <p className="mt-2 mb-5 max-w-prose text-ink-soft">
        Pick one and it starts tomorrow. Your statements keep score, so there is nothing to fill in.
        {won.length > 0 && (
          <>
            {" "}
            <strong className="text-ink">
              {plural(won.length, "win")} so far
              {kept > 0 && `, worth ${money(kept, { round: true })}`}!
            </strong>
          </>
        )}
      </p>
      <ul className="stagger grid gap-4 grid-cols-[repeat(auto-fit,minmax(min(100%,20rem),1fr))]">
        {open.map((challenge) => (
          <ChallengeCard key={challenge.id} challenge={challenge} goals={goals} />
        ))}
        {data.offers.map((offer) => (
          <OfferCard key={`${offer.kind} ${offer.category}`} offer={offer} />
        ))}
      </ul>
    </section>
  );
}

/** The ones going on now, for the overview. */
export function ChallengeLines() {
  const data = useChallenges();
  const { label } = useCategories();
  const open = data?.challenges.filter(
    ({ is_settled, status }) => !is_settled && status !== "missed",
  );
  if (!open?.length) return null;
  return (
    <ul className="mb-3 space-y-2">
      {open.map((challenge) => (
        <li key={challenge.id} className="flex items-start gap-3 rounded-sm bg-tint px-4 py-3">
          <Icon
            name={challenge.status === "won" ? "trophy" : ICONS[challenge.kind]}
            className="mt-0.5 size-5 shrink-0 text-accent"
          />
          <span className="min-w-0">
            <strong className="block">{title(challenge, label)}</strong>
            <span className="text-sm">
              {challenge.status === "running" && challenge.starts_on <= today()
                ? `${progress(challenge).words}.`
                : headline(challenge)}
            </span>
          </span>
        </li>
      ))}
    </ul>
  );
}

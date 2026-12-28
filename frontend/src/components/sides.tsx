"use client";

import { api, type Schemas } from "@/lib/api";
import { money, plural } from "@/lib/format";
import { useAction, useApi } from "@/lib/hooks";
import type { Notice } from "./assign-bar";
import { Icon } from "./ui/icon";

export type Side = Schemas["Side"];
export type Verdict = Schemas["Rating"];
export type Sides = Schemas["SidesRead"];
type Opinion = Schemas["Opinion"];

/** The same four names and colours wherever good and bad purchases are told apart. */
export const SIDES: { side: Side; label: string; bar: string }[] = [
  { side: "need", label: "Needs", bar: "bg-out" },
  { side: "good", label: "Worth it", bar: "bg-in" },
  { side: "open", label: "Not rated yet", bar: "bg-line-strong/45" },
  { side: "bad", label: "Regrets", bar: "bg-stop" },
];
const CENTS = {
  need: "need_cents",
  good: "good_cents",
  bad: "bad_cents",
  open: "open_cents",
} as const;

export const centsOn = (sides: Sides, side: Side) => Math.max(sides[CENTS[side]], 0);

export const usePicture = () => useApi<Schemas["PictureRead"]>("/worth-it/picture");

/** What someone thinks of a whole shop. New purchases there follow it. */
export function useOpinion(merchant: string) {
  const action = useAction();
  const save = (opinion: Opinion | null) =>
    action.run(() => api("/worth-it/opinions", "PUT", { merchant, opinion }));
  return { ...action, save };
}

export const OPINIONS: Record<Verdict, Opinion> = { good: "keep", bad: "cut" };

/** Rate some purchases, and offer to say the same about the rest of the shop. */
export async function rate(
  picked: Omit<Schemas["VerdictUpdate"], "verdict" | "except_ids"> & { except_ids?: string[] },
  verdict: Verdict | null,
  name?: string,
): Promise<Notice> {
  const { updated, merchant, others } = await api<Schemas["VerdictUpdated"]>(
    "/transactions/verdict",
    "POST",
    { ...picked, verdict },
  );
  const what = name && updated === 1 ? name : plural(updated, "purchase");
  if (!verdict) return { text: `${what} ${updated === 1 ? "is" : "are"} not rated any more.` };
  const word = verdict === "good" ? "worth it" : updated === 1 ? "a regret" : "regrets";
  const cheer = verdict === "good" ? "Enjoy it!" : "Good to know. Now we can spot the pattern.";
  return {
    text: `${what}: ${word}. ${cheer}`,
    action:
      merchant && others > 0
        ? {
            label: `Say the same about the whole shop, ${others} more`,
            run: async () => {
              await api("/worth-it/opinions", "PUT", { merchant, opinion: OPINIONS[verdict] });
              return {
                text: `The whole shop is ${verdict === "good" ? "worth it" : "a regret"} now, new purchases too.`,
              };
            },
          }
        : undefined,
  };
}

/** Two thumbs. Press the one that is on to take it back. */
export function Thumbs({
  side,
  about,
  busy = false,
  onRate,
}: {
  side?: Side | null;
  /** Which purchase or shop, for anyone who cannot see the row. */
  about: string;
  busy?: boolean;
  onRate: (verdict: Verdict | null) => unknown;
}) {
  return (
    <span className="flex shrink-0">
      {(["good", "bad"] as const).map((verdict) => {
        const on = side === verdict;
        const colour = verdict === "good" ? "bg-go-pale text-go" : "bg-stop-pale text-stop";
        return (
          <button
            key={verdict}
            type="button"
            aria-label={`${verdict === "good" ? "Worth it" : "Regret"}: ${about}`}
            title={verdict === "good" ? "Worth it" : "Regret"}
            aria-pressed={on}
            disabled={busy}
            onClick={() => onRate(on ? null : verdict)}
            className="group flex size-11 items-center justify-center"
          >
            <span
              className={`flex size-9 items-center justify-center rounded-full transition-[background-color,color,transform] duration-150 ease-glide group-active:scale-90 ${
                on ? colour : "text-ink-soft group-hover:bg-well group-hover:text-ink"
              }`}
            >
              <Icon name={verdict} className="size-[1.15rem]" />
            </span>
          </button>
        );
      })}
    </span>
  );
}

/** One bar for everything spent, cut into good, bad and the rest. The words are beside it. */
export function SidesBar({
  sides,
  top,
  className = "h-4",
}: {
  sides: Sides;
  /** The amount a full bar stands for. Its own total if left out. */
  top?: number;
  className?: string;
}) {
  const total = SIDES.reduce((sum, { side }) => sum + centsOn(sides, side), 0);
  return (
    <span aria-hidden className={`block overflow-hidden rounded-full bg-well ${className}`}>
      <span
        className="flex h-full animate-grow gap-0.5"
        style={{ width: `${Math.min((total / Math.max(top ?? total, 1)) * 100, 100)}%` }}
      >
        {SIDES.map(({ side, bar }) => {
          const cents = centsOn(sides, side);
          return (
            cents > 0 && (
              <span key={side} className={`min-w-1 ${bar}`} style={{ flexGrow: cents }} />
            )
          );
        })}
      </span>
    </span>
  );
}

export function SidesLegend({ sides, className = "" }: { sides: Sides; className?: string }) {
  return (
    <ul className={`flex flex-wrap gap-x-5 gap-y-1 text-sm ${className}`}>
      {SIDES.map(({ side, label, bar }) => {
        const cents = centsOn(sides, side);
        return (
          cents > 0 && (
            <li key={side} className="flex items-center gap-2">
              <span aria-hidden className={`size-3 rounded-full ${bar}`} />
              <span className="text-ink-soft">{label}</span>
              <span className={`figure font-bold ${side === "bad" ? "text-stop" : ""}`}>
                {money(cents, { round: true })}
              </span>
            </li>
          )
        );
      })}
    </ul>
  );
}

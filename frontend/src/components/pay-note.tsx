"use client";

import Link from "next/link";
import { useState } from "react";
import { api, type Schemas } from "@/lib/api";
import { money, readable, shortDate } from "@/lib/format";
import { useAction, useApi } from "@/lib/hooks";
import { FREQUENCY_LABELS, ProfileForm } from "./profile-form";
import { Button } from "./ui/button";
import { ErrorNote, SuccessNote } from "./ui/feedback";

type Source = Schemas["PaySourceRead"];
type Offer = Schemas["PayOffer"];

export function usePay() {
  return useApi<Schemas["PayRead"]>("/pay");
}

/** "$1,720 every two weeks", or "about $1,720" when it differs from one payday to the next. */
export function payText({ amount_cents: cents, varies, frequency }: Source): string {
  const amount = money(cents, { round: varies || cents % 100 === 0 });
  const often = frequency ? ` ${FREQUENCY_LABELS[frequency].toLowerCase()}` : "";
  return `${varies ? "about " : ""}${amount}${often}`;
}

/** Fills in pay we found. Someone with a paycheque is not between jobs any more. */
export function acceptPay(offer: Offer, profile: Schemas["ProfileRead"]) {
  const changes: Schemas["ProfileUpdate"] = {
    pay_cents: offer.amount_cents,
    pay_frequency: offer.frequency,
    next_pay_date: offer.next_payday,
  };
  if (profile.work_status === "between_jobs") changes.work_status = null;
  return api("/profile", "PATCH", changes);
}

function Question({ offer, profile }: { offer: Offer; profile: Schemas["ProfileRead"] }) {
  const who = offer.name ? readable(offer.name) : "your work";
  const pay = <strong className="figure">{payText(offer)}</strong>;
  if (profile.monthly_income_cents === 0) {
    return (
      <>
        Looks like {who} is paying you {pay}, next on {shortDate(offer.next_payday)}. Good for you!
      </>
    );
  }
  if (profile.pay_cents !== null) {
    return (
      <>
        You told us {money(profile.pay_cents)}
        {profile.pay_frequency && ` ${FREQUENCY_LABELS[profile.pay_frequency].toLowerCase()}`}, and{" "}
        {who} now pays you {pay}, next on {shortDate(offer.next_payday)}. Use the new one?
      </>
    );
  }
  return (
    <>
      Looks like {who} pays you {pay}, next on {shortDate(offer.next_payday)}.
    </>
  );
}

function title({ monthly_income_cents: income, pay_cents: pay }: Schemas["ProfileRead"]): string {
  if (income === 0) return "Did something new come along?";
  return pay === null ? "Is this your pay?" : "Did your pay change?";
}

const DONE = {
  used: "Payday is on the calendar. Your budget and plans use it from here on.",
  declined: "No problem, we'll leave it. You can add your pay any time",
};

/** Offers to fill in the pay we recognized. Nothing is saved until the person presses a button. */
export function PayNote() {
  const pay = usePay().data;
  const profile = useApi<Schemas["ProfileRead"]>("/profile").data;
  const { run, busy, error } = useAction();
  const [editing, setEditing] = useState<Offer>();
  const [done, setDone] = useState<keyof typeof DONE>();

  if (done) {
    return (
      <div className="mb-4">
        <SuccessNote>
          {DONE[done]}
          {done === "declined" && (
            <>
              {" "}
              in{" "}
              <Link href="/settings" className="underline underline-offset-4">
                Settings
              </Link>
              .
            </>
          )}
        </SuccessNote>
      </div>
    );
  }
  // Held while the form is open, because saving makes the offer go away.
  const offer = editing ?? pay?.offer;
  if (!offer || !profile) return null;
  const others = (pay?.sources ?? []).filter(({ name }) => name !== offer.name);

  /** Says so before the numbers refresh, so the note never blinks away in between. */
  const finish = (how: keyof typeof DONE, change: () => Promise<unknown>) =>
    run(async () => {
      await change();
      setDone(how);
    });

  return (
    <section
      aria-labelledby="pay-found"
      className="mb-4 animate-rise rounded-md bg-tint p-5 sm:px-7 sm:py-6"
    >
      <h2 id="pay-found" className="card-title">
        {editing ? "Make it match your pay" : title(profile)}
      </h2>
      {editing ? (
        <div className="mt-4 max-w-3xl">
          <ProfileForm
            profile={{
              ...profile,
              monthly_income_cents: null,
              pay_cents: editing.amount_cents,
              pay_frequency: editing.frequency,
              next_pay_date: editing.next_payday,
            }}
            parts={["pay", "payday"]}
            submitLabel="Save my pay"
            canSayNoPay={false}
            onSaved={() => setDone("used")}
          />
          <Button look="quiet" className="mt-2 px-0!" onClick={() => setEditing(undefined)}>
            Back
          </Button>
        </div>
      ) : (
        <>
          <p className="mt-2 max-w-prose text-lg">
            <Question offer={offer} profile={profile} />
          </p>
          {others.length > 0 && (
            <p className="mt-2 max-w-prose">
              We also see pay from{" "}
              {others.map(({ name }) => (name ? readable(name) : "somewhere else")).join(", ")}. We
              plan with one pay for now. If they come on the same days, press Change it and type the
              total.
            </p>
          )}
          {error && (
            <div className="mt-4">
              <ErrorNote>{error}</ErrorNote>
            </div>
          )}
          <div className="mt-4 flex flex-wrap gap-3">
            <Button busy={busy} onClick={() => finish("used", () => acceptPay(offer, profile))}>
              Use it
            </Button>
            <Button
              look="secondary"
              className="bg-surface!"
              disabled={busy}
              onClick={() => setEditing(offer)}
            >
              Change it
            </Button>
            <Button
              look="quiet"
              className="px-1!"
              disabled={busy}
              onClick={() =>
                finish("declined", () =>
                  api("/pay/decline", "POST", {
                    amount_cents: offer.amount_cents,
                    name: offer.name,
                  }),
                )
              }
            >
              Not now
            </Button>
          </div>
        </>
      )}
    </section>
  );
}

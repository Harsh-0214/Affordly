"use client";

import { useState } from "react";
import type { Schemas } from "@/lib/api";
import { readable, shortDate } from "@/lib/format";
import { useAction, useApi } from "@/lib/hooks";
import { acceptPay, payText, usePay } from "../pay-note";
import { ProfileForm } from "../profile-form";
import { Button } from "../ui/button";
import { ErrorNote, LoadFailed, SuccessNote } from "../ui/feedback";
import { Panel } from "../ui/page";

type Profile = Schemas["ProfileRead"];
type Source = Schemas["PaySourceRead"];

function Found({ source, profile }: { source: Source; profile: Profile }) {
  const { run, busy, error } = useAction();
  const { frequency, next_payday: next } = source;
  // A job that ended has no next payday, whatever its rhythm was.
  const isOver = profile.work_status === "between_jobs";
  const isUsed = profile.pay_cents === source.amount_cents && profile.pay_frequency === frequency;
  const name = source.name ? readable(source.name) : "Your work";
  return (
    <li className="flex flex-wrap items-center justify-between gap-x-4 gap-y-2 py-3">
      <p>
        <span className="block font-semibold break-words">{name}</span>
        <span className="text-sm text-ink-soft">
          {payText(source)}
          {next && !isOver
            ? `, next on ${shortDate(next)}`
            : `, last on ${shortDate(source.last_payday)}`}
        </span>
      </p>
      {isUsed && <span className="text-sm font-semibold text-go">In use</span>}
      {!isUsed && frequency && next && (
        <Button
          look="secondary"
          busy={busy}
          aria-label={`Use the pay from ${name}`}
          onClick={() => run(() => acceptPay({ ...source, frequency, next_payday: next }, profile))}
        >
          Use this
        </Button>
      )}
      {error && <ErrorNote>{error}</ErrorNote>}
    </li>
  );
}

/** What the person does for work, and what it pays. */
export function WorkAndPay() {
  const { data: profile, error, mutate } = useApi<Profile>("/profile");
  const sources = usePay().data?.sources ?? [];
  const [saved, setSaved] = useState(false);
  if (error) {
    return (
      <Panel title="Work and pay">
        <LoadFailed error={error} retry={() => mutate()} />
      </Panel>
    );
  }
  if (!profile) return null;
  return (
    <Panel title="Work and pay">
      <div onChange={() => setSaved(false)}>
        <ProfileForm
          // Pay picked from the list below shows up in the form too.
          key={[profile.pay_cents, profile.pay_frequency, profile.next_pay_date].join()}
          profile={profile}
          parts={["work", "pay", "payday"]}
          submitLabel="Save work and pay"
          onSaved={() => setSaved(true)}
        />
      </div>
      {saved && (
        <div className="mt-5">
          <SuccessNote>Saved. Your budget and plans are up to date.</SuccessNote>
        </div>
      )}
      {sources.length > 0 && (
        <section aria-labelledby="pay-seen" className="mt-7 border-t border-line pt-5">
          <h3 id="pay-seen" className="text-base">
            What we see in your statements
          </h3>
          <ul className="divide-y divide-line">
            {sources.map((source) => (
              <Found key={source.name} source={source} profile={profile} />
            ))}
          </ul>
          <p className="mt-2 text-sm text-ink-soft">
            Is one of these not pay? Change its category in Transactions, and we&apos;ll remember.
          </p>
        </section>
      )}
    </Panel>
  );
}

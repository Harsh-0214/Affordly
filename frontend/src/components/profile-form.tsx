"use client";

import { type FormEvent, useState } from "react";
import { api, type Schemas } from "@/lib/api";
import { moneyInputValue, parseMoney } from "@/lib/format";
import { useAction } from "@/lib/hooks";
import { Button } from "./ui/button";
import { ErrorNote } from "./ui/feedback";
import { CheckField, MoneyField, SelectField, TextField } from "./ui/field";

type Profile = Schemas["ProfileRead"];
type Part = "work" | "pay" | "payday" | "cash" | "cushion";

export const FREQUENCY_LABELS: Record<Schemas["PayFrequency"], string> = {
  weekly: "Every week",
  biweekly: "Every two weeks",
  semimonthly: "Twice a month",
  monthly: "Once a month",
};

type WorkStatus = Schemas["WorkStatus"];

/** Each kind of work, with something friendly to say about it. */
const WORK: Record<WorkStatus, { label: string; note: string }> = {
  full_time: { label: "Working full time", note: "Nice. We'll plan around your paydays." },
  part_time: { label: "Working part time", note: "Every shift counts here." },
  casual: {
    label: "Casual or shift work",
    note: "Shifts come and go, so put in what a quieter payday looks like. A low guess is a safe guess.",
  },
  self_employed: {
    label: "Working for myself",
    note: "No two months are the same, boss. Put in what you pay yourself in a usual month.",
  },
  student: {
    label: "Studying",
    note: "Got a job, a grant or some help from home? If it comes regularly, it counts.",
  },
  on_leave: {
    label: "On leave",
    note: "Take the time you need. Put in whatever you get while you're off, if anything.",
  },
  between_jobs: {
    label: "Between jobs",
    note: "No regular pay right now? That's okay. We'll plan with what you have.",
  },
  retired: { label: "Retired", note: "Your pension counts as pay here. You earned it." },
};

const MONEY_ERROR = "Enter an amount such as 1,250 or 1250.50.";

export function ProfileForm({
  profile,
  parts,
  submitLabel,
  canSayNoPay = true,
  onSaved,
}: {
  profile: Profile;
  parts: Part[];
  submitLabel: string;
  /** Forms that ask for pay take "I'm between jobs" for an answer, unless we just saw a payday. */
  canSayNoPay?: boolean;
  onSaved?: () => void;
}) {
  const { run, busy, error } = useAction();
  const [problems, setProblems] = useState<Record<string, string>>({});
  const asksWork = parts.includes("work");
  const [status, setStatus] = useState<WorkStatus | "">(profile.work_status ?? "");
  const betweenJobs = status === "between_jobs";
  // The forms that only ask for pay need another way to say there is none.
  const [noPay, setNoPay] = useState(profile.monthly_income_cents === 0);
  const asksPay = parts.includes("pay") && (asksWork || !noPay);
  // Someone who just left a job is not paid by it any more.
  const oldPay = asksWork && betweenJobs && profile.work_status !== "between_jobs";

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    const changes: Schemas["ProfileUpdate"] = {};
    const found: Record<string, string> = {};
    for (const name of ["pay_cents", "cash_cents", "cushion_cents"] as const) {
      const text = form.get(name);
      if (text === null) continue;
      if (text === "" && (name === "cushion_cents" || (name === "pay_cents" && asksWork))) {
        changes[name] = null;
        continue;
      }
      const cents = parseMoney(String(text));
      if (cents === null || (name === "pay_cents" && cents === 0)) found[name] = MONEY_ERROR;
      else changes[name] = cents;
    }
    if (asksWork) changes.work_status = status || null;
    if (parts.includes("pay") && !asksPay) {
      changes.work_status = "between_jobs";
      changes.pay_cents = changes.pay_frequency = changes.next_pay_date = null;
    } else {
      if (parts.includes("pay")) {
        changes.pay_frequency =
          changes.pay_cents === null
            ? null
            : (String(form.get("pay_frequency")) as Schemas["PayFrequency"]);
      }
      if (parts.includes("payday"))
        changes.next_pay_date = String(form.get("next_pay_date")) || null;
    }
    setProblems(found);
    if (Object.keys(found).length > 0) return;
    if (await run(() => api("/profile", "PATCH", changes))) onSaved?.();
  }

  return (
    <form onSubmit={submit} className="space-y-5">
      {asksWork && (
        <div>
          <SelectField
            label="What does work look like right now?"
            hint="Totally optional. It helps us plan with you."
            value={status}
            onChange={(event) => setStatus(event.target.value as WorkStatus | "")}
          >
            <option value="">I&apos;d rather not say</option>
            {Object.entries(WORK).map(([value, { label }]) => (
              <option key={value} value={value}>
                {label}
              </option>
            ))}
          </SelectField>
          <div aria-live="polite" className="max-w-prose">
            {status && <p className="mt-3 font-medium">{WORK[status].note}</p>}
            {betweenJobs && (
              <p className="mt-2 text-sm text-ink-soft">
                Stopped work lately? It pays to{" "}
                <a
                  href="https://www.canada.ca/en/services/benefits/ei.html"
                  target="_blank"
                  rel="noreferrer"
                  className="underline underline-offset-4"
                >
                  look into Employment Insurance
                </a>{" "}
                right away. Waiting more than four weeks can cost you some of it.
              </p>
            )}
          </div>
        </div>
      )}
      {parts.includes("pay") && !asksWork && canSayNoPay && (
        <CheckField
          label="I'm between jobs right now"
          hint="That's okay. Tick this and we'll plan with what you have."
          checked={noPay}
          onChange={(event) => setNoPay(event.target.checked)}
        />
      )}
      <div className="grid gap-5 empty:hidden sm:grid-cols-2" key={`${oldPay}`}>
        {asksPay && (
          <>
            <MoneyField
              label={
                !asksWork
                  ? "Your pay each time"
                  : betweenJobs
                    ? "Other money (optional)"
                    : "Your pay each time (optional)"
              }
              name="pay_cents"
              hint={
                asksWork && betweenJobs
                  ? "EI or severance, each time."
                  : "The amount that lands in your account."
              }
              defaultValue={oldPay ? "" : moneyInputValue(profile.pay_cents)}
              error={problems.pay_cents}
              required={!asksWork}
            />
            <SelectField
              label={asksWork && betweenJobs ? "How often it comes" : "How often you are paid"}
              name="pay_frequency"
              hint="Pick the closest match."
              defaultValue={profile.pay_frequency ?? "biweekly"}
            >
              {Object.entries(FREQUENCY_LABELS).map(([value, label]) => (
                <option key={value} value={value}>
                  {label}
                </option>
              ))}
            </SelectField>
          </>
        )}
        {parts.includes("payday") && (asksPay || !parts.includes("pay")) && (
          <TextField
            label={
              !asksWork
                ? "Your next payday"
                : betweenJobs
                  ? "When it comes next (optional)"
                  : "Your next payday (optional)"
            }
            name="next_pay_date"
            type="date"
            min="2000-01-01"
            max="2100-01-01"
            hint="We work out the ones after that."
            defaultValue={oldPay ? "" : (profile.next_pay_date ?? "")}
            required={!asksWork}
          />
        )}
        {parts.includes("cash") && (
          <MoneyField
            label="Money in your bank now"
            name="cash_cents"
            hint="Leave out money you already saved for a goal, and take off what you owe on cards."
            defaultValue={moneyInputValue(profile.cash_cents)}
            error={problems.cash_cents}
            required
          />
        )}
        {parts.includes("cushion") && (
          <MoneyField
            label="Safety cushion (optional)"
            name="cushion_cents"
            hint="Money you never want to dip into. Leave empty to use one month of essentials."
            defaultValue={moneyInputValue(profile.cushion_cents)}
            error={problems.cushion_cents}
          />
        )}
      </div>
      {error && <ErrorNote>{error}</ErrorNote>}
      <Button type="submit" busy={busy}>
        {submitLabel}
      </Button>
    </form>
  );
}

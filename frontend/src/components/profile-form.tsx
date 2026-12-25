"use client";

import { type FormEvent, useState } from "react";
import { api, type Schemas } from "@/lib/api";
import { moneyInputValue, parseMoney } from "@/lib/format";
import { useAction } from "@/lib/hooks";
import { Button } from "./ui/button";
import { ErrorNote } from "./ui/feedback";
import { MoneyField, SelectField, TextField } from "./ui/field";

type Profile = Schemas["ProfileRead"];
type Part = "pay" | "payday" | "cash" | "cushion";

export const FREQUENCY_LABELS: Record<Schemas["PayFrequency"], string> = {
  weekly: "Every week",
  biweekly: "Every two weeks",
  semimonthly: "Twice a month",
  monthly: "Once a month",
};

const MONEY_ERROR = "Enter an amount such as 1,250 or 1250.50.";

export function ProfileForm({
  profile,
  parts,
  submitLabel,
  onSaved,
}: {
  profile: Profile;
  parts: Part[];
  submitLabel: string;
  onSaved?: () => void;
}) {
  const { run, busy, error } = useAction();
  const [problems, setProblems] = useState<Record<string, string>>({});

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    const changes: Schemas["ProfileUpdate"] = {};
    const found: Record<string, string> = {};
    for (const name of ["pay_cents", "cash_cents", "cushion_cents"] as const) {
      const text = form.get(name);
      if (text === null) continue;
      if (name === "cushion_cents" && text === "") {
        changes[name] = null;
        continue;
      }
      const cents = parseMoney(String(text));
      if (cents === null || (name === "pay_cents" && cents === 0)) found[name] = MONEY_ERROR;
      else changes[name] = cents;
    }
    if (parts.includes("pay")) {
      changes.pay_frequency = String(form.get("pay_frequency")) as Schemas["PayFrequency"];
    }
    if (parts.includes("payday")) changes.next_pay_date = String(form.get("next_pay_date"));
    setProblems(found);
    if (Object.keys(found).length > 0) return;
    if (await run(() => api("/profile", "PATCH", changes))) onSaved?.();
  }

  return (
    <form onSubmit={submit} className="space-y-5">
      <div className="grid gap-5 sm:grid-cols-2">
        {parts.includes("pay") && (
          <>
            <MoneyField
              label="Your pay each time"
              name="pay_cents"
              hint="The amount that lands in your account."
              defaultValue={moneyInputValue(profile.pay_cents)}
              error={problems.pay_cents}
              required
            />
            <SelectField
              label="How often you are paid"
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
        {parts.includes("payday") && (
          <TextField
            label="Your next payday"
            name="next_pay_date"
            type="date"
            min="2000-01-01"
            max="2100-01-01"
            hint="We work out the ones after that."
            defaultValue={profile.next_pay_date ?? ""}
            required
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

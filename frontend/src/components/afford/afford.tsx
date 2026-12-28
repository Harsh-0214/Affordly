"use client";

import Link from "next/link";
import { type FormEvent, useRef, useState } from "react";
import { api, messageFrom, type Schemas } from "@/lib/api";
import { longDate, money, parseMoney } from "@/lib/format";
import { useAction, useApi } from "@/lib/hooks";
import { ProfileForm } from "../profile-form";
import { Button, buttonClass } from "../ui/button";
import { EmptyState, ErrorNote, LoadFailed, Loading } from "../ui/feedback";
import { MoneyField, TextField } from "../ui/field";
import { Disclaimer, PageHeader, Panel } from "../ui/page";
import { WishesPanel } from "../wishes";
import { AnswerPanel } from "./answer";

type Reply = Schemas["NeedsPrice"] | Schemas["NeedsDetails"] | Schemas["AnswerRead"];
type Question = Schemas["Question"];

const PARTS = ["pay", "payday", "cash", "cushion"] as const;

export function Afford() {
  const profile = useApi<Schemas["ProfileRead"]>("/profile");
  const [question, setQuestion] = useState<Question>();
  const [reply, setReply] = useState<Reply>();
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string>();
  const [priceError, setPriceError] = useState<string>();
  const [editing, setEditing] = useState(false);
  const [saved, setSaved] = useState<string>();
  const later = useAction();
  const form = useRef<HTMLFormElement>(null);

  async function ask(next: Question) {
    setBusy(true);
    setError(undefined);
    setQuestion(next);
    try {
      const result = await api<Reply>("/affordability", "POST", next);
      setReply(result);
      if (result.status === "needs_price") askForPrice("How much does it cost? We never guess.");
    } catch (caught) {
      setReply(undefined);
      setError(messageFrom(caught));
    } finally {
      setBusy(false);
    }
  }

  function askForPrice(message: string) {
    setPriceError(message);
    form.current?.querySelector<HTMLInputElement>("[name=price]")?.focus();
  }

  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const data = new FormData(event.currentTarget);
    const price = String(data.get("price"));
    const cents = price ? parseMoney(price) : null;
    if (price && !cents) {
      askForPrice("Enter a price such as 900 or 1,249.99.");
      return;
    }
    setPriceError(undefined);
    setSaved(undefined);
    setEditing(false);
    void ask({ item: String(data.get("item")), price_cents: cents });
  }

  async function sleepOnIt() {
    if (!form.current) return;
    const item = form.current.querySelector<HTMLInputElement>("[name=item]");
    if (!item?.reportValidity()) return;
    const cents = parseMoney(String(new FormData(form.current).get("price")));
    if (!cents) return askForPrice("Enter a price such as 900 or 1,249.99.");
    setPriceError(undefined);
    const wish = { name: item.value, price_cents: cents };
    if (await later.run(() => api("/wishes", "POST", wish))) {
      setSaved(`${item.value.trim()} is on your list. We'll ask again when the rush has worn off.`);
      setReply(undefined);
      form.current?.reset();
    }
  }

  if (profile.error) return <LoadFailed error={profile.error} retry={() => profile.mutate()} />;
  if (!profile.data) return <Loading what="this page" />;

  const missing = reply?.status === "needs_details" ? reply.missing : [];
  const needsSpending = missing.includes("spending");
  const accountsCash = profile.data.accounts_cash_cents;
  const parts = editing
    ? PARTS.filter((part) => part !== "cash" || accountsCash === null)
    : PARTS.filter((part) => missing.some((name) => name === part));
  const balance = accountsCash ?? profile.data.cash_cents;
  const hasDetails =
    balance !== null &&
    (profile.data.next_pay_date !== null || profile.data.monthly_income_cents === 0);

  return (
    <div>
      <PageHeader title="Can I afford this?">
        <p>Tell us what it is and what it costs. You get a straight answer and the reason.</p>
      </PageHeader>

      <form
        ref={form}
        onSubmit={submit}
        className="on-night animate-rise rounded-md bg-linear-to-br from-night to-night-soft p-6 text-white sm:p-8"
      >
        <div className="grid items-start gap-4 sm:grid-cols-[1.6fr_1fr]">
          <TextField
            label="What do you want to buy?"
            name="item"
            maxLength={60}
            placeholder="A new bike"
            autoComplete="off"
            required
          />
          <MoneyField label="Price" name="price" error={priceError} />
        </div>
        <div className="mt-5 flex flex-wrap gap-3">
          <Button type="submit" busy={busy} className="w-full sm:w-auto">
            {busy ? "Working it out" : "Can I afford it?"}
          </Button>
          <Button
            look="secondary"
            busy={later.busy}
            className="w-full sm:w-auto"
            onClick={sleepOnIt}
          >
            Sleep on it
          </Button>
        </div>
        <p className="mt-4 text-sm">
          Not sure? Sleep on it. We hold on to it for a few nights, more for bigger things, then ask
          if you still want it.
        </p>
      </form>

      <div aria-live="polite" className="mt-6 space-y-6">
        {(error ?? later.error) && <ErrorNote>{error ?? later.error}</ErrorNote>}
        {saved && !reply && <p className="rounded-md bg-tint px-5 py-4 sm:px-7">{saved}</p>}
        {needsSpending && (
          <EmptyState
            title="First we need to see your spending"
            action={
              <Link href="/import" className={buttonClass()}>
                Import statements
              </Link>
            }
          >
            <p>One bank statement is enough to start. Then come back and ask again.</p>
          </EmptyState>
        )}
        {(editing || (!needsSpending && parts.length > 0)) && (
          <Panel title={editing ? "Update your numbers" : "A few details to answer this"}>
            {parts.includes("cash") && (
              <p className="mb-5 text-ink-soft">
                Have more than one account, or a card to pay off?{" "}
                <Link href="/accounts" className="font-bold text-ink underline underline-offset-4">
                  Add your accounts
                </Link>{" "}
                and we will use those.
              </p>
            )}
            <ProfileForm
              key={parts.join()}
              profile={profile.data}
              parts={editing || !parts.includes("cash") ? [...parts] : [...parts, "cushion"]}
              submitLabel={question ? "Save and get my answer" : "Save"}
              onSaved={() => {
                setEditing(false);
                if (question) void ask(question);
              }}
            />
          </Panel>
        )}
        {reply?.status === "answered" && !editing && <AnswerPanel answer={reply} />}
      </div>

      {hasDetails && !editing && (
        <p className="mt-6">
          {accountsCash === null ? (
            <>
              We are using a bank balance of <strong className="figure">{money(balance)}</strong>
              {profile.data.cash_updated_on && ` from ${longDate(profile.data.cash_updated_on)}`}
            </>
          ) : (
            <>
              We are using <strong className="figure">{money(balance)}</strong> from{" "}
              <Link href="/accounts" className="font-bold underline underline-offset-4">
                your accounts
              </Link>
              , after card debt
            </>
          )}
          .{" "}
          <button
            type="button"
            className="min-h-11 font-bold underline underline-offset-4"
            onClick={() => setEditing(true)}
          >
            Update my numbers
          </button>
        </p>
      )}
      <WishesPanel />
      <Disclaimer />
    </div>
  );
}

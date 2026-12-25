"use client";

import { useRouter } from "next/navigation";
import { type FormEvent, useState } from "react";
import { useSWRConfig } from "swr";
import { api, ApiError, messageFrom, type Schemas } from "@/lib/api";
import { plural } from "@/lib/format";
import { useAction, useApi, useForget } from "@/lib/hooks";
import { setTheme, type ThemeChoice, useThemeChoice } from "@/lib/theme";
import { Button, buttonClass } from "./ui/button";
import { ErrorNote, LoadFailed, Loading, SuccessNote } from "./ui/feedback";
import { CheckField, SelectField, TextField } from "./ui/field";
import { PageHeader, Panel } from "./ui/page";

type Me = Schemas["Me"];

/** Shows the new choice at once, and puts the old one back if saving fails. */
function useSetting(me: Me) {
  const { mutate } = useSWRConfig();
  const [error, setError] = useState<string>();

  async function save(change: Schemas["MeUpdate"]) {
    setError(undefined);
    try {
      await mutate("/me", api<Me>("/me", "PATCH", change), {
        optimisticData: { ...me, ...change },
        rollbackOnError: true,
        revalidate: false,
      });
    } catch (caught) {
      setError(messageFrom(caught));
    }
  }
  return { save, error };
}

function Appearance() {
  const choice = useThemeChoice();
  return (
    <Panel title="Appearance">
      <SelectField
        label="Colours"
        hint="Saved on this device."
        value={choice}
        onChange={(event) => setTheme(event.target.value as ThemeChoice)}
      >
        <option value="system">Match my device</option>
        <option value="light">Light</option>
        <option value="dark">Dark</option>
      </SelectField>
    </Panel>
  );
}

function TimeZone({ me }: { me: Me }) {
  const { save, error } = useSetting(me);
  const zones = new Set([
    me.time_zone,
    ...Intl.supportedValuesOf("timeZone").filter((zone) => zone.startsWith("America/")),
  ]);
  return (
    <Panel title="Time zone">
      <SelectField
        label="Your time zone"
        hint="We use this to work out what day it is for you."
        value={me.time_zone}
        onChange={(event) => save({ time_zone: event.target.value })}
      >
        {[...zones].sort().map((zone) => (
          <option key={zone} value={zone}>
            {zone.replace("America/", "").replaceAll("_", " ")}
          </option>
        ))}
      </SelectField>
      {error && <ErrorNote>{error}</ErrorNote>}
    </Panel>
  );
}

function AiHelper({ me }: { me: Me }) {
  const { save, error } = useSetting(me);
  return (
    <Panel title="AI helper">
      {me.ai_available ? (
        <CheckField
          label="Use the AI helper"
          checked={me.ai_enabled}
          onChange={(event) => save({ ai_enabled: event.target.checked })}
        />
      ) : (
        <p>
          The AI helper is not set up on this server. Nothing is missing: every answer and figure
          works without it.
        </p>
      )}
      {error && <ErrorNote>{error}</ErrorNote>}
      <div className="mt-4 max-w-prose space-y-2 text-sm text-ink-soft">
        <p>
          It can reword an explanation and suggest categories for shops we do not know. It never
          does the math.
        </p>
        <p>
          When you press one of its buttons, we send Anthropic the figures behind that one answer,
          or the names of shops we could not sort. We never send your email, account names, goal
          names, item names or whole statements.
        </p>
      </div>
    </Panel>
  );
}

function Password() {
  const { run, busy } = useAction();
  const [error, setError] = useState<ApiError | Error>();
  const [saved, setSaved] = useState(false);
  const fields = error instanceof ApiError ? error.fields : {};

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = event.currentTarget;
    setError(undefined);
    setSaved(false);
    const ok = await run(() =>
      api("/me/password", "POST", Object.fromEntries(new FormData(form))).catch((caught) => {
        setError(caught);
        throw caught;
      }),
    );
    if (ok) {
      form.reset();
      setSaved(true);
    }
  }

  return (
    <Panel title="Password">
      <form onSubmit={submit} className="space-y-5">
        <TextField
          label="Current password"
          name="current_password"
          type="password"
          autoComplete="current-password"
          error={fields.current_password}
          required
        />
        <TextField
          label="New password"
          name="new_password"
          type="password"
          autoComplete="new-password"
          hint="At least 10 characters."
          minLength={10}
          maxLength={128}
          error={fields.new_password}
          required
        />
        {error && Object.keys(fields).length === 0 && <ErrorNote>{messageFrom(error)}</ErrorNote>}
        {saved && <SuccessNote>Password changed. Other devices are signed out.</SuccessNote>}
        <Button type="submit" busy={busy}>
          Change password
        </Button>
      </form>
    </Panel>
  );
}

function YourData() {
  return (
    <Panel title="Your data">
      <ul className="mb-5 max-w-prose list-disc space-y-1.5 pl-5">
        <li>We read each statement once, keep the transactions, and never keep the file.</li>
        <li>Long numbers such as card and account numbers are hidden before we save anything.</li>
        <li>We do not sell your data, and we use no trackers.</li>
      </ul>
      <div className="flex flex-wrap gap-3">
        <a href="/api/me/export/transactions" download className={buttonClass("secondary")}>
          Download transactions (CSV)
        </a>
        <a href="/api/me/export" download className={buttonClass("secondary")}>
          Download everything (JSON)
        </a>
      </div>
    </Panel>
  );
}

function BankAccount({ account }: { account: Schemas["AccountRead"] }) {
  const { run, busy, error } = useAction();
  const [asking, setAsking] = useState(false);
  const count = plural(account.transaction_count, "transaction");
  return (
    <li className="py-3">
      <div className="flex items-center justify-between gap-x-4">
        <p className="min-w-0">
          <span className="font-bold break-words">{account.name}</span>{" "}
          <span className="text-ink-soft">{count}</span>
        </p>
        {!asking && (
          <Button
            look="quiet"
            aria-label={`Remove ${account.name}`}
            onClick={() => setAsking(true)}
          >
            Remove
          </Button>
        )}
      </div>
      {asking && (
        <div role="group" aria-label={`Remove ${account.name}`} className="mt-2 space-y-3">
          <p>Remove this account and its {count}? You can import the file again later.</p>
          {error && <ErrorNote>{error}</ErrorNote>}
          <div className="flex flex-wrap gap-3">
            <Button
              look="danger"
              busy={busy}
              autoFocus
              onClick={() => run(() => api(`/accounts/${account.id}`, "DELETE"))}
            >
              Remove account
            </Button>
            <Button look="quiet" onClick={() => setAsking(false)}>
              Keep it
            </Button>
          </div>
        </div>
      )}
    </li>
  );
}

function BankAccounts() {
  const { data: accounts, error, mutate } = useApi<Schemas["AccountRead"][]>("/accounts");
  if (error) return <LoadFailed error={error} retry={() => mutate()} />;
  if (!accounts?.length) return null;
  return (
    <Panel title="Imported accounts">
      <ul className="divide-y divide-line">
        {accounts.map((account) => (
          <BankAccount key={account.id} account={account} />
        ))}
      </ul>
    </Panel>
  );
}

function DeleteAccount({ me }: { me: Me }) {
  const router = useRouter();
  const forget = useForget();
  const [asking, setAsking] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string>();

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setBusy(true);
    setError(undefined);
    try {
      await api("/me/delete", "POST", Object.fromEntries(new FormData(event.currentTarget)));
      await forget();
      router.push("/");
    } catch (caught) {
      setError(messageFrom(caught));
      setBusy(false);
    }
  }

  return (
    <Panel title={me.is_demo ? "Delete this demo" : "Delete your account"}>
      <p className="mb-5 max-w-prose">
        This erases everything right away: transactions, budget, goals and plans. It cannot be
        undone{me.is_demo ? "." : ", so download your data first if you want a copy."}
      </p>
      {asking ? (
        <form onSubmit={submit} className="space-y-5">
          {!me.is_demo && (
            <TextField
              label="Your password"
              name="password"
              type="password"
              autoComplete="current-password"
              required
            />
          )}
          {error && <ErrorNote>{error}</ErrorNote>}
          <div className="flex flex-wrap gap-3">
            <Button type="submit" look="danger" busy={busy}>
              Delete everything
            </Button>
            <Button look="quiet" onClick={() => setAsking(false)}>
              Keep it
            </Button>
          </div>
        </form>
      ) : (
        <Button look="secondary" onClick={() => setAsking(true)}>
          {me.is_demo ? "Delete demo" : "Delete account"}
        </Button>
      )}
    </Panel>
  );
}

export function Settings() {
  const { data: me, error, mutate } = useApi<Me>("/me");
  if (error) return <LoadFailed error={error} retry={() => mutate()} />;
  if (!me) return <Loading what="your settings" />;
  return (
    <div className="max-w-3xl">
      <PageHeader title="Settings">
        <p>{me.email ? `Signed in as ${me.email}` : "You are looking around in the demo."}</p>
      </PageHeader>
      <div className="space-y-6">
        <Appearance />
        <TimeZone me={me} />
        <AiHelper me={me} />
        <BankAccounts />
        <YourData />
        {!me.is_demo && <Password />}
        <DeleteAccount me={me} />
      </div>
    </div>
  );
}

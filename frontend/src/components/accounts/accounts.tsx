"use client";

import { useState } from "react";
import { KIND_LABELS } from "@/lib/accounts";
import { api, type Schemas } from "@/lib/api";
import { longDate, money, plural } from "@/lib/format";
import { useApi } from "@/lib/hooks";
import { Button } from "../ui/button";
import { Confirm } from "../ui/confirm";
import { LoadFailed, Loading } from "../ui/feedback";
import { Disclaimer, PageHeader, Panel } from "../ui/page";
import { Rolling } from "../ui/rolling";
import { AccountForm } from "./account-form";
import { Payments } from "./payments";
import { Row } from "./row";

type Account = Schemas["AccountRead"];
type AccountList = Schemas["AccountList"];

function AccountRow({ account }: { account: Account }) {
  const count = account.transaction_count;
  return (
    <Row
      name={account.name}
      amount={
        account.balance_cents === null ? (
          <span className="text-ink-soft">No balance yet</span>
        ) : (
          <span className="figure font-bold">{money(account.balance_cents)}</span>
        )
      }
      detail={
        <>
          {KIND_LABELS[account.kind].toLowerCase() !== account.name.toLowerCase() && (
            <p>{KIND_LABELS[account.kind]}</p>
          )}
          {account.balance_updated_on && <p>Updated {longDate(account.balance_updated_on)}</p>}
        </>
      }
      editForm={(close, remove) => <AccountForm account={account} close={close} remove={remove} />}
      confirm={(close) => (
        <Confirm
          title={`Remove ${account.name}`}
          confirmLabel="Remove account"
          action={() => api(`/accounts/${account.id}`, "DELETE")}
          close={close}
        >
          {count > 0
            ? `Remove this account and its ${plural(count, "transaction")}? You can import the file again later.`
            : "Remove this account from Affordly? Nothing changes at your bank."}
        </Confirm>
      )}
    />
  );
}

function AccountGroup({
  title,
  total,
  accounts,
}: {
  title: string;
  total: number;
  accounts: Account[];
}) {
  if (accounts.length === 0) return null;
  return (
    <Panel title={title} aside={<p className="figure text-lg font-bold">{money(total)}</p>}>
      <ul className="-my-2 divide-y divide-line">
        {accounts.map((account) => (
          <AccountRow key={account.id} account={account} />
        ))}
      </ul>
    </Panel>
  );
}

function Part({ label, cents, dot }: { label: string; cents: number; dot: string }) {
  return (
    <div className="flex items-center gap-2">
      <span aria-hidden className={`size-3 rounded-full ${dot}`} />
      <dt className="text-ink-soft">{label}</dt>
      <dd className="figure font-bold">{money(cents)}</dd>
    </div>
  );
}

/** The split that decides "Can I afford this?": money to spend, and money left alone. */
function Split({ list }: { list: AccountList }) {
  if (list.owned_cents === 0) return null;
  return (
    <div className="mt-6 max-w-2xl">
      <div
        aria-hidden
        className="flex h-3.5 w-full animate-grow gap-1 overflow-hidden rounded-full"
      >
        <span className="bg-accent" style={{ flexGrow: list.spendable_cents }} />
        <span className="bg-mint-deep" style={{ flexGrow: list.put_away_cents }} />
      </div>
      <dl className="mt-3 flex flex-wrap gap-x-8 gap-y-1">
        <Part label="To spend" cents={list.spendable_cents} dot="bg-accent" />
        <Part label="Put away" cents={list.put_away_cents} dot="bg-mint-deep" />
        {list.owed_cents > 0 && <Part label="Owed" cents={list.owed_cents} dot="bg-stop" />}
      </dl>
    </div>
  );
}

function Header({ list }: { list: AccountList }) {
  if (list.accounts.every((account) => account.balance_cents === null)) {
    return (
      <PageHeader title="Your accounts">
        <p>
          Add what is in your chequing, savings and TFSA, and what you owe on your cards. Type it in
          yourself. We never connect to your bank.
        </p>
      </PageHeader>
    );
  }
  const net = list.net_cents;
  return (
    <header className="mb-8 animate-rise sm:mb-10">
      <h1 className="text-2xl sm:text-3xl">
        <span className="block text-ink-soft">{net < 0 ? "You owe " : "You have "}</span>
        <span className="block text-5xl sm:text-7xl">
          <Rolling text={money(Math.abs(net), { round: true })} />
        </span>
        {net < 0 ? " more than you have" : " after what you owe"}
      </h1>
      <Split list={list} />
    </header>
  );
}

export function Accounts() {
  const { data, error, mutate } = useApi<AccountList>("/accounts");
  const [adding, setAdding] = useState(false);
  if (error) return <LoadFailed error={error} retry={() => mutate()} />;
  if (!data) return <Loading what="your accounts" />;
  return (
    <>
      <Header list={data} />
      <div className="grid items-start gap-6 xl:grid-cols-2">
        <div className="space-y-6">
          <AccountGroup
            title="What you have"
            total={data.owned_cents}
            accounts={data.accounts.filter((account) => !account.is_owed)}
          />
          <AccountGroup
            title="What you owe"
            total={data.owed_cents}
            accounts={data.accounts.filter((account) => account.is_owed)}
          />
          {adding ? (
            <Panel title="New account">
              <AccountForm close={() => setAdding(false)} />
            </Panel>
          ) : (
            <Button onClick={() => setAdding(true)}>
              {data.accounts.length === 0 ? "Add your first account" : "Add an account"}
            </Button>
          )}
        </div>
        <Payments />
      </div>
      <p className="mt-8 max-w-prose text-sm text-ink-soft">
        Balances are what you typed in, so update them now and then. We save for yearly and
        three-month bills in equal monthly parts, and start on a one-time bill a year ahead.
      </p>
      <Disclaimer />
    </>
  );
}

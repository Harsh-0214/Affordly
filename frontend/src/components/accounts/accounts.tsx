"use client";

import { useState } from "react";
import { type GroupId, KIND_LABELS, MONEY_GROUPS, type MoneyGroup } from "@/lib/accounts";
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

const ADD_FIRST: Record<GroupId, string> = {
  everyday: "an everyday account",
  savings: "a savings account",
  owed: "a card or loan",
};

function AccountRow({ account }: { account: Account }) {
  const count = account.transaction_count;
  return (
    <Row
      name={account.name}
      amount={
        account.balance_cents === null ? (
          <span className="text-wait">Add a balance</span>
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

/** One sort of money, always shown, so there is an obvious place for each account. */
function AccountGroup({ group, accounts }: { group: MoneyGroup; accounts: Account[] }) {
  const [adding, setAdding] = useState(false);
  const total = accounts.reduce((sum, account) => sum + (account.balance_cents ?? 0), 0);
  const known = accounts.some((account) => account.balance_cents !== null);
  return (
    <Panel
      title={group.title}
      aside={
        known && (
          <p className="figure text-lg font-bold">
            {money(total)}
            {group.id === "owed" && <span className="font-normal text-ink-soft"> owed</span>}
          </p>
        )
      }
    >
      {accounts.length === 0 ? (
        <p className="text-ink-soft">{group.about}</p>
      ) : (
        <ul className="-my-2 divide-y divide-line">
          {accounts.map((account) => (
            <AccountRow key={account.id} account={account} />
          ))}
        </ul>
      )}
      <div className="mt-4">
        {adding ? (
          <AccountForm kinds={group.kinds} close={() => setAdding(false)} />
        ) : (
          <Button look="secondary" onClick={() => setAdding(true)}>
            {accounts.length === 0 ? `Add ${ADD_FIRST[group.id]}` : group.another}
          </Button>
        )}
      </div>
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
          Type in what each account holds today, and what you owe on your cards. Use plain numbers,
          with no minus signs. We never connect to your bank.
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
  if (error) return <LoadFailed error={error} retry={() => mutate()} />;
  if (!data) return <Loading what="your accounts" />;
  return (
    <>
      <Header list={data} />
      <div className="grid items-start gap-6 xl:grid-cols-2">
        <div className="space-y-6">
          {MONEY_GROUPS.map((group) => (
            <AccountGroup
              key={group.id}
              group={group}
              accounts={data.accounts.filter((account) => group.kinds.includes(account.kind))}
            />
          ))}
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

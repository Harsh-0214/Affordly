"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { type ReactNode, useState } from "react";
import { KIND_LABELS, MONEY_GROUPS } from "@/lib/accounts";
import type { Schemas } from "@/lib/api";
import { useCategories } from "@/lib/categories";
import { longDate, money, nearDate, plural, readable, shortDate } from "@/lib/format";
import { useApi } from "@/lib/hooks";
import { Change, HoldingList, isKnown } from "../investments/holding-list";
import { Button, buttonClass } from "../ui/button";
import { Dialog } from "../ui/dialog";
import { EmptyState, LoadFailed, Loading } from "../ui/feedback";
import { CategoryIcon, Icon } from "../ui/icon";
import { Disclaimer, Panel } from "../ui/page";
import { AccountForm } from "./account-form";
import { BalanceChart } from "./balance-chart";
import { MonthTable } from "./month-table";
import { KnownBalances } from "./known-balances";
import { Payoff } from "./payoff";
import { RemoveAccount } from "./remove-account";
import { TrendText } from "./trend";
import { balanceWords } from "./words";

type Account = Schemas["AccountDetailRead"];

const INVESTMENTS = ["tfsa", "fhsa", "rrsp", "investment"];
const LATEST = 10;

function BackLink() {
  return (
    <Link
      href="/accounts"
      className="mb-4 inline-flex min-h-11 items-center gap-1.5 font-semibold text-ink-soft transition-colors hover:text-ink"
    >
      <Icon name="left" />
      All accounts
    </Link>
  );
}

function Header({ account, onEdit }: { account: Account; onEdit: () => void }) {
  const { balance_cents: cents, balance_updated_on: updated, progress, history } = account;
  const latest = history.lines.at(-1)?.at(-1);
  // Transactions that are newer than the balance have moved it on since.
  const movedOn = latest && updated && latest.day > updated && latest.cents !== cents;
  return (
    <header className="mb-7 flex animate-rise flex-wrap items-end justify-between gap-x-8 gap-y-5">
      <div className="min-w-0">
        <h1 className="text-3xl break-words sm:text-4xl">{account.name}</h1>
        {cents !== null && (
          <p className="mt-3">
            <span className="display figure text-5xl sm:text-7xl">{money(cents)}</span>
            {account.is_owed && <span className="ml-2 text-xl text-ink-soft">owed</span>}
          </p>
        )}
        {progress && (
          <p className="mt-3 text-lg">
            <TrendText progress={progress} owed={account.is_owed} />
          </p>
        )}
        <p className="mt-1 text-ink-soft">
          {KIND_LABELS[account.kind].toLowerCase() !== account.name.toLowerCase() &&
            `${KIND_LABELS[account.kind]}. `}
          {updated && `Updated ${longDate(updated)}.`}
        </p>
        {movedOn && (
          <p className="mt-1 max-w-prose text-ink-soft">
            Your transactions carry on to {nearDate(latest.day)}, which would make it{" "}
            <strong className="figure text-ink">
              {balanceWords(latest.cents, account.is_owed)}
            </strong>
            .{latest.cents >= 0 && " If your bank agrees, press Edit and save that."}
          </p>
        )}
      </div>
      <Button look="secondary" aria-label={`Edit ${account.name}`} onClick={onEdit}>
        Edit
      </Button>
    </header>
  );
}

const IMPORT = (
  <Link href="/import" className={buttonClass("secondary")}>
    Import a statement
  </Link>
);

/** Why there is no line, or not all of it, and the one thing that would fix it. */
function Missing({ account, onEdit }: { account: Account; onEdit: () => void }) {
  const { history, last_day: last } = account;
  const update = (words: string) => (
    <Button look="secondary" onClick={onEdit}>
      {words}
    </Button>
  );
  let words: ReactNode;
  let action: ReactNode;
  if (history.reason === "no_balance") {
    words = "Add today's balance and we'll draw this in.";
    action = update("Add a balance");
  } else if (INVESTMENTS.includes(account.kind)) {
    words =
      history.known.length < 2
        ? "One dot so far. Update this account now and then, and you'll see it move."
        : "Investments move on their own, so we only show the days you told us about. Each update adds a dot.";
    action = (
      <Link href="/investments" className={buttonClass("secondary")}>
        Update it
      </Link>
    );
  } else if (history.reason === "no_history") {
    words =
      "We need a few transactions to draw this. Import a statement, or update the balance now and then, and watch it take shape.";
    action = IMPORT;
  } else if (history.reason === "gap") {
    words =
      "There are days missing between your balance and your transactions, so we can't join them up yet. Today's balance or the statement in between will do it.";
    action = (
      <>
        {update("Update the balance")}
        {IMPORT}
      </>
    );
  } else if (history.reason === "out_of_date" && last) {
    words = `Your balance is newer than your last transaction, from ${nearDate(last)}. Import your latest statement and we'll fill in the rest.`;
    action = IMPORT;
  } else if (account.gaps.length > 0) {
    const holes = account.gaps.map(
      ({ first_day: from, last_day: to }) => `${nearDate(from)} to ${nearDate(to)}`,
    );
    words = `We have nothing from ${holes.join(", or from ")}, so we don't guess. Got that statement? Pop it in.`;
    action = IMPORT;
  } else {
    return null;
  }
  return (
    <div className="flex flex-wrap items-center justify-between gap-x-8 gap-y-4 not-first:mt-6 not-first:border-t not-first:border-line not-first:pt-5">
      <p className="max-w-prose">{words}</p>
      <div className="flex flex-wrap gap-3">{action}</div>
    </div>
  );
}

function Holdings({ account }: { account: Account }) {
  const { holdings } = account;
  const known = holdings.filter(isKnown);
  const cost = known.reduce((sum, holding) => sum + holding.cost_cents, 0);
  const worth = known.reduce((sum, holding) => sum + holding.value_cents, 0);
  return (
    <Panel title="What's in it">
      {known.length > 0 && worth !== cost && (
        <p className="-mt-2 mb-3">
          <Change value={worth} cost={cost} /> on{" "}
          {known.length === holdings.length
            ? "what you paid"
            : "the ones we know the price you paid for"}
          .
        </p>
      )}
      {holdings.length > 0 ? (
        <HoldingList holdings={holdings} />
      ) : (
        <p className="text-ink-soft">
          We don&apos;t know what this account holds yet. A screenshot from your broker is all it
          takes.
        </p>
      )}
      <Link href="/investments" className={buttonClass("secondary", "mt-4")}>
        {holdings.length > 0 ? "Update holdings" : "Add holdings"}
      </Link>
    </Panel>
  );
}

function TopCategories({ account }: { account: Account }) {
  const { label } = useCategories();
  const biggest = account.categories[0]?.cents ?? 0;
  if (biggest === 0) return null;
  return (
    <Panel
      title="Where it goes"
      aside={
        account.first_day && (
          <p className="text-sm text-ink-soft">Since {nearDate(account.first_day)}</p>
        )
      }
    >
      <ul>
        {account.categories.map(({ category, cents }) => (
          <li key={category} className="flex items-center gap-4 py-2">
            <CategoryIcon category={category} />
            <div className="min-w-0 grow">
              <div className="flex items-baseline justify-between gap-4">
                <h3 className="text-base font-semibold tracking-normal break-words">
                  <Link
                    href={`/spending?account=${account.id}&category=${category}`}
                    className="inline-block py-0.5 underline-offset-4 hover:underline"
                  >
                    {label(category)}
                  </Link>
                </h3>
                <span className="figure font-bold">{money(cents, { round: true })}</span>
              </div>
              <div aria-hidden className="mt-1 h-2 overflow-hidden rounded-full bg-well">
                <div
                  className="h-full animate-grow rounded-full bg-chart"
                  style={{ width: `${(cents / biggest) * 100}%` }}
                />
              </div>
            </div>
          </li>
        ))}
      </ul>
    </Panel>
  );
}

function Latest({ account }: { account: Account }) {
  const { label } = useCategories();
  const { data, error, mutate } = useApi<Schemas["TransactionList"]>(
    `/transactions?account_id=${account.id}&limit=${LATEST}`,
  );
  return (
    <Panel title="Latest transactions">
      {error ? (
        <LoadFailed error={error} retry={() => mutate()} />
      ) : !data ? (
        <Loading what="the latest transactions" />
      ) : (
        <ul className="-mt-3 divide-y divide-line">
          {data.items.map((item) => (
            <li key={item.id} className="flex items-center gap-4 py-3">
              <CategoryIcon category={item.category} />
              <div className="min-w-0 grow">
                <p className="font-semibold break-words">{readable(item.description)}</p>
                <p className="text-sm text-ink-soft">
                  {shortDate(item.posted_on)}, {label(item.category)}
                </p>
              </div>
              <p className={`figure shrink-0 font-bold ${item.amount_cents > 0 ? "text-go" : ""}`}>
                {item.amount_cents > 0 && "+"}
                {money(item.amount_cents)}
              </p>
            </li>
          ))}
        </ul>
      )}
      <Link href={`/spending?account=${account.id}`} className={buttonClass("secondary", "mt-4")}>
        {account.transaction_count > LATEST
          ? `See all ${plural(account.transaction_count, "transaction")}`
          : "Open in Transactions"}
      </Link>
    </Panel>
  );
}

export function AccountPage({ id }: { id: string }) {
  const router = useRouter();
  const [open, setOpen] = useState<"edit" | "remove">();
  const [gone, setGone] = useState(false);
  const { data, error, mutate } = useApi<Account>(
    gone ? null : `/accounts/${encodeURIComponent(id)}`,
  );
  const close = () => setOpen(undefined);
  if (gone) return <Loading what="your accounts" />;
  // An address that is not even shaped like one of ours is refused as bad input.
  if (error?.status === 404 || error?.status === 422) {
    return (
      <>
        <h1 className="sr-only">Account</h1>
        <EmptyState
          title="We can't find that account"
          action={
            <Link href="/accounts" className={buttonClass()}>
              See all accounts
            </Link>
          }
        >
          <p>
            It may have been removed, or the link lost a few letters on the way. Your other accounts
            are right where you left them.
          </p>
        </EmptyState>
      </>
    );
  }
  if (error) return <LoadFailed error={error} retry={() => mutate()} />;
  if (!data) return <Loading what="this account" />;

  const group = MONEY_GROUPS.find(({ kinds }) => kinds.includes(data.kind))!;
  const hasRows = data.transaction_count > 0;
  const hasHoldings = INVESTMENTS.includes(data.kind);
  return (
    <>
      <BackLink />
      <Header account={data} onEdit={() => setOpen("edit")} />
      <div className="space-y-6">
        <Panel title={data.is_owed ? "What you owed over time" : "How it's been going"}>
          <BalanceChart history={data.history} owed={data.is_owed} />
          <Missing account={data} onEdit={() => setOpen("edit")} />
          <KnownBalances account={data} />
        </Panel>
        {data.kind === "credit_card" && (data.balance_cents ?? 0) > 0 && (
          <Payoff key={data.balance_cents} account={data} />
        )}
        {(hasRows || hasHoldings) && (
          <div className={`grid items-start gap-6 ${hasRows ? "xl:grid-cols-2" : ""}`}>
            <div className="space-y-6">
              {hasHoldings && <Holdings account={data} />}
              {hasRows && <MonthTable account={data} group={group} />}
              {!hasHoldings && <TopCategories account={data} />}
            </div>
            {hasRows && <Latest account={data} />}
          </div>
        )}
      </div>
      <Disclaimer />
      {open && (
        <Dialog
          title={open === "edit" ? `Edit ${data.name}` : `Remove ${data.name}?`}
          close={close}
        >
          {open === "edit" ? (
            <AccountForm account={data} close={close} remove={() => setOpen("remove")} />
          ) : (
            <RemoveAccount
              account={data}
              close={close}
              onRemoved={() => {
                setGone(true);
                router.replace("/accounts");
              }}
            />
          )}
        </Dialog>
      )}
    </>
  );
}

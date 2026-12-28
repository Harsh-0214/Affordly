"use client";

import { useState } from "react";
import { KIND_LABELS } from "@/lib/accounts";
import type { Schemas } from "@/lib/api";
import { longDate, money, plural } from "@/lib/format";
import { useApi } from "@/lib/hooks";
import { lastDay } from "@/lib/portfolio/day";
import { draftFromHolding } from "@/lib/portfolio/draft";
import { isPicture } from "@/lib/statement-file";
import { BalanceChart } from "../accounts/balance-chart";
import { Button } from "../ui/button";
import { Dialog } from "../ui/dialog";
import { DropZone } from "../ui/drop-zone";
import { ErrorNote, LoadFailed, Loading, SuccessNote } from "../ui/feedback";
import { LearnLink } from "../learn/learn-link";
import { Disclaimer, PageHeader, Panel } from "../ui/page";
import { Icon } from "../ui/icon";
import { shade, ShareBar } from "../ui/shares";
import { Change, Day, HoldingList, isKnown } from "./holding-list";
import { HoldingsEditor } from "./holdings-editor";
import { PictureReview } from "./picture-review";

type Account = Schemas["InvestmentAccount"];
type Holding = Schemas["HoldingRead"];

/** Which prices keep themselves up to date, and which ones only the person can. */
function PriceNote({ holdings }: { holdings: Holding[] }) {
  const { data: me } = useApi<Schemas["Me"]>("/me");
  const followed = holdings.filter(({ listing }) => listing);
  // Without a number of shares, or a price that fits, there is nothing to work it out from.
  const stuck = holdings.filter(
    ({ symbol, listing, quantity }) => symbol !== "CASH" && (listing === "" || quantity === null),
  );
  const names = stuck.map(({ symbol }) => symbol).join(", ");
  if (me?.is_demo) {
    return (
      <p className="mt-3 text-sm text-ink-soft">Demo prices stay put. Yours follow the market.</p>
    );
  }
  return (
    <div className="mt-3 space-y-1.5 text-sm empty:hidden">
      {followed.length > 0 && (
        <p className="flex gap-2 text-ink-soft">
          <Icon name="check" className="mt-0.5 size-4 shrink-0 text-go" />
          <span>
            We keep{" "}
            {followed.length === holdings.length ? (
              "these"
            ) : (
              <>{followed.map(({ listing }) => listing).join(", ")}</>
            )}{" "}
            up to date for you. Bought or sold some? Just change the number of shares.
          </span>
        </p>
      )}
      {stuck.length > 0 && (
        <p className="flex gap-2 text-ink-soft">
          <Icon name="alert" className="mt-0.5 size-4 shrink-0 text-wait" />
          <span>
            We can&apos;t follow {names} yet. Check the symbol, the number of shares and what{" "}
            {stuck.length === 1 ? "it is" : "they are"} worth today, and we&apos;ll take it from
            there.
          </span>
        </p>
      )}
    </div>
  );
}

function AccountPanel({ account, onEdit }: { account: Account; onEdit: () => void }) {
  return (
    <Panel
      title={account.name}
      aside={
        account.balance_cents !== null && (
          <p className="figure text-lg font-bold">{money(account.balance_cents)}</p>
        )
      }
    >
      <p className="-mt-3 mb-3 text-sm text-ink-soft">
        {KIND_LABELS[account.kind] !== account.name && `${KIND_LABELS[account.kind]}. `}
        {account.updated_on && `Updated ${longDate(account.updated_on)}.`}
      </p>
      {account.holdings.length === 0 ? (
        <p className="text-ink-soft">We know the balance, but not what is in it.</p>
      ) : (
        <>
          <HoldingList holdings={account.holdings} />
          <PriceNote holdings={account.holdings} />
        </>
      )}
      <Button
        look="secondary"
        className="mt-3"
        aria-label={`Edit the holdings in ${account.name}`}
        onClick={onEdit}
      >
        {account.holdings.length === 0 ? "Add holdings" : "Edit"}
      </Button>
    </Panel>
  );
}

/** The same fund in two accounts is one line here. */
function Mix({ holdings }: { holdings: Holding[] }) {
  const values = new Map<string, number>();
  for (const { symbol, value_cents: cents } of holdings) {
    values.set(symbol, (values.get(symbol) ?? 0) + cents);
  }
  const all = [...values].toSorted(([, a], [, b]) => b - a);
  const total = all.reduce((sum, [, cents]) => sum + cents, 0);
  const shown = all.slice(0, 7);
  const rest = all.slice(7).reduce((sum, [, cents]) => sum + cents, 0);
  if (rest > 0) shown.push(["Everything else", rest]);
  if (total === 0) return null;
  return (
    <Panel title="How it is spread">
      <ShareBar values={shown.map(([, cents]) => cents)} />
      <ul>
        {shown.map(([symbol, cents], place) => (
          <li key={symbol} className="flex items-center gap-4 py-2">
            <span aria-hidden className={`size-5 shrink-0 rounded-[6px] ${shade(place)}`} />
            <strong className="min-w-0 grow">{symbol}</strong>
            <span className="figure text-ink-soft">{money(cents, { round: true })}</span>
            <strong className="figure w-10 text-right">{Math.round((cents / total) * 100)}%</strong>
          </li>
        ))}
      </ul>
    </Panel>
  );
}

export function InvestmentsPage() {
  const { data, error, mutate } = useApi<Schemas["Investments"]>("/investments");
  if (error) return <LoadFailed error={error} retry={() => mutate()} />;
  if (!data) return <Loading what="your investments" />;
  return <Investments data={data} />;
}

function Investments({ data }: { data: Schemas["Investments"] }) {
  const [pictures, setPictures] = useState<{ id: string; file: File }[]>([]);
  const [editing, setEditing] = useState<Account | "new">();
  const [notice, setNotice] = useState<string>();
  const [problem, setProblem] = useState<string>();
  const { accounts, history } = data;
  const holdings = accounts.flatMap((account) => account.holdings);
  // Someone who has holdings came to see them. This stays put while a picture is being read.
  const [startsEmpty] = useState(holdings.length === 0);
  const move = lastDay(holdings);
  const total = accounts.reduce((sum, account) => sum + (account.balance_cents ?? 0), 0);
  // Cash has no gain, and a holding without a price paid says nothing about one.
  const known = holdings.filter(isKnown);
  const cost = known.reduce((sum, holding) => sum + holding.cost_cents, 0);
  const worth = known.reduce((sum, holding) => sum + holding.value_cents, 0);

  function addFiles(files: File[]) {
    const usable = files.filter(isPicture);
    setNotice(undefined);
    setProblem(
      usable.length < files.length
        ? "Only pictures work here. Add statements under Import files."
        : undefined,
    );
    setPictures((all) => [...all, ...usable.map((file) => ({ id: crypto.randomUUID(), file }))]);
  }

  const adding = (
    <>
      {pictures.map(({ id, file }) => (
        <PictureReview
          key={id}
          file={file}
          onRemove={() => setPictures((all) => all.filter((picture) => picture.id !== id))}
        />
      ))}
      <DropZone
        label="Choose screenshots"
        accept="image/png,image/jpeg,image/webp,.png,.jpg,.jpeg,.webp"
        compact={holdings.length > 0}
        onFiles={addFiles}
      >
        <div>
          <h2 className="text-lg">
            {holdings.length > 0 ? "Update from a screenshot" : "Add a screenshot of your holdings"}
          </h2>
          <p className="mt-1 max-w-prose text-ink-soft">
            Wealthsimple, Questrade or any other broker. Drop, choose or paste it. It is read on
            your device and never sent to us.
          </p>
        </div>
      </DropZone>
    </>
  );

  return (
    <>
      <PageHeader title="Investments">
        {total > 0 ? (
          <>
            <p className="display figure mt-5 text-5xl text-ink sm:text-7xl">{money(total)}</p>
            {move && (
              <p className="mt-2 text-lg font-semibold text-ink">
                <Day move={move} />
              </p>
            )}
            <p className="mt-1">
              in {plural(accounts.length, "account")}
              {known.length > 0 && worth !== cost && (
                <>
                  . <Change value={worth} cost={cost} /> on{" "}
                  {known.length === holdings.length
                    ? "what you paid"
                    : "those we know the price you paid for"}
                </>
              )}
              .
            </p>
          </>
        ) : (
          "What you hold, in one place, from any broker."
        )}
        <LearnLink>What is a TFSA, RRSP or FHSA?</LearnLink>
      </PageHeader>
      <div className="space-y-4">
        {notice && <SuccessNote>{notice}</SuccessNote>}
        {problem && <ErrorNote>{problem}</ErrorNote>}
        {startsEmpty && adding}
        {history.length > 1 && (
          <Panel title="Worth over time">
            <BalanceChart
              history={{ known: [], lines: [history] }}
              what="What your investments were worth, day by day"
            />
            <p className="mt-4 text-sm text-ink-soft">
              This includes money you put in or took out, not only what the market did.
            </p>
          </Panel>
        )}
        {accounts.length > 0 && (
          <div className="grid items-start gap-4 grid-cols-[repeat(auto-fit,minmax(min(100%,27rem),1fr))]">
            {accounts.map((account) => (
              <AccountPanel key={account.id} account={account} onEdit={() => setEditing(account)} />
            ))}
            {holdings.length > 1 && <Mix holdings={holdings} />}
          </div>
        )}
        {!startsEmpty && adding}
        <Button look="quiet" className="px-2!" onClick={() => setEditing("new")}>
          Or type them in
        </Button>
      </div>
      <Disclaimer />
      {editing && (
        <Dialog
          wide
          title={editing === "new" ? "Add holdings" : `Holdings in ${editing.name}`}
          about="Pick USD for US amounts and we will convert them. Use the symbol CASH for money that is not invested."
          close={() => setEditing(undefined)}
        >
          <HoldingsEditor
            accounts={accounts}
            account={editing === "new" ? undefined : editing}
            startWith={editing === "new" ? [] : editing.holdings.map(draftFromHolding)}
            // Someone typing in new ones should not lose the ones already there.
            isPart={editing === "new"}
            onSaved={(name) => {
              setEditing(undefined);
              setNotice(`${name} is up to date.`);
            }}
            close={() => setEditing(undefined)}
          />
        </Dialog>
      )}
    </>
  );
}

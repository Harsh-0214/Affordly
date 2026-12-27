"use client";

import Link from "next/link";
import { useState } from "react";
import type { Schemas } from "@/lib/api";
import { money, monthAndYear, nearDate, plural, readable, shortDate, today } from "@/lib/format";
import { useApi } from "@/lib/hooks";
import { previousMonth, usePeriod } from "@/lib/period";
import { PaymentForm } from "../accounts/payment-form";
import { Button } from "../ui/button";
import { Dialog } from "../ui/dialog";
import { LoadFailed, Loading } from "../ui/feedback";
import { Icon } from "../ui/icon";
import { Disclaimer, PageHeader, Panel } from "../ui/page";
import { ProgressBar } from "../ui/progress";
import { nextMonth, weeksOf } from "./weeks";

type Event = Schemas["EventRead"];
type Calendar = Schemas["CalendarRead"];

const WEEKDAYS = ["Sunday", "Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday"];

function eventName({ kind, name }: Event): string {
  if (kind === "pay") return "Payday";
  return name === name.toUpperCase() ? readable(name) : name;
}

const total = (events: Event[]) => events.reduce((sum, { amount_cents }) => sum + amount_cents, 0);

function Chip({ event }: { event: Event }) {
  const isPay = event.kind === "pay";
  return (
    <li
      className={`rounded-[8px] px-2 py-1 text-sm leading-tight ${
        isPay ? "bg-slab text-on-slab" : event.is_done ? "bg-well text-ink-soft" : "bg-tint"
      }`}
    >
      <span className="line-clamp-2 font-semibold break-words" title={eventName(event)}>
        {eventName(event)}
      </span>
      <span className="figure">{money(event.amount_cents, { round: true })}</span>
      {event.is_done && <span className="sr-only"> done</span>}
    </li>
  );
}

function MonthTable({ month, byDay }: { month: string; byDay: Map<string, Event[]> }) {
  const now = today();
  return (
    <table className="w-full table-fixed border-separate border-spacing-1.5 max-md:hidden">
      <caption className="sr-only">Bills and paydays in {monthAndYear(month)}</caption>
      <thead>
        <tr>
          {WEEKDAYS.map((name) => (
            <th key={name} scope="col" className="pb-1 text-left text-sm font-semibold">
              <span aria-hidden>{name.slice(0, 3)}</span>
              <span className="sr-only">{name}</span>
            </th>
          ))}
        </tr>
      </thead>
      <tbody>
        {weeksOf(month).map((week, row) => (
          <tr key={row}>
            {week.map((day, place) => (
              <td
                key={place}
                {...(day === now && { "aria-current": "date" as const })}
                className={`h-28 rounded-sm p-2 align-top ${
                  !day ? "" : day === now ? "bg-canvas ring-2 ring-accent" : "bg-canvas"
                }`}
              >
                {day && (
                  <>
                    <span
                      className={`figure mb-1.5 block text-sm ${
                        day === now ? "font-bold text-accent" : day < now ? "text-ink-soft" : ""
                      }`}
                    >
                      {Number(day.slice(8))}
                      {day === now && " Today"}
                    </span>
                    <ul className="space-y-1">
                      {byDay.get(day)?.map((event, index) => (
                        <Chip key={index} event={event} />
                      ))}
                    </ul>
                  </>
                )}
              </td>
            ))}
          </tr>
        ))}
      </tbody>
    </table>
  );
}

/** The same month for a phone, where seven columns leave no room for names. */
function DayList({ events }: { events: Event[] }) {
  const ahead = events.filter(({ is_done }) => !is_done);
  const done = events.filter(({ is_done }) => is_done);
  return (
    <div className="md:hidden">
      <DayRows events={ahead} />
      {done.length > 0 && (
        <>
          <h3 className={`mb-1 text-lg ${ahead.length > 0 ? "mt-6" : ""}`}>Already done</h3>
          <DayRows events={done} />
        </>
      )}
    </div>
  );
}

function DayRows({ events }: { events: Event[] }) {
  return (
    <ul className="divide-y divide-line">
      {events.map((event, index) => (
        <li key={index} className="flex items-center gap-3 py-3">
          <span
            aria-hidden
            className={`flex size-10 shrink-0 items-center justify-center rounded-sm ${
              event.kind === "pay" ? "bg-slab text-on-slab" : "bg-tint text-accent"
            }`}
          >
            <Icon name={event.is_done ? "check" : event.kind === "pay" ? "accounts" : "calendar"} />
          </span>
          <span className="min-w-0 grow">
            <span className="block font-semibold break-words">{eventName(event)}</span>
            <span className="text-sm text-ink-soft">{shortDate(event.day)}</span>
          </span>
          <span className={`figure font-bold ${event.kind === "pay" ? "text-go" : ""}`}>
            {event.kind === "pay" && "+"}
            {money(event.amount_cents)}
          </span>
        </li>
      ))}
    </ul>
  );
}

/** What each pay has to cover before the next one comes. */
function Stretches({ calendar }: { calendar: Calendar }) {
  if (calendar.stretches.length === 0) {
    return (
      <Panel title="What each pay covers">
        <p className="text-ink-soft">
          {calendar.knows_pay ? (
            "No payday left to plan for in this month. Have a look at the next one."
          ) : (
            <>
              <Link href="/budget" className="underline underline-offset-4">
                Tell us when you get paid
              </Link>{" "}
              and we will show which bills each pay has to cover.
            </>
          )}
        </p>
      </Panel>
    );
  }
  return (
    <Panel title="What each pay covers">
      <ul className="divide-y divide-line">
        {calendar.stretches.map(({ start, end, pay_cents, bills_cents, left_cents }) => {
          const short = left_cents < 0;
          return (
            <li key={start} className="py-4 first:pt-0 last:pb-0">
              <p className="mb-2 flex flex-wrap items-baseline justify-between gap-x-4">
                <span className="font-semibold">
                  {shortDate(start)} to {shortDate(end)}
                </span>
                <span className={`figure font-bold ${short ? "text-stop" : "text-go"}`}>
                  {money(Math.abs(left_cents), { round: true })} {short ? "short" : "left"}
                </span>
              </p>
              <ProgressBar
                percent={pay_cents > 0 ? Math.min((bills_cents / pay_cents) * 100, 100) : 100}
                tone={short ? "bg-stop" : undefined}
              />
              <p className="mt-1.5 text-sm text-ink-soft">
                {bills_cents === 0
                  ? `No bills against this pay of ${money(pay_cents, { round: true })}.`
                  : `${money(bills_cents, { round: true })} of bills out of ${money(pay_cents, { round: true })}.`}
                {short && " Keep a little back from the pay before."}
              </p>
            </li>
          );
        })}
      </ul>
      <p className="mt-4 text-sm text-ink-soft">
        What is left still has to feed you and get you around, so it isn&apos;t all spare.
      </p>
    </Panel>
  );
}

function Totals({ events }: { events: Event[] }) {
  const bills = events.filter(({ kind }) => kind === "bill");
  const ahead = bills.filter(({ is_done }) => !is_done);
  const next = ahead.find(({ day }) => day >= today());
  return (
    <div className="on-slab mb-4 flex animate-rise flex-wrap items-end justify-between gap-x-12 gap-y-6 rounded-md bg-slab p-5 text-on-slab sm:p-8">
      <p>
        <span className="block text-lg font-semibold">
          {ahead.length === bills.length ? "Bills this month" : "Bills still to come"}
        </span>
        <span className="display mt-2 block pb-[0.09em] text-[clamp(3rem,7vw,6rem)]">
          {money(total(ahead), { round: true })}
        </span>
      </p>
      <p className="max-w-sm text-lg">
        {next ? (
          <>
            Next up: <strong>{eventName(next)}</strong> on {nearDate(next.day)}, for{" "}
            <strong className="figure">{money(next.amount_cents)}</strong>.
          </>
        ) : bills.length > 0 ? (
          "All done for this month. Breathe out!"
        ) : (
          "Nothing here that we know of. Suspiciously peaceful."
        )}
      </p>
    </div>
  );
}

export function BillCalendar() {
  const [asked, pick] = usePeriod();
  const [adding, setAdding] = useState(false);
  const { data, error, mutate } = useApi<Calendar>(
    `/upcoming/calendar${asked ? `?month=${encodeURIComponent(asked)}` : ""}`,
  );
  if (error) return <LoadFailed error={error} retry={() => mutate()} />;
  if (!data) return <Loading what="your bills" />;
  const { month, events } = data;
  const byDay = new Map<string, Event[]>();
  for (const event of events) byDay.set(event.day, [...(byDay.get(event.day) ?? []), event]);
  const paydays = events.filter(({ kind }) => kind === "pay");
  return (
    <>
      <div className="flex flex-wrap items-start justify-between gap-x-6">
        <PageHeader title="Bill calendar">
          What is due, when, and which pay has to cover it. No more surprise Tuesdays.
        </PageHeader>
        <Button className="mb-7" onClick={() => setAdding(true)}>
          <Icon name="plus" />
          Add a payment
        </Button>
      </div>
      <Totals events={events} />
      <div className="grid items-start gap-4 2xl:grid-cols-[minmax(0,1fr)_26rem]">
        <Panel
          title={monthAndYear(month)}
          aside={
            <div className="flex items-center gap-1 self-center">
              <Button
                look="quiet"
                className="px-3!"
                aria-label="Month before"
                onClick={() => pick(previousMonth(month))}
              >
                <Icon name="left" />
              </Button>
              <Button
                look="quiet"
                className="px-3!"
                aria-label="Next month"
                disabled={month >= data.last_month}
                onClick={() => pick(nextMonth(month))}
              >
                <Icon name="right" />
              </Button>
            </div>
          }
        >
          <MonthTable month={month} byDay={byDay} />
          {events.length === 0 ? (
            <p className="text-ink-soft md:mt-3">
              No bills or paydays yet. We spot repeating bills after about three months of
              statements, and you can add the ones you know.
            </p>
          ) : (
            <DayList events={events} />
          )}
          {events.length > 0 && (
            <p className="mt-4 text-sm text-ink-soft">
              {paydays.length > 0 && `${plural(paydays.length, "payday")} this month. `}
              Dates to come are our best guess from past bills, unless you typed them in.
            </p>
          )}
        </Panel>
        <Stretches calendar={data} />
      </div>
      <Disclaimer />
      {adding && (
        <Dialog
          title="Add a payment"
          about="A bill you know is coming, once or again and again."
          close={() => setAdding(false)}
        >
          <PaymentForm close={() => setAdding(false)} />
        </Dialog>
      )}
    </>
  );
}

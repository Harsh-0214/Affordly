import Link from "next/link";
import type { ReactNode } from "react";
import { DemoButton } from "@/components/demo-button";
import { ExampleAnswers } from "@/components/example-answers";
import { ExampleLedger } from "@/components/example-ledger";
import { FilesPicture, PartsPicture, SortPicture } from "@/components/feature-pictures";
import { Logo } from "@/components/logo";
import { ThemeToggle } from "@/components/theme-toggle";
import { buttonClass } from "@/components/ui/button";

const BARS = [52, 66, 48, 74, 61, 88, 57, 70, 64, 80, 59, 96];

function Feature({
  title,
  text,
  look,
  children,
}: {
  title: string;
  text: string;
  look: string;
  children: ReactNode;
}) {
  return (
    <li className={`flex min-w-0 flex-col justify-between gap-8 rounded-md p-6 sm:p-8 ${look}`}>
      <div>
        <h3 className="text-2xl sm:text-3xl">{title}</h3>
        <p className="mt-3 max-w-md opacity-85">{text}</p>
      </div>
      {children}
    </li>
  );
}

export default function LandingPage() {
  return (
    <div className="p-2 sm:p-3">
      <div className="on-slab rounded-md bg-slab text-on-slab">
        <header className="mx-auto flex max-w-7xl items-center justify-between px-4 py-4 sm:px-8">
          <Logo />
          <div className="flex items-center gap-1">
            <ThemeToggle className="flex size-11 items-center justify-center rounded-full transition-colors hover:bg-on-slab/10" />
            <Link
              href="/login"
              className="flex min-h-11 items-center rounded-full px-4 font-semibold transition-colors hover:bg-on-slab/10"
            >
              Log in
            </Link>
          </div>
        </header>
        <div className="mx-auto max-w-7xl px-4 pt-8 sm:px-8 sm:pt-14">
          <h1 className="display animate-rise text-[clamp(2.75rem,8.4vw,7.5rem)]">
            All your money, month by month.
          </h1>
          <div className="mt-8 grid items-start gap-10 sm:mt-12 lg:grid-cols-[1fr_1.25fr] lg:gap-16">
            <div className="stagger">
              <p className="max-w-lg text-lg sm:text-xl">
                Affordly is the money spreadsheet that fills itself in. Add your statements and see
                what came in, what went out, what you own, and what to do next. Made for Canada.
              </p>
              <div className="mt-7 flex flex-wrap gap-3">
                <DemoButton />
                <Link href="/signup" className={buttonClass("secondary")}>
                  Create an account
                </Link>
              </div>
              <p className="mt-4 text-sm text-on-slab-soft">
                The demo uses made-up numbers. No signup.
              </p>
            </div>
            <div className="-mb-16 animate-rise [animation-delay:200ms] sm:-mb-24">
              <ExampleLedger />
            </div>
          </div>
        </div>
      </div>
      <main id="main" className="mx-auto max-w-7xl px-2 sm:px-5">
        <section aria-labelledby="what" className="pt-32 sm:pt-44">
          <h2 id="what" className="display max-w-3xl text-4xl sm:text-6xl">
            You bring the files. It does the rest.
          </h2>
          <ul className="mt-8 grid gap-3 sm:mt-12 sm:gap-4 lg:grid-cols-[1.25fr_1fr]">
            <Feature
              title="Drop in everything at once"
              text="Card, chequing and savings statements as CSV or PDF. A screenshot of Wealthsimple or another broker. We work out what each file is."
              look="bg-surface"
            >
              <FilesPicture />
            </Feature>
            <Feature
              title="It sorts itself"
              text="Purchases land in the right category on their own. Correct one shop and it stays corrected."
              look="bg-night text-white"
            >
              <SortPicture />
            </Feature>
          </ul>
          <ul className="mt-3 grid gap-3 sm:mt-4 sm:gap-4 lg:grid-cols-[1fr_1.25fr]">
            <Feature
              title="Your sheet, your way"
              text="Type in entries by hand, make your own categories, and choose what the overview shows and in which order."
              look="bg-surface"
            >
              <PartsPicture />
            </Feature>
            <Feature
              title="One month, or all of them"
              text="Step through your months one by one, see every month side by side, or look at everything in total."
              look="bg-slab text-on-slab"
            >
              <div aria-hidden className="flex h-48 items-end gap-1.5 sm:gap-2.5">
                {BARS.map((height, place) => (
                  <span
                    key={place}
                    className={`grow rounded-[8px] ${place === 5 ? "bg-on-slab" : "bg-on-slab/25"}`}
                    style={{ height: `${height}%` }}
                  />
                ))}
              </div>
            </Feature>
          </ul>
        </section>
        <section className="grid items-center gap-8 py-20 sm:py-32 lg:grid-cols-2 lg:gap-16">
          <div>
            <h2 className="display text-4xl sm:text-6xl">Then ask before you buy</h2>
            <p className="mt-6 max-w-lg text-lg text-ink-soft">
              Because it knows your numbers, it can answer the question a spreadsheet cannot. Type
              an item and a price. You get yes, not yet or no, with the reason and a date.
            </p>
          </div>
          <ExampleAnswers />
        </section>
      </main>
      <footer className="mx-auto max-w-7xl px-2 pb-8 sm:px-5">
        <p className="max-w-3xl text-sm text-ink-soft">
          We never ask for your bank password. Your file is read once and then discarded, and
          screenshots never leave your device. You can download or delete everything at any time.
          Affordly gives general information, not financial advice.
        </p>
      </footer>
    </div>
  );
}

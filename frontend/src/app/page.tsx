import Link from "next/link";
import { DemoButton } from "@/components/demo-button";
import { ExampleAnswers } from "@/components/example-answers";
import { ExampleLedger } from "@/components/example-ledger";
import { Logo } from "@/components/logo";
import { ThemeToggle } from "@/components/theme-toggle";
import { buttonClass } from "@/components/ui/button";

const FEATURES = [
  {
    title: "Drop in everything at once",
    text: "Card, chequing and savings statements as CSV or PDF. A screenshot of Wealthsimple or another broker. We work out what each file is.",
  },
  {
    title: "It sorts itself",
    text: "Purchases land in the right category on their own. Correct one shop and it stays corrected.",
  },
  {
    title: "One month, or all of them",
    text: "Step through your months one by one, see every month side by side, or look at everything in total.",
  },
  {
    title: "Your sheet, your way",
    text: "Type in entries by hand, make your own categories, and choose what the overview shows and in which order.",
  },
];

export default function LandingPage() {
  return (
    <>
      <header className="border-b border-line bg-surface">
        <div className="mx-auto flex max-w-6xl items-center justify-between px-5 py-3 sm:px-8">
          <Logo />
          <div className="flex items-center gap-1">
            <ThemeToggle className="flex size-11 items-center justify-center rounded-sm transition-colors hover:bg-tint" />
            <Link
              href="/login"
              className="flex min-h-11 items-center rounded-sm px-4 font-semibold transition-colors hover:bg-tint"
            >
              Log in
            </Link>
          </div>
        </div>
      </header>
      <main id="main">
        <div className="mx-auto grid max-w-6xl items-center gap-10 px-5 py-12 sm:px-8 lg:grid-cols-[1fr_1.05fr] lg:gap-14 lg:py-24">
          <div className="stagger">
            <h1 className="text-4xl sm:text-6xl">All your money, month by month.</h1>
            <p className="mt-5 max-w-lg text-lg text-ink-soft">
              Affordly is the money spreadsheet that fills itself in. Add your statements and see
              what came in, what went out, what you own, and what to do next. Made for Canada.
            </p>
            <div className="mt-7 flex flex-wrap gap-3">
              <DemoButton />
              <Link href="/signup" className={buttonClass("secondary")}>
                Create an account
              </Link>
            </div>
            <p className="mt-4 text-sm text-ink-soft">The demo uses made-up numbers. No signup.</p>
          </div>
          <div className="animate-rise [animation-delay:200ms]">
            <ExampleLedger />
          </div>
        </div>
        <section aria-label="What it does" className="border-y border-line bg-surface">
          <dl className="mx-auto grid max-w-6xl gap-x-14 gap-y-10 px-5 py-14 sm:grid-cols-2 sm:px-8 sm:py-20">
            {FEATURES.map(({ title, text }) => (
              <div key={title} className="border-t-2 border-accent pt-4">
                <dt className="text-xl font-bold">{title}</dt>
                <dd className="mt-2 max-w-prose text-ink-soft">{text}</dd>
              </div>
            ))}
          </dl>
        </section>
        <section className="mx-auto grid max-w-6xl items-center gap-10 px-5 py-14 sm:px-8 sm:py-20 lg:grid-cols-2 lg:gap-14">
          <div>
            <h2 className="text-3xl sm:text-4xl">Then ask before you buy</h2>
            <p className="mt-4 max-w-prose text-lg text-ink-soft">
              Because it knows your numbers, it can answer the question a spreadsheet cannot. Type
              an item and a price. You get yes, not yet or no, with the reason and a date.
            </p>
          </div>
          <ExampleAnswers />
        </section>
      </main>
      <footer className="border-t border-line">
        <p className="mx-auto max-w-6xl px-5 py-8 text-sm text-ink-soft sm:px-8">
          We never ask for your bank password. Your file is read once and then discarded, and
          screenshots never leave your device. You can download or delete everything at any time.
          Affordly gives general information, not financial advice.
        </p>
      </footer>
    </>
  );
}

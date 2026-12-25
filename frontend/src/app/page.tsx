import Link from "next/link";
import { DemoButton } from "@/components/demo-button";
import { ExampleAnswers } from "@/components/example-answers";
import { Logo } from "@/components/logo";
import { ThemeToggle } from "@/components/theme-toggle";
import { buttonClass } from "@/components/ui/button";

const ROUND =
  "flex size-11 items-center justify-center rounded-full transition-colors hover:bg-surface";

const STEPS = [
  {
    title: "Bring your statement",
    text: "Download a CSV or PDF statement from your bank and drop it in. We never ask for your bank password.",
  },
  {
    title: "See where it goes",
    text: "Spending by category, the subscriptions you forgot, and what changed since last month.",
  },
  {
    title: "Ask before you buy",
    text: "Type an item and a price. You get yes, not yet or no, with the reason and a date.",
  },
];

export default function LandingPage() {
  return (
    <>
      <div className="relative overflow-hidden bg-linear-to-b from-mint-deep via-mint to-canvas">
        <svg
          aria-hidden
          viewBox="0 0 1440 600"
          preserveAspectRatio="none"
          className="absolute inset-x-0 bottom-0 h-2/5 w-full mask-b-from-50% lg:h-2/3 animate-reveal [animation-duration:2.4s]"
        >
          <path
            d="M0 560C300 550 520 500 760 400S1200 130 1440 40V600H0Z"
            fill="var(--color-surface)"
            opacity="0.45"
          />
          <path
            d="M0 560C300 550 520 500 760 400S1200 130 1440 40"
            fill="none"
            stroke="var(--color-surface)"
            strokeWidth="4"
            vectorEffect="non-scaling-stroke"
          />
        </svg>
        <header className="relative mx-auto flex max-w-6xl items-center justify-between px-5 py-5 sm:px-8">
          <Logo />
          <div className="flex items-center gap-1">
            <ThemeToggle className={ROUND} />
            <Link
              href="/login"
              className="flex min-h-11 items-center rounded-full px-5 font-semibold transition-colors hover:bg-surface"
            >
              Log in
            </Link>
          </div>
        </header>
        <main id="main" className="relative">
          <div className="mx-auto grid max-w-6xl items-center gap-12 px-5 pt-10 pb-20 sm:px-8 lg:grid-cols-[1.1fr_1fr] lg:gap-16 lg:pt-20 lg:pb-36">
            <div className="stagger">
              <h1 className="text-5xl sm:text-6xl lg:text-7xl">Can you afford it? Now you know.</h1>
              <p className="mt-6 max-w-lg text-lg text-ink sm:text-xl">
                Affordly reads your bank statement and gives you a straight answer in plain words.
                Made for Canada. No finance knowledge needed.
              </p>
              <div className="mt-8 flex flex-wrap gap-3">
                <DemoButton />
                <Link
                  href="/signup"
                  className={buttonClass("secondary", "bg-surface! hover:bg-mint!")}
                >
                  Create an account
                </Link>
              </div>
              <p className="mt-4 text-sm text-ink">The demo uses made-up numbers. No signup.</p>
            </div>
            <div className="animate-rise [animation-delay:200ms]">
              <ExampleAnswers />
            </div>
          </div>
        </main>
      </div>
      <section className="mx-auto max-w-6xl px-5 py-16 sm:px-8 sm:py-24">
        <h2 className="max-w-xl text-3xl sm:text-5xl">Two minutes to your first answer</h2>
        <ol className="mt-10 grid gap-x-12 gap-y-10 sm:mt-14 md:grid-cols-3">
          {STEPS.map((step, index) => (
            <li key={step.title}>
              <span aria-hidden className="figure text-5xl font-semibold text-accent">
                {index + 1}
              </span>
              <h3 className="mt-4 text-xl">{step.title}</h3>
              <p className="mt-2 text-ink-soft">{step.text}</p>
            </li>
          ))}
        </ol>
      </section>
      <footer className="mx-auto max-w-6xl px-5 pb-12 text-sm text-ink-soft sm:px-8">
        <p className="max-w-prose">
          Your file is read once and then discarded. You can download or delete everything at any
          time. Affordly gives general information, not financial advice.
        </p>
      </footer>
    </>
  );
}

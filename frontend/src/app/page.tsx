import Link from "next/link";
import { DemoButton } from "@/components/demo-button";
import { Logo } from "@/components/logo";
import { VerdictSign } from "@/components/verdict-sign";
import { buttonClass } from "@/components/ui/button";

const STEPS = [
  {
    title: "Bring your statement",
    text: "Download a CSV file from your bank and drop it in. We never ask for your bank password.",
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
      <div className="on-tarmac bg-tarmac text-white">
        <header className="mx-auto flex max-w-6xl items-center justify-between px-5 py-4 sm:px-8">
          <Logo />
          <Link href="/login" className="min-h-11 content-center underline underline-offset-4">
            Log in
          </Link>
        </header>
        <main id="main">
          <div className="mx-auto grid max-w-6xl items-center gap-10 px-5 pt-10 pb-16 sm:px-8 lg:grid-cols-[1.15fr_1fr] lg:gap-16 lg:pt-20 lg:pb-24">
            <div>
              <h1 className="text-4xl sm:text-5xl lg:text-6xl">
                Know if you can afford it before you buy it
              </h1>
              <p className="mt-5 max-w-lg text-lg text-line">
                Runway reads your bank statement and gives you a straight answer in plain words.
                Made for Canada. No finance knowledge needed.
              </p>
              <div className="mt-8 flex flex-wrap gap-4">
                <DemoButton />
                <Link
                  href="/signup"
                  className={buttonClass("secondary", "border-white! bg-tarmac! text-white!")}
                >
                  Create an account
                </Link>
              </div>
              <p className="mt-4 text-sm text-line">The demo uses made-up numbers. No signup.</p>
            </div>
            <figure className="rounded-md bg-paper p-5 text-ink sm:p-7">
              <figcaption className="text-sm text-ink-soft">An example answer</figcaption>
              <p className="mt-2 text-lg font-bold">Can I afford a $900 bike?</p>
              <div className="mt-4">
                <VerdictSign verdict="not_yet" />
              </div>
              <p className="mt-4">
                You have <span className="figure font-bold">$420</span> to spare after bills and
                your safety cushion. At your usual pace you could buy it in{" "}
                <strong>2 months</strong> without touching your trip fund.
              </p>
            </figure>
          </div>
        </main>
        <div aria-hidden className="centreline h-6 text-line-strong" />
      </div>
      <section className="mx-auto max-w-6xl px-5 py-14 sm:px-8 sm:py-20">
        <h2 className="text-2xl sm:text-3xl">Two minutes to your first answer</h2>
        <ol className="mt-8 grid gap-8 md:grid-cols-3 md:gap-10">
          {STEPS.map((step) => (
            <li key={step.title} className="border-t-2 border-tarmac pt-4">
              <h3 className="text-lg">{step.title}</h3>
              <p className="mt-2 text-ink-soft">{step.text}</p>
            </li>
          ))}
        </ol>
      </section>
      <footer className="mx-auto max-w-6xl px-5 pb-12 text-sm text-ink-soft sm:px-8">
        <p className="max-w-prose">
          Your file is read once and then discarded. You can download or delete everything at any
          time. Runway gives general information, not financial advice.
        </p>
      </footer>
    </>
  );
}

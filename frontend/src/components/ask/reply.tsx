import Link from "next/link";
import type { Schemas } from "@/lib/api";
import { readable } from "@/lib/format";
import { factText } from "../explanation";
import { Icon } from "../ui/icon";
import { VerdictSign } from "../verdict-sign";

type Reply = Schemas["AskReply"];
type Section = Schemas["SectionRead"];

const STEPS: Record<string, { doing: string; done: string }> = {
  get_monthly_surplus: { doing: "Adding up a usual month", done: "Your usual month" },
  get_safe_to_spend: { doing: "Checking what is safe to spend", done: "What is safe to spend" },
  get_upcoming_bills: { doing: "Looking at bills to come", done: "Bills to come" },
  get_goals: { doing: "Looking at your goals", done: "Your goals" },
  simulate_purchase: { doing: "Trying out the purchase", done: "The purchase" },
};

export function Progress({ tools }: { tools: string[] }) {
  return (
    <section
      aria-label="Progress"
      className="animate-rise rounded-md border border-line bg-surface p-6 sm:p-8"
    >
      <ul className="space-y-3">
        {tools.map((tool, index) => (
          <li key={index} className="flex animate-rise items-center gap-3">
            <Icon name="check" className="size-5 text-go" draw />
            {STEPS[tool]?.doing ?? "Working"}
          </li>
        ))}
        <li className="flex items-center gap-3 text-ink-soft">
          <span
            aria-hidden
            className="m-0.5 size-4 animate-spin rounded-full border-2 border-current border-t-transparent"
          />
          {tools.length === 0 ? "Reading your question" : "Thinking it through"}
        </li>
      </ul>
    </section>
  );
}

function Facts({ section }: { section: Section }) {
  // An id only means something to the tools.
  const facts = section.facts.filter(({ value }) => !/^goal_\d+$/.test(String(value)));
  return (
    <div>
      {section.name && <h4 className="mb-1 font-bold break-words">{readable(section.name)}</h4>}
      <dl>
        {facts.map((fact) => (
          <div key={fact.label} className="flex justify-between gap-4 py-1.5">
            <dt>{fact.label}</dt>
            <dd className={`text-right ${fact.kind === "text" ? "" : "figure"}`}>
              {fact.used ? (
                <mark className="rounded-sm bg-tint px-1.5 py-0.5 font-bold text-ink">
                  {factText(fact)}
                  <span className="sr-only"> (used in the answer)</span>
                </mark>
              ) : fact.kind === "text" ? (
                String(fact.value).replaceAll("_", " ")
              ) : (
                factText(fact)
              )}
            </dd>
          </div>
        ))}
      </dl>
    </div>
  );
}

function Working({ reply }: { reply: Reply }) {
  const steps = reply.steps.filter(({ failed }) => !failed);
  if (steps.length === 0) return null;
  return (
    <details className="mt-6 border-t border-line pt-4">
      <summary className="min-h-11 content-center font-bold">How I worked this out</summary>
      <p className="mt-2 max-w-prose text-sm text-ink-soft">
        {reply.why_built_in
          ? "The app worked out every figure below."
          : "Claude chose what to look up. The app worked out every figure below, and checked that the answer uses no others."}{" "}
        Marked figures are the ones in the answer.
      </p>
      <ol className="mt-5 space-y-7">
        {steps.map((step, index) => (
          <li key={index}>
            <h3 className="mb-2 text-base">
              {index + 1}. {STEPS[step.tool]?.done ?? "Your numbers"}
            </h3>
            <div className="grid gap-x-10 gap-y-5 md:grid-cols-2">
              {step.sections.map((section, place) => (
                <Facts key={place} section={section} />
              ))}
            </div>
          </li>
        ))}
      </ol>
    </details>
  );
}

const WHY_BUILT_IN: Record<Schemas["WhyBuiltIn"], string> = {
  ai_off: "The AI helper is off, so this is our built-in answer.",
  ai_not_set_up: "The AI helper is not set up on this server, so this is our built-in answer.",
  ai_failed:
    "The AI did not give an answer we could check, so this is our built-in answer. The figures are correct.",
};

export function ReplyPanel({ question, reply }: { question: string; reply: Reply }) {
  return (
    <section
      aria-label="Answer"
      className="animate-rise rounded-md border border-line bg-surface p-6 sm:p-10"
    >
      <h2 className="text-xl break-words text-ink-soft">{question}</h2>
      {reply.verdict && (
        <div className="mt-5">
          <VerdictSign verdict={reply.verdict} />
        </div>
      )}
      <p className="mt-5 max-w-prose text-lg break-words">{reply.text}</p>
      {reply.status === "answered" && (
        <p className="mt-4 text-sm text-ink-soft">
          {reply.why_built_in
            ? WHY_BUILT_IN[reply.why_built_in]
            : "Written by AI. Every figure comes from our own calculations."}{" "}
          {reply.why_built_in === "ai_off" && (
            <Link href="/settings" className="font-bold text-ink underline underline-offset-4">
              Change this in Settings
            </Link>
          )}
        </p>
      )}
      <Working reply={reply} />
    </section>
  );
}

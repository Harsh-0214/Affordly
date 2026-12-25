import Link from "next/link";
import type { Schemas } from "@/lib/api";
import { Explanation } from "./explanation";

const NEXT_STEPS: Partial<Record<Schemas["TipKind"], { href: string; label: string }>> = {
  overspending: { href: "/budget", label: "Open my budget" },
  goal_behind: { href: "/goals", label: "Open my goals" },
  category_rise: { href: "/spending", label: "See my spending" },
  start_a_goal: { href: "/goals", label: "Start a goal" },
};

export function Tips({ tips }: { tips: Schemas["TipRead"][] }) {
  if (tips.length === 0) return null;
  return (
    <section
      aria-labelledby="tips"
      className="on-tarmac mb-6 rounded-md bg-tarmac p-5 text-white sm:p-6"
    >
      <h2 id="tips" className="text-lg">
        Worth a look
      </h2>
      <ul className="mt-3 divide-y divide-tarmac-soft">
        {tips.map(({ kind, explanation }) => {
          const step = NEXT_STEPS[kind];
          const category = explanation.facts.find((fact) => fact.kind === "category");
          return (
            <li key={kind} className="py-3 last:pb-0">
              <Explanation explanation={explanation} className="max-w-prose" />
              {step && (
                <Link
                  href={category ? `${step.href}?category=${category.value}` : step.href}
                  className="inline-flex min-h-11 items-center font-bold text-sign underline underline-offset-4"
                >
                  {step.label}
                </Link>
              )}
            </li>
          );
        })}
      </ul>
    </section>
  );
}

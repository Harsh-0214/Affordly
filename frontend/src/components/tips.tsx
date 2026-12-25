import Link from "next/link";
import type { Schemas } from "@/lib/api";
import { useCategories } from "@/lib/categories";
import { Explanation } from "./explanation";

const NEXT_STEPS: Partial<Record<Schemas["TipKind"], { href: string; label: string }>> = {
  overspending: { href: "/budget", label: "Open my budget" },
  waste: { href: "/worth-it", label: "See what to cut" },
  subscriptions: { href: "/worth-it", label: "Check them one by one" },
  price_rise: { href: "/worth-it", label: "See what to do" },
  goal_behind: { href: "/goals", label: "Open my goals" },
  category_rise: { href: "/spending", label: "See my spending" },
  start_a_goal: { href: "/goals", label: "Start a goal" },
};

export function Tips({ tips }: { tips: Schemas["TipRead"][] }) {
  const { label } = useCategories();
  if (tips.length === 0) return null;
  return (
    <section aria-labelledby="tips" className="mb-6 animate-rise rounded-md bg-mint p-5 sm:p-7">
      <h2 id="tips" className="text-xl">
        Worth a look
      </h2>
      <ul className="mt-3 divide-y divide-mint-deep lg:grid lg:grid-cols-3 lg:gap-x-10 lg:divide-y-0">
        {tips.map(({ kind, explanation }) => {
          const step = NEXT_STEPS[kind];
          const category = explanation.facts.find((fact) => fact.kind === "category");
          return (
            <li key={kind} className="py-3 last:pb-0">
              <Explanation explanation={explanation} categoryName={label} className="max-w-prose" />
              {step && (
                <Link
                  href={category ? `${step.href}?category=${category.value}` : step.href}
                  className="inline-flex min-h-11 items-center font-semibold text-ink underline decoration-accent decoration-2 underline-offset-4"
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

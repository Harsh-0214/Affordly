import Link from "next/link";
import type { Schemas } from "@/lib/api";
import { useCategories } from "@/lib/categories";
import { Explanation } from "./explanation";
import { Icon } from "./ui/icon";

type Tip = Schemas["TipRead"];

const STEPS: Record<Schemas["TipKind"], { href: string; label: string }> = {
  overspending: { href: "/budget", label: "Open my budget" },
  waste: { href: "/worth-it", label: "See what to cut" },
  fees: { href: "/worth-it", label: "See the fees" },
  subscriptions: { href: "/worth-it", label: "Check them one by one" },
  price_rise: { href: "/worth-it", label: "See what to do" },
  goal_behind: { href: "/goals", label: "Open my goals" },
  category_rise: { href: "/spending", label: "See the purchases" },
  start_a_goal: { href: "/goals", label: "Start a goal" },
  double_charge: { href: "/spending", label: "See both charges" },
  big_purchase: { href: "/spending", label: "See the purchase" },
  missing_statement: { href: "/import", label: "Import it" },
  sort: { href: "/sort", label: "Sort them now" },
  old_balance: { href: "/accounts", label: "Update it" },
};

function List({ title, tips, month }: { title: string; tips: Tip[]; month: string }) {
  const { label } = useCategories();
  const id = title.toLowerCase().replaceAll(" ", "-");
  const watch = tips[0]?.is_warning;
  return (
    <section
      aria-labelledby={id}
      className="animate-rise rounded-md border border-line bg-surface p-5 sm:p-6"
    >
      <h2 id={id} className="text-lg">
        {title}
      </h2>
      <ul className="mt-2 divide-y divide-line">
        {tips.map(({ kind, explanation }) => {
          const step = STEPS[kind];
          const about = explanation.facts.find(({ kind: sort }) =>
            ["category", "merchant"].includes(sort),
          );
          const query = new URLSearchParams();
          if (step.href === "/spending") {
            query.set("month", month);
            if (about)
              query.set(about.kind === "category" ? "category" : "search", `${about.value}`);
          }
          return (
            <li key={kind} className="flex gap-3 py-3 last:pb-0">
              <Icon
                name={watch ? "alert" : "right"}
                className={`mt-0.5 size-5 ${watch ? "text-wait" : "text-accent"}`}
              />
              <div>
                <Explanation
                  explanation={explanation}
                  categoryName={label}
                  className="max-w-prose"
                />
                <Link
                  href={query.size ? `${step.href}?${query}` : step.href}
                  className="inline-flex min-h-9 items-center font-semibold text-accent underline underline-offset-4"
                >
                  {step.label}
                </Link>
              </div>
            </li>
          );
        })}
      </ul>
    </section>
  );
}

/** What deserves a second look, and what to do next, side by side. */
export function Tips({ tips, month }: { tips: Tip[]; month: string }) {
  const watch = tips.filter((tip) => tip.is_warning);
  const next = tips.filter((tip) => !tip.is_warning);
  if (tips.length === 0) return null;
  return (
    <div className={`grid gap-4 ${watch.length && next.length ? "lg:grid-cols-2" : ""}`}>
      {watch.length > 0 && <List title="Watch out for" tips={watch} month={month} />}
      {next.length > 0 && <List title="Next steps" tips={next} month={month} />}
    </div>
  );
}

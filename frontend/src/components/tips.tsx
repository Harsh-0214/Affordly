import Link from "next/link";
import type { Schemas } from "@/lib/api";
import { useCategories } from "@/lib/categories";
import { Explanation } from "./explanation";
import { Icon, type IconName } from "./ui/icon";

type Tip = Schemas["TipRead"];

const STEPS: Record<Schemas["TipKind"], { href: string; label: string }> = {
  over_limit: { href: "/spending", label: "See where it went" },
  near_limit: { href: "/spending", label: "See the purchases" },
  overspending: { href: "/budget", label: "Open my budget" },
  waste: { href: "/worth-it", label: "See what to cut" },
  fees: { href: "/worth-it", label: "See the fees" },
  subscriptions: { href: "/subscriptions", label: "Check them one by one" },
  price_rise: { href: "/subscriptions", label: "See what to do" },
  goal_behind: { href: "/goals", label: "Open my goals" },
  category_rise: { href: "/spending", label: "See the purchases" },
  category_record: { href: "/spending", label: "See the purchases" },
  start_a_goal: { href: "/goals", label: "Start a goal" },
  double_charge: { href: "/spending", label: "See both charges" },
  big_purchase: { href: "/spending", label: "See the purchase" },
  missing_statement: { href: "/import", label: "Import it" },
  sort: { href: "/sort", label: "Sort them now" },
  old_balance: { href: "/accounts", label: "Update it" },
};

const ICONS: Record<string, IconName> = {
  "/budget": "budget",
  "/worth-it": "scale",
  "/subscriptions": "repeat",
  "/goals": "goals",
  "/spending": "spending",
  "/import": "import",
  "/sort": "check",
  "/accounts": "accounts",
};

function List({ title, tips, month }: { title: string; tips: Tip[]; month: string }) {
  const { label } = useCategories();
  const id = title.toLowerCase().replaceAll(" ", "-");
  const watch = tips[0]?.is_warning;
  return (
    <section aria-labelledby={id} className="p-5 sm:p-7">
      <h2 id={id} className="card-title">
        {title}
      </h2>
      <ul className="mt-4 divide-y divide-line">
        {tips.map(({ kind, explanation, suggestion }) => {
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
            <li key={kind} className="flex gap-4 py-4 last:pb-0">
              <span
                aria-hidden
                className={`flex size-10 shrink-0 items-center justify-center rounded-sm ${
                  watch ? "bg-wait-pale text-wait" : "bg-tint text-accent"
                }`}
              >
                <Icon name={watch ? "alert" : ICONS[step.href]!} />
              </span>
              <div>
                <Explanation
                  explanation={explanation}
                  categoryName={label}
                  className="max-w-prose leading-snug font-semibold"
                />
                <p className="mt-1 max-w-prose text-sm text-ink-soft">{suggestion}</p>
                <Link
                  href={query.size ? `${step.href}?${query}` : step.href}
                  className="group inline-flex min-h-9 items-center gap-1.5 font-semibold text-accent underline-offset-4 hover:underline"
                >
                  {step.label}
                  <Icon
                    name="arrow"
                    className="size-4 transition-transform duration-150 group-hover:translate-x-0.5"
                  />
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
    <div
      className={`grid animate-rise divide-line rounded-md bg-surface max-lg:divide-y lg:divide-x ${watch.length && next.length ? "lg:grid-cols-2" : ""}`}
    >
      {watch.length > 0 && <List title="Watch out for" tips={watch} month={month} />}
      {next.length > 0 && <List title="Next steps" tips={next} month={month} />}
    </div>
  );
}

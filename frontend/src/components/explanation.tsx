import type { Schemas } from "@/lib/api";
import { categoryLabel } from "@/lib/categories";
import { longDate, money, monthName, plural, readable } from "@/lib/format";

export function factText(
  { kind, value }: Pick<Schemas["FactRead"], "kind" | "value">,
  round = false,
  categoryName: (key: string) => string = categoryLabel,
): string {
  switch (kind) {
    case "money":
      return money(Number(value), { round });
    case "date":
      return longDate(String(value));
    case "month":
      return monthName(String(value));
    case "months":
      return plural(Number(value), "month");
    case "days":
      return plural(Number(value), "day");
    case "shops":
      return plural(Number(value), "shop");
    case "merchant":
      return readable(String(value));
    case "category":
      return categoryName(String(value));
    case "count":
    case "text":
      return String(value);
  }
}

/** The text never contains figures. Each gap names a fact, and the figure is put in here. */
export function Explanation({
  explanation,
  round = false,
  className = "max-w-prose text-lg",
  categoryName = categoryLabel,
}: {
  explanation: Schemas["ExplanationRead"];
  round?: boolean;
  className?: string;
  categoryName?: (key: string) => string;
}) {
  const facts = new Map(explanation.facts.map((fact) => [fact.id, fact]));
  return (
    <p className={className}>
      {explanation.segments.map((segment, index) => {
        const fact = segment.fact ? facts.get(segment.fact) : undefined;
        return fact ? (
          <strong key={index} className="figure">
            {factText(fact, round, categoryName)}
          </strong>
        ) : (
          segment.text
        );
      })}
    </p>
  );
}

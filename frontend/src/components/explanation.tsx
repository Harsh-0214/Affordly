import type { Schemas } from "@/lib/api";
import { categoryLabel } from "@/lib/categories";
import { longDate, money, plural, readable } from "@/lib/format";

function factText(
  { kind, value }: Schemas["FactRead"],
  round: boolean,
  categoryName: (key: string) => string,
): string {
  switch (kind) {
    case "money":
      return money(Number(value), { round });
    case "date":
      return longDate(String(value));
    case "months":
      return plural(Number(value), "month");
    case "merchant":
      return readable(String(value));
    case "category":
      return categoryName(String(value));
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

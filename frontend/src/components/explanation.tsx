import type { Schemas } from "@/lib/api";
import { longDate, money, plural } from "@/lib/format";

function factText({ kind, value }: Schemas["FactRead"], round: boolean): string {
  switch (kind) {
    case "money":
      return money(Number(value), { round });
    case "date":
      return longDate(String(value));
    case "months":
      return plural(Number(value), "month");
    case "text":
      return String(value);
  }
}

/** The text never contains figures. Each gap names a fact, and the figure is put in here. */
export function Explanation({
  explanation,
  round = false,
}: {
  explanation: Schemas["ExplanationRead"];
  round?: boolean;
}) {
  const facts = new Map(explanation.facts.map((fact) => [fact.id, fact]));
  return (
    <p className="max-w-prose text-lg">
      {explanation.segments.map((segment, index) => {
        const fact = segment.fact ? facts.get(segment.fact) : undefined;
        return fact ? (
          <strong key={index} className="figure">
            {factText(fact, round)}
          </strong>
        ) : (
          segment.text
        );
      })}
    </p>
  );
}

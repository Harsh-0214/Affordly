"use client";

import { useState } from "react";
import { type Verdict, VerdictSign } from "./verdict-sign";

const EXAMPLES: { item: string; price: string; verdict: Verdict; reason: string }[] = [
  {
    item: "Dinner out",
    price: "$80",
    verdict: "yes",
    reason: "You have $420 to spare after bills and your safety cushion. Your trip fund is safe.",
  },
  {
    item: "A new bike",
    price: "$900",
    verdict: "not_yet",
    reason: "You are $480 short today. At your usual pace, you could buy it in 2 months.",
  },
  {
    item: "A hot tub",
    price: "$9,000",
    verdict: "no",
    reason: "At $240 left over a month, this would take about 3 years. A smaller one could fit.",
  },
];

/** Lets a visitor feel the product before signing up. The figures are fixed examples. */
export function ExampleAnswers() {
  const [chosen, setChosen] = useState(1);
  const example = EXAMPLES[chosen]!;
  return (
    <figure className="rounded-md bg-surface p-5 shadow-[0_30px_80px_-30px_rgb(10_60_120/0.35)] sm:p-8">
      <figcaption className="text-sm text-ink-soft">Try an example. Can I afford it?</figcaption>
      <div role="group" aria-label="Examples" className="relative mt-4 grid grid-cols-3">
        <span
          aria-hidden
          className="absolute inset-y-0 left-0 w-1/3 rounded-sm bg-ice transition-transform duration-500 ease-glide"
          style={{ transform: `translateX(${chosen * 100}%)` }}
        />
        {EXAMPLES.map(({ item, price }, index) => (
          <button
            key={item}
            type="button"
            aria-pressed={index === chosen}
            onClick={() => setChosen(index)}
            className="relative min-h-16 rounded-sm px-2 py-2 text-sm sm:text-base"
          >
            {item}
            <span className="figure block font-bold">{price}</span>
          </button>
        ))}
      </div>
      <div key={chosen} aria-live="polite" className="mt-7 min-h-44 sm:min-h-36">
        <VerdictSign verdict={example.verdict} />
        <p className="mt-5 animate-rise text-lg [animation-delay:160ms]">{example.reason}</p>
      </div>
    </figure>
  );
}

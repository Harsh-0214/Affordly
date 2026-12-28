import type { Schemas } from "./api";

export type Part = Schemas["OverviewPart"];

export const PART_NAMES: Record<Part, string> = {
  safe: "Safe to spend",
  balances: "Balances",
  noticed: "Watch out for, and next steps",
  chart: "Spending chart",
  categories: "Where it went",
  bills: "Coming bills",
  kept: "What you kept",
  investments: "Investments",
  goals: "Goals",
};

export const ALL_PARTS = Object.keys(PART_NAMES) as Part[];

/** The usual parts, in order. The rest repeats what is above it, so it waits under Customize. */
export const USUAL_LAYOUT: Part[] = [
  "safe",
  "balances",
  "categories",
  "bills",
  "noticed",
  "investments",
  "goals",
];

/** Moves one part by one place, among the ones shown. */
export function movePart(layout: Part[], part: Part, step: -1 | 1): Part[] {
  const from = layout.indexOf(part);
  const to = from + step;
  if (from < 0 || to < 0 || to >= layout.length) return layout;
  const next = [...layout];
  [next[from], next[to]] = [next[to]!, next[from]!];
  return next;
}

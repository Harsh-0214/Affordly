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

/** The usual order. A person's own choice replaces it. */
export const USUAL_LAYOUT = Object.keys(PART_NAMES) as Part[];

/** Moves one part by one place, among the ones shown. */
export function movePart(layout: Part[], part: Part, step: -1 | 1): Part[] {
  const from = layout.indexOf(part);
  const to = from + step;
  if (from < 0 || to < 0 || to >= layout.length) return layout;
  const next = [...layout];
  [next[from], next[to]] = [next[to]!, next[from]!];
  return next;
}

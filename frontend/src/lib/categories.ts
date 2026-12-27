import type { Schemas } from "./api";
import { useApi } from "./hooks";

type BuiltIn = Schemas["Category"];
export type OwnCategory = Schemas["OwnCategoryRead"];

const BUILT_IN_LABELS: Record<BuiltIn, string> = {
  housing: "Housing",
  groceries: "Groceries",
  dining: "Eating out",
  transport: "Getting around",
  utilities: "Phone and utilities",
  insurance: "Insurance",
  health: "Health",
  subscriptions: "Subscriptions",
  shopping: "Shopping",
  entertainment: "Fun",
  personal: "Personal care",
  education: "Education",
  travel: "Travel",
  giving: "Gifts and donations",
  fees: "Bank fees and interest",
  uncategorized: "Not sorted yet",
  pay: "Pay from work",
  income: "Other money in",
  transfers: "Transfers and card payments",
};

export const BUILT_IN = Object.entries(BUILT_IN_LABELS);

/** The name of any category, built in or made by this person. */
export function categoryLabel(key: string, own: OwnCategory[] = []): string {
  return (
    BUILT_IN_LABELS[key as BuiltIn] ??
    own.find((category) => category.key === key)?.name ??
    "Your category"
  );
}

export function useCategories() {
  const own = useApi<Schemas["OwnCategoryList"]>("/categories").data?.own ?? [];
  return { own, label: (key: string) => categoryLabel(key, own) };
}

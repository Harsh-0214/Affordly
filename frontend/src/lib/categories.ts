import type { Schemas } from "./api";

export type Category = Schemas["Category"];

export const CATEGORY_LABELS: Record<Category, string> = {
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
  income: "Money in",
  transfers: "Transfers and card payments",
};

export const CATEGORIES = Object.keys(CATEGORY_LABELS) as Category[];

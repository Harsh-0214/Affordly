import type { Schemas } from "./api";

export type AccountKind = Schemas["AccountKind"];

export const KIND_LABELS: Record<AccountKind, string> = {
  chequing: "Chequing",
  savings: "Savings",
  tfsa: "TFSA",
  fhsa: "FHSA",
  rrsp: "RRSP",
  investment: "Other investments",
  credit_card: "Credit card",
  loan: "Loan or line of credit",
};

export const OWED_KINDS: AccountKind[] = ["credit_card", "loan"];

export const PAYMENT_LABELS: Record<Schemas["PaymentFrequency"], string> = {
  once: "Just once",
  weekly: "Every week",
  biweekly: "Every two weeks",
  monthly: "Every month",
  quarterly: "Every three months",
  yearly: "Every year",
};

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

export type GroupId = "everyday" | "savings" | "owed";

export type MoneyGroup = {
  id: GroupId;
  title: string;
  about: string;
  kinds: AccountKind[];
  /** What a first account of this sort is called until the person names it. */
  firstName: string;
  another: string;
  /** Money leaving and arriving means something different on a card. */
  outLabel: string;
  inLabel: string;
};

/** The three kinds of money, in the same order and with the same names on every page. */
export const MONEY_GROUPS: MoneyGroup[] = [
  {
    id: "everyday",
    title: "Everyday money",
    about: "The account your pay goes into and your bills come out of.",
    kinds: ["chequing"],
    firstName: "Chequing",
    another: "Add another everyday account",
    outLabel: "Money out",
    inLabel: "Money in",
  },
  {
    id: "savings",
    title: "Savings",
    about: "Money you are keeping: savings, TFSA, FHSA, RRSP and other investments.",
    kinds: ["savings", "tfsa", "fhsa", "rrsp", "investment"],
    firstName: "Savings",
    another: "Add another savings account",
    outLabel: "Taken out",
    inLabel: "Put in",
  },
  {
    id: "owed",
    title: "Credit cards and loans",
    about: "Money you owe and pay back.",
    kinds: ["credit_card", "loan"],
    firstName: "Credit card",
    another: "Add another card or loan",
    outLabel: "Purchases and fees",
    inLabel: "Payments and refunds",
  },
];

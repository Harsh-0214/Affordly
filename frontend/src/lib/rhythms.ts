import type { Schemas } from "./api";

export const RHYTHMS: Record<Schemas["Rhythm"], string> = {
  weekly: "every week",
  biweekly: "every two weeks",
  monthly: "every month",
  quarterly: "every three months",
  yearly: "every year",
};

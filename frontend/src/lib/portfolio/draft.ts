import type { Schemas } from "../api";
import { moneyInputValue, parseMoney } from "../format";
import type { Currency, FoundHolding } from "./parse";

type Holding = Pick<
  Schemas["HoldingRead"],
  "symbol" | "name" | "quantity" | "value_cents" | "cost_cents"
>;

/** A holding while it is being typed, so everything is still text. */
export type Draft = {
  key: string;
  symbol: string;
  name: string;
  quantity: string;
  value: string;
  cost: string;
  /** Empty until the person picks one, when a picture did not make it clear. */
  currency: Currency | "";
};

const newKey = () => crypto.randomUUID();

export const emptyDraft = (): Draft => ({
  key: newKey(),
  symbol: "",
  name: "",
  quantity: "",
  value: "",
  cost: "",
  currency: "CAD",
});

export const draftFromHolding = (holding: Holding): Draft => ({
  key: newKey(),
  symbol: holding.symbol,
  name: holding.name,
  quantity: holding.quantity === null ? "" : String(holding.quantity),
  value: moneyInputValue(holding.value_cents),
  cost: moneyInputValue(holding.cost_cents),
  currency: "CAD",
});

export const draftFromPicture = (found: FoundHolding): Draft => ({
  key: newKey(),
  symbol: found.symbol,
  name: found.name,
  quantity: found.quantity === null ? "" : String(found.quantity),
  value: moneyInputValue(found.valueCents),
  cost: moneyInputValue(found.costCents),
  currency: found.currency ?? "",
});

/** "1.37" to 1.37, or null if it cannot be what a US dollar costs in Canada. */
export function parseUsdRate(text: string): number | null {
  const rate = /^\d(\.\d{1,5})?$/.test(text.trim()) ? Number(text) : 0;
  return rate >= 0.8 && rate <= 2.5 ? rate : null;
}

/** What this many shares come to, in cents, or null while the number is not clear. */
export function worthAt(quantity: string, eachCents: number): number | null {
  const shares = Number(quantity.replace(/[,\s]/g, ""));
  return shares > 0 && Number.isFinite(shares) ? Math.round(shares * eachCents) || null : null;
}

/** What to send, or which row is not clear yet. Rows left empty are ignored. */
export function readDrafts(
  drafts: Draft[],
  usdRate = "",
): { holdings: Schemas["HoldingInput"][] } | { problem: string } {
  const holdings: Schemas["HoldingInput"][] = [];
  for (const draft of drafts) {
    const symbol = draft.symbol.trim().toUpperCase();
    if (!symbol && !draft.value.trim()) continue;
    if (!/^[A-Z0-9.-]{1,16}$/.test(symbol)) {
      return { problem: "Give every row a symbol, such as XEQT. Use CASH for money not invested." };
    }
    if (holdings.some((other) => other.symbol === symbol)) {
      return { problem: `${symbol} is in the list twice. Keep one of them.` };
    }
    const value = parseMoney(draft.value);
    if (value === null) return { problem: `Enter what ${symbol} is worth, such as 1250.40.` };
    const quantity = draft.quantity.replace(/[,\s]/g, "");
    if (quantity && !(/^\d{1,12}(\.\d{1,8})?$/.test(quantity) && Number(quantity) > 0)) {
      return { problem: `The number of shares for ${symbol} is not clear.` };
    }
    const cost = draft.cost.trim() ? parseMoney(draft.cost) : null;
    if (draft.cost.trim() && cost === null) {
      return { problem: `What you paid for ${symbol} is not clear.` };
    }
    if (!draft.currency) return { problem: `Pick the currency for ${symbol}.` };
    const toCad = draft.currency === "CAD" ? 1 : parseUsdRate(usdRate);
    if (toCad === null) {
      return { problem: "Enter what one US dollar costs in Canadian dollars, such as 1.37." };
    }
    holdings.push({
      symbol,
      name: draft.name.trim().slice(0, 60),
      quantity: quantity || null,
      value_cents: Math.round(value * toCad),
      cost_cents: cost === null ? null : Math.round(cost * toCad),
    });
  }
  return { holdings };
}

/** Adds what the account already knows: prices paid, names, and holdings outside the picture. */
export function mergeHoldings(
  next: Schemas["HoldingInput"][],
  before: Holding[],
  keepOthers: boolean,
): Schemas["HoldingInput"][] {
  const merged = next.map((holding) => {
    const old = before.find(({ symbol }) => symbol === holding.symbol);
    if (!old) return holding;
    // A price paid for a different number of shares says nothing about these.
    const same = holding.quantity == null || Number(holding.quantity) === old.quantity;
    return {
      ...holding,
      name: holding.name || old.name,
      cost_cents: holding.cost_cents ?? (same ? old.cost_cents : null),
    };
  });
  const others = before.filter(({ symbol }) => !next.some((holding) => holding.symbol === symbol));
  return keepOthers ? [...merged, ...others] : merged;
}

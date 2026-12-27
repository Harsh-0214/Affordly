import { type AccountKind, KIND_LABELS } from "./accounts";
import type { Schemas } from "./api";

type Account = Pick<Schemas["AccountRead"], "id" | "name" | "kind">;

export type Guess = {
  kind: AccountKind;
  /** The account that is already here, or what to call a new one. */
  accountId?: string;
  name: string;
  /** False when little pointed to it, so the person is asked to look. */
  sure: boolean;
};

const STORE = "affordly-files";

/** Words that say what an account is. The first match wins, so the exact ones come first. */
const KIND_WORDS: [RegExp, AccountKind][] = [
  [/\btfsa\b/, "tfsa"],
  [/\bfhsa\b/, "fhsa"],
  [/\brr?sp\b/, "rrsp"],
  [/\b(line of credit|loan|heloc)\b/, "loan"],
  [
    /\b(visa|mastercard|amex|american express|credit ?card|credit limit|minimum payment)\b/,
    "credit_card",
  ],
  [/\b(savings?|hisa|high interest)\b/, "savings"],
  [/\b(che?quing|checking)\b/, "chequing"],
];

const BRANDS: [RegExp, string][] = [
  [/\btd\b/, "TD"],
  [/\brbc\b|\broyal bank\b/, "RBC"],
  [/\bscotia(bank)?\b/, "Scotiabank"],
  [/\bbmo\b/, "BMO"],
  [/\bcibc\b/, "CIBC"],
  [/\btangerine\b/, "Tangerine"],
  [/\bsimplii\b/, "Simplii"],
  [/\bwealthsimple\b/, "Wealthsimple"],
  [/\beq bank\b/, "EQ Bank"],
  [/\bdesjardins\b/, "Desjardins"],
  [/\bpc financial\b/, "PC Financial"],
  [/\brogers\b/, "Rogers"],
  [/\bneo\b/, "Neo"],
];
const NETWORKS: [RegExp, string][] = [
  [/\bvisa\b/, "Visa"],
  [/\bmastercard\b/, "Mastercard"],
  [/\b(amex|american express)\b/, "Amex"],
];

const CARD_ROWS = /\bpayment.{0,12}thank you\b|\bpaiement.{0,8}merci\b|\bcash advance\b/;
const EVERYDAY_ROWS =
  /\b(payroll|direct deposit|e-?transfer|interac|preauthori[sz]ed|bill payment|atm|abm|nsf)\b/;

const plain = (text: string) =>
  text
    .toLowerCase()
    .replace(/[^a-z0-9]+/g, " ")
    .trim();
const firstMatch = <T>(words: [RegExp, T][], text: string) =>
  words.find(([pattern]) => pattern.test(text))?.[1];

/** What stays the same in a file's name from month to month, or nothing if that says too little. */
export function fileSignature(fileName: string): string | undefined {
  const words = plain(fileName.replace(/\.[a-z]+$/i, ""))
    .replace(/\b(jan|feb|mar|apr|may|jun|jul|aug|sep|sept|oct|nov|dec)[a-z]*\b/g, " ")
    .replace(/\d+/g, " ")
    .replace(
      /\b(statements?|transactions?|download|export|activity|account|history|report|csv|pdf|to|from|copy)\b/g,
      " ",
    )
    .replace(/\s+/g, " ")
    .trim();
  return words.length >= 2 ? words : undefined;
}

function savedNames(): Record<string, string> {
  try {
    const saved: unknown = JSON.parse(localStorage.getItem(STORE) ?? "{}");
    return saved && typeof saved === "object" ? (saved as Record<string, string>) : {};
  } catch {
    return {};
  }
}

/** Remembers on this device where files with such a name went. */
export function rememberFile(fileName: string, accountName: string): void {
  const signature = fileSignature(fileName);
  if (!signature) return;
  try {
    localStorage.setItem(STORE, JSON.stringify({ ...savedNames(), [signature]: accountName }));
  } catch {
    // Without storage we simply guess again next time.
  }
}

export function forgetFiles(): void {
  try {
    localStorage.removeItem(STORE);
  } catch {
    // Nothing was stored.
  }
}

function kindFromRows(preview: Schemas["Preview"]): AccountKind | undefined {
  const cells = preview.sample.flat().map(plain);
  // Some banks print the kind of account beside every row.
  const printed = cells.find((cell) => /^(visa|mastercard|chequing|savings)$/.test(cell));
  if (printed) return firstMatch(KIND_WORDS, printed);
  const names = preview.sample.map((row) => plain(row[preview.description_column ?? 1] ?? ""));
  if (names.some((name) => CARD_ROWS.test(name))) return "credit_card";
  if (names.length > 0 && names.every((name) => /\binterest\b/.test(name))) return "savings";
  if (names.some((name) => EVERYDAY_ROWS.test(name))) return "chequing";
}

/**
 * Works out which account a statement belongs to, so nobody has to sort files first. It goes by
 * where such a file went before, then its name, then its rows, then the top of the page.
 */
export function guessAccount(
  file: { fileName: string; heading?: string; preview: Schemas["Preview"] },
  accounts: Account[],
  remembered = savedNames(),
): Guess {
  const known = (account: Account, sure: boolean): Guess => ({
    accountId: account.id,
    name: account.name,
    kind: account.kind,
    sure,
  });
  const before = remembered[fileSignature(file.fileName) ?? ""];
  const same = accounts.find(({ name }) => name === before);
  if (same) return known(same, true);

  const title = plain(file.fileName.replace(/\.[a-z]+$/i, ""));
  const words = `${title} ${plain(file.heading ?? "")}`;
  const named = accounts.filter(
    ({ name }) => plain(name) && ` ${title} `.includes(` ${plain(name)} `),
  );
  if (named.length === 1) return known(named[0]!, true);

  const found =
    firstMatch(KIND_WORDS, title) ??
    kindFromRows(file.preview) ??
    firstMatch(KIND_WORDS, plain(file.heading ?? ""));
  const kind = found ?? (file.preview.positive_is_spending ? "credit_card" : "chequing");
  const brand = [
    firstMatch(BRANDS, words),
    kind === "credit_card" ? firstMatch(NETWORKS, words) : undefined,
  ].filter((part) => part !== undefined);

  const alike = accounts.filter((account) => account.kind === kind);
  const branded = alike.filter(({ name }) =>
    brand.some((part) => plain(name).includes(plain(part))),
  );
  if (branded.length === 1) return known(branded[0]!, Boolean(found));
  if (alike.length > 0)
    return known(alike[0]!, Boolean(found) && alike.length === 1 && !brand.length);
  const label = kind === "credit_card" && brand.length > 0 ? "" : KIND_LABELS[kind];
  const name = [...brand, brand.length && label.length > 5 ? label.toLowerCase() : label]
    .filter(Boolean)
    .join(" ");
  return { kind, name, sure: Boolean(found) };
}

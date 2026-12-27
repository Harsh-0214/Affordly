import { CategoryIcon, Icon } from "./ui/icon";

/* Small pictures of the product, for the home page. The words beside them say the same thing. */

const FILES = [
  ["Card statement.pdf", "Credit card"],
  ["Chequing March.csv", "Everyday"],
  ["Portfolio screenshot.png", "TFSA"],
] as const;

export function FilesPicture() {
  return (
    <ul aria-hidden className="space-y-2">
      {FILES.map(([name, account]) => (
        <li key={name} className="flex items-center gap-3 rounded-sm bg-canvas p-3">
          <Icon name="file" className="size-5 text-accent" />
          <span className="min-w-0 grow truncate font-semibold">{name}</span>
          <span className="flex shrink-0 items-center gap-1.5 text-sm text-go">
            <Icon name="check" className="size-4" />
            {account}
          </span>
        </li>
      ))}
    </ul>
  );
}

const SHOPS = [
  ["groceries", "Metro", "Groceries"],
  ["transport", "Presto", "Getting around"],
  ["dining", "Pizzeria Libretto", "Eating out"],
] as const;

export function SortPicture() {
  return (
    <ul aria-hidden className="space-y-3">
      {SHOPS.map(([category, shop, name]) => (
        <li key={shop} className="flex items-center gap-3">
          <CategoryIcon category={category} className="bg-white/10 text-marker" />
          <span className="min-w-0 grow truncate font-semibold">{shop}</span>
          <span className="shrink-0 text-sm text-white/80">{name}</span>
        </li>
      ))}
    </ul>
  );
}

const PARTS = ["Safe to spend", "Where it went", "Coming bills", "Goals"];

export function PartsPicture() {
  return (
    <ul aria-hidden className="space-y-2">
      {PARTS.map((name, place) => (
        <li key={name} className="flex items-center gap-3 rounded-sm bg-canvas px-3 py-2.5">
          <span
            className={`flex size-5 items-center justify-center rounded-[6px] ${
              place < 3 ? "bg-action text-on-action" : "bg-well"
            }`}
          >
            {place < 3 && <Icon name="check" className="size-3.5" />}
          </span>
          <span className={place < 3 ? "grow font-semibold" : "grow text-ink-soft"}>{name}</span>
          <Icon name="up" className="size-4 text-ink-soft" />
          <Icon name="down" className="size-4 text-ink-soft" />
        </li>
      ))}
    </ul>
  );
}

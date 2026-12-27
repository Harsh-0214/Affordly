import type { Schemas } from "@/lib/api";
import { longDate } from "@/lib/format";
import { Icon } from "../ui/icon";

/** Days missing in the middle of an account, which usually means a statement was never added. */
export function Gaps({ accounts }: { accounts: Schemas["AccountRead"][] }) {
  const missing = accounts.filter(({ gaps }) => gaps.length > 0);
  if (missing.length === 0) return null;
  return (
    <ul className="space-y-2 rounded-md border border-line bg-surface p-5 text-wait">
      {missing.map(({ id, name, gaps }) => (
        <li key={id} className="flex items-start gap-2">
          <Icon name="clock" className="mt-0.5" />
          <span>
            <strong>{name}</strong> has nothing from{" "}
            {gaps
              .map(({ first_day, last_day }) => `${longDate(first_day)} to ${longDate(last_day)}`)
              .join(", or from ")}
            . You may have missed a statement.
          </span>
        </li>
      ))}
    </ul>
  );
}

import { api, type Schemas } from "@/lib/api";
import { plural } from "@/lib/format";
import { Confirm } from "../ui/confirm";

export function RemoveAccount({
  account,
  close,
  onRemoved,
}: {
  account: Schemas["AccountRead"];
  close: () => void;
  onRemoved?: () => void;
}) {
  const count = account.transaction_count;
  return (
    <Confirm
      title={`Remove ${account.name}`}
      confirmLabel="Remove account"
      action={async () => {
        await api(`/accounts/${account.id}`, "DELETE");
        onRemoved?.();
      }}
      close={close}
    >
      {count > 0
        ? `Remove this account and its ${plural(count, "transaction")}? You can import the file again later.`
        : "Remove this account from Affordly? Nothing changes at your bank."}
    </Confirm>
  );
}

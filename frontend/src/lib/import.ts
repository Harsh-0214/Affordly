import type { GroupId } from "./accounts";
import type { Schemas } from "./api";
import type { PdfStatement } from "./pdf/statement";

export type Mapping = Schemas["Mapping"];

/** Files waiting for the same account. A new account has no ID until something is imported. */
export type Slot = {
  key: string;
  group: GroupId;
  name: string;
  kind: Schemas["AccountKind"];
  isNew: boolean;
};

export type StatementFile = {
  id: string;
  slot: string;
  fileName: string;
  content?: string;
  preview?: Schemas["Preview"];
  balanceCheck?: PdfStatement["balanceCheck"];
  missed?: string[];
  closing?: PdfStatement["closing"];
  isPdf?: boolean;
  mapping?: Mapping;
  /** How the server reads the file with this mapping. Missing while it is being read. */
  check?: Schemas["ImportCheck"];
  error?: string;
  summary?: Schemas["ImportSummary"];
};

/**
 * The kind of account settles what plus and minus mean, so nobody has to be asked. Banks show
 * money leaving an account as a minus. Cards differ, so there we go by what most rows are.
 */
export function firstMapping(preview: Schemas["Preview"], group: GroupId): Mapping {
  const isSplit = preview.out_column != null && preview.in_column != null;
  const [format] = preview.date_formats;
  return {
    has_header: preview.has_header,
    date_column: preview.date_column ?? 0,
    description_column: preview.description_column ?? 1,
    date_format: preview.date_formats.length === 1 && format ? format.value : "",
    amount_column: isSplit ? null : (preview.amount_column ?? 2),
    out_column: isSplit ? preview.out_column : null,
    in_column: isSplit ? preview.in_column : null,
    positive_is_spending: !isSplit && group === "owed" && preview.positive_is_spending,
  };
}

/** Turns money out into money in, and the other way round. */
export function swapDirection(mapping: Mapping): Mapping {
  return mapping.amount_column == null
    ? { ...mapping, out_column: mapping.in_column, in_column: mapping.out_column }
    : { ...mapping, positive_is_spending: !mapping.positive_is_spending };
}

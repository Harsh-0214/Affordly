export const MAX_FILE_BYTES = 2_000_000;

/** Many Canadian banks still export in the older Windows encoding, so try UTF-8 first, then that. */
export function decodeStatement(bytes: ArrayBuffer): string {
  try {
    return new TextDecoder("utf-8", { fatal: true }).decode(bytes);
  } catch {
    return new TextDecoder("windows-1252").decode(bytes);
  }
}

/** A plain-language reason the file cannot be used, or null if it looks fine. */
export function fileProblem(file: { name: string; size: number }): string | null {
  if (!/\.(csv|txt)$/i.test(file.name)) {
    return "That is not a CSV file. In your bank's download options, choose CSV or spreadsheet.";
  }
  if (file.size > MAX_FILE_BYTES) return "That file is too big. The limit is 2 MB.";
  if (file.size === 0) return "That file is empty.";
  return null;
}

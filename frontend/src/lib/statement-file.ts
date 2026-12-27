const MAX_FILE_BYTES = 2_000_000;
/** A PDF is read in the browser, so only the small table from it is sent. */
const MAX_PDF_BYTES = 15_000_000;

export const isPdf = (file: { name: string }) => /\.pdf$/i.test(file.name);

/** A picture of a broker's app, which holds investments and not transactions. */
export const isPicture = (file: { name: string }) =>
  /\.(png|jpe?g|webp|heic|heif)$/i.test(file.name);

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
  if (!isPdf(file) && !/\.(csv|txt)$/i.test(file.name)) {
    return "That is not a CSV or PDF file. In your bank's download options, choose one of those.";
  }
  if (isPdf(file) && file.size > MAX_PDF_BYTES) return "That PDF is too big. The limit is 15 MB.";
  if (!isPdf(file) && file.size > MAX_FILE_BYTES) return "That file is too big. The limit is 2 MB.";
  if (file.size === 0) return "That file is empty.";
  return null;
}

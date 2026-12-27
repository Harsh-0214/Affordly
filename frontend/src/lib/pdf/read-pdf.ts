import type { Word } from "./page-text";
import { PdfProblem, type PdfStatement, readStatement } from "./statement";

const MAX_PAGES = 60;
const HEADING_WORDS = 150;

/** Pieces can hold several words, so each word's place is worked out from its share of the width. */
function splitWords(text: string, left: number, width: number, bottom: number, size: number) {
  const perLetter = width / text.length;
  return [...text.matchAll(/\S+/g)].map((match): Word => ({
    text: match[0],
    left: left + match.index * perLetter,
    right: left + (match.index + match[0].length) * perLetter,
    bottom,
    size,
  }));
}

/**
 * Reads a PDF inside the browser. The file itself is never sent anywhere, and neither is its
 * heading, which only helps to tell what sort of account it is about.
 */
export async function readPdf(
  bytes: ArrayBuffer,
  today: string,
): Promise<PdfStatement & { heading: string }> {
  const pdfjs = await import("pdfjs-dist/legacy/build/pdf.mjs");
  pdfjs.GlobalWorkerOptions.workerSrc = new URL(
    "pdfjs-dist/legacy/build/pdf.worker.min.mjs",
    import.meta.url,
  ).toString();
  const task = pdfjs.getDocument({ data: bytes, verbosity: pdfjs.VerbosityLevel.ERRORS });
  try {
    const document = await task.promise;
    if (document.numPages > MAX_PAGES) {
      throw new PdfProblem(
        `That PDF has more than ${MAX_PAGES} pages. Import one statement at a time.`,
      );
    }
    const pages: Word[][] = [];
    for (let number = 1; number <= document.numPages; number++) {
      const page = await document.getPage(number);
      const { items } = await page.getTextContent();
      pages.push(
        items.flatMap((item) => {
          if (!("str" in item) || !item.str.trim()) return [];
          const [, slant, , , left, bottom] = item.transform as number[];
          // Text printed sideways in the margin is never part of the table.
          if (slant || left === undefined || bottom === undefined) return [];
          return splitWords(item.str, left, item.width, bottom, item.height);
        }),
      );
    }
    const heading = (pages[0] ?? []).slice(0, HEADING_WORDS).map(({ text }) => text);
    return { ...readStatement(pages, today), heading: heading.join(" ") };
  } catch (error) {
    if (error instanceof PdfProblem) throw error;
    if (error instanceof Error && error.name === "PasswordException") {
      throw new PdfProblem(
        "That PDF is locked with a password. Open it, print it to a new PDF, and choose that one.",
      );
    }
    throw new PdfProblem(
      "We could not open that PDF. It may be damaged. Try downloading it again.",
    );
  } finally {
    await task.destroy();
  }
}

import type { PSM, Worker } from "tesseract.js";
import {
  emptyCells,
  type FoundPortfolio,
  numberWords,
  parsePortfolio,
  type PictureWord,
  sameNumber,
  tickerWords,
} from "./parse";

export class PictureProblem extends Error {}

const MAX_BYTES = 15_000_000;
/** Small text reads best at about this width. */
const GOOD_WIDTH = 1800;
const MAX_PIXELS = 12_000_000;

/** Dark text on white, large enough to read. Many broker apps use a dark screen. */
async function prepare(file: File): Promise<HTMLCanvasElement> {
  let picture: ImageBitmap;
  try {
    picture = await createImageBitmap(file);
  } catch {
    throw new PictureProblem(
      "This browser cannot open that picture. Save it as a PNG or JPG and try again.",
    );
  }
  const { width, height } = picture;
  // Whole steps keep the edges of the letters even.
  const scale = Math.min(
    Math.ceil(GOOD_WIDTH / width),
    3,
    Math.sqrt(MAX_PIXELS / (width * height)),
  );
  const canvas = document.createElement("canvas");
  canvas.width = Math.round(width * scale);
  canvas.height = Math.round(height * scale);
  const context = canvas.getContext("2d", { willReadFrequently: true })!;
  context.imageSmoothingQuality = "high";
  context.drawImage(picture, 0, 0, canvas.width, canvas.height);
  picture.close();
  const pixels = context.getImageData(0, 0, canvas.width, canvas.height);
  const { data } = pixels;
  let total = 0;
  for (let i = 0; i < data.length; i += 4) {
    const light = 0.299 * data[i]! + 0.587 * data[i + 1]! + 0.114 * data[i + 2]!;
    data[i] = data[i + 1] = data[i + 2] = light;
    total += light;
  }
  if (total / (data.length / 4) < 110) {
    for (let i = 0; i < data.length; i += 4) {
      data[i] = data[i + 1] = data[i + 2] = 255 - data[i]!;
    }
  }
  context.putImageData(pixels, 0, 0);
  return canvas;
}

async function readWords(worker: Worker, canvas: HTMLCanvasElement): Promise<PictureWord[]> {
  const { data } = await worker.recognize(canvas, {}, { blocks: true });
  return (data.blocks ?? [])
    .flatMap(({ paragraphs }) => paragraphs)
    .flatMap(({ lines }) => lines)
    .flatMap(({ words }) => words)
    .map(({ text, bbox }) => ({
      text,
      left: bbox.x0,
      right: bbox.x1,
      top: bbox.y0,
      bottom: bbox.y1,
    }));
}

/** Reads each word again on its own, with only the letters it can have. */
async function reread(
  worker: Worker,
  canvas: HTMLCanvasElement,
  words: PictureWord[],
  mode: PSM,
  letters: string,
): Promise<Map<PictureWord, string>> {
  await worker.setParameters({ tessedit_pageseg_mode: mode, tessedit_char_whitelist: letters });
  const read = new Map<PictureWord, string>();
  const edge = 6;
  for (const word of words) {
    const left = Math.max(0, word.left - edge);
    const top = Math.max(0, word.top - edge);
    const rectangle = {
      left,
      top,
      width: Math.min(canvas.width, word.right + edge) - left,
      height: Math.min(canvas.height, word.bottom + edge) - top,
    };
    read.set(word, (await worker.recognize(canvas, { rectangle })).data.text.trim());
  }
  return read;
}

/** Reads the holdings in a picture, inside the browser. The picture is never sent anywhere. */
export async function readPortfolio(file: File): Promise<FoundPortfolio> {
  if (file.size > MAX_BYTES)
    throw new PictureProblem("That picture is too big. The limit is 15 MB.");
  const canvas = await prepare(file);
  const { createWorker, OEM, PSM: Mode } = await import("tesseract.js");
  let worker: Awaited<ReturnType<typeof createWorker>> | undefined;
  try {
    worker = await createWorker("eng", OEM.LSTM_ONLY, {
      workerPath: "/ocr/worker.min.js",
      corePath: "/ocr",
      langPath: "/ocr",
      workerBlobURL: false,
    });
    // Read as one block, a table keeps every cell. Read as scattered words, some go missing.
    await worker.setParameters({ tessedit_pageseg_mode: Mode.SINGLE_BLOCK });
    const block = await readWords(worker, canvas);
    if (tickerWords(block).length > 0) {
      // Bold tickers beside a logo are easily misread. Alone, and in capitals only, they are not.
      const capitals = "ABCDEFGHIJKLMNOPQRSTUVWXYZ.-";
      const tickers = await reread(worker, canvas, tickerWords(block), Mode.SINGLE_WORD, capitals);
      const digits = "0123456789.,$";
      const numbers = await reread(worker, canvas, numberWords(block), Mode.SINGLE_LINE, digits);
      const missed = await reread(worker, canvas, emptyCells(block), Mode.SINGLE_LINE, digits);
      // Read only once, so the person is asked to check them.
      const found = [...missed].map(([word, text]) => ({ ...word, text, unsure: true }));
      return parsePortfolio([
        ...block.map((word) => {
          const ticker = tickers.get(word);
          // A reading of a different length lost or made up a letter.
          if (ticker?.length === word.text.length) return { ...word, text: ticker };
          const number = numbers.get(word);
          const isMisread = number !== undefined && !sameNumber(number, word.text);
          return { ...word, unsure: isMisread || ticker !== undefined };
        }),
        ...found,
      ]);
    }
    // The cards in a phone app are the other way around.
    await worker.setParameters({ tessedit_pageseg_mode: Mode.SPARSE_TEXT });
    const scattered = parsePortfolio(await readWords(worker, canvas));
    const together = parsePortfolio(block);
    return together.holdings.length > scattered.holdings.length ? together : scattered;
  } catch {
    throw new PictureProblem("We could not read that picture. Try again, or type the rows in.");
  } finally {
    await worker?.terminate();
  }
}

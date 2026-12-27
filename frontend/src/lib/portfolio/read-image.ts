import type { PictureWord } from "./parse";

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
  const scale = Math.min(
    Math.max(1, GOOD_WIDTH / width),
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

/** Reads the words in a picture, inside the browser. The picture is never sent anywhere. */
export async function readPicture(file: File): Promise<PictureWord[]> {
  if (file.size > MAX_BYTES)
    throw new PictureProblem("That picture is too big. The limit is 15 MB.");
  const canvas = await prepare(file);
  const { createWorker, OEM, PSM } = await import("tesseract.js");
  let worker: Awaited<ReturnType<typeof createWorker>> | undefined;
  try {
    worker = await createWorker("eng", OEM.LSTM_ONLY, {
      workerPath: "/ocr/worker.min.js",
      corePath: "/ocr",
      langPath: "/ocr",
      workerBlobURL: false,
    });
    await worker.setParameters({ tessedit_pageseg_mode: PSM.SPARSE_TEXT });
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
  } catch {
    throw new PictureProblem("We could not read that picture. Try again, or type the rows in.");
  } finally {
    await worker?.terminate();
  }
}

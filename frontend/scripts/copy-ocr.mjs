/** Puts the text reader for screenshots in public/ocr, so it is served from our own site. */
import { cpSync, mkdirSync } from "node:fs";
import { dirname, join } from "node:path";
import { createRequire } from "node:module";
import { fileURLToPath } from "node:url";

const require = createRequire(import.meta.url);
const folder = (name) => dirname(require.resolve(`${name}/package.json`));
const target = join(dirname(fileURLToPath(import.meta.url)), "../public/ocr");
mkdirSync(target, { recursive: true });

const core = folder("tesseract.js-core");
for (const [from, file] of [
  [join(folder("tesseract.js"), "dist"), "worker.min.js"],
  // The browser picks the fastest of these that it can run.
  [core, "tesseract-core-lstm.wasm.js"],
  [core, "tesseract-core-simd-lstm.wasm.js"],
  [core, "tesseract-core-relaxedsimd-lstm.wasm.js"],
  [join(folder("@tesseract.js-data/eng"), "4.0.0_best_int"), "eng.traineddata.gz"],
]) {
  cpSync(join(from, file), join(target, file));
}

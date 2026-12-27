/* The app in any colour. Each token keeps how light or dark it is today and takes on the picked
   hue and strength, so whatever could be read before can still be read. */

type Pair = readonly [light: string, dark: string];

/** The colours that follow the pick, exactly as globals.css has them. A test keeps the two alike. */
export const TODAY = {
  accent: ["#08703f", "#62e391"],
  tint: ["#dcf6e5", "#1d3528"],
  "tint-deep": ["#c3edd2", "#28493a"],
  action: ["#10231a", "#62e391"],
  "action-deep": ["#1f4331", "#93efb4"],
  "on-action": ["#ffffff", "#0a1c12"],
  chart: ["#149957", "#62e391"],
  "share-1": ["#0c3b26", "#c9f7da"],
  "share-2": ["#0f6b41", "#8bebae"],
  "share-3": ["#149957", "#62e391"],
  "share-4": ["#45c97f", "#35b86b"],
  "share-5": ["#8be3ad", "#1f7a46"],
  "share-6": ["#cbeed8", "#1c5236"],
  "on-share-big": ["#ffffff", "#0a1c12"],
  "on-share-small": ["#0a1c12", "#ffffff"],
  slab: ["#62e391", "#62e391"],
  "on-slab": ["#0a1c12", "#0a1c12"],
  "on-slab-soft": ["#1b4a30", "#1b4a30"],
  night: ["#10231a", "#1b2a22"],
  "night-soft": ["#2a4a3a", "#2a4a3a"],
  marker: ["#62e391", "#62e391"],
} as const satisfies Record<string, Pair>;

export type Token = keyof typeof TODAY;
export type Palette = Record<`--color-${Token}`, string>;

/** The green the app comes in, which is where the wheel starts. */
export const GREEN = TODAY.slab[0];

type Three = [number, number, number];

const toLinear = (part: number) =>
  part <= 0.04045 ? part / 12.92 : ((part + 0.055) / 1.055) ** 2.4;
const fromLinear = (part: number) =>
  part <= 0.0031308 ? part * 12.92 : 1.055 * part ** (1 / 2.4) - 0.055;

function channels(hex: string): Three {
  const value = parseInt(hex.slice(1), 16);
  return [value >> 16, (value >> 8) & 255, value & 255];
}

const toHex = (parts: Three) =>
  `#${parts.map((part) => part.toString(16).padStart(2, "0")).join("")}`;

const brightness = ([r, g, b]: Three) => 0.2126 * r + 0.7152 * g + 0.0722 * b;

/** How light a colour is, the way WCAG measures it for contrast. */
export function luminance(hex: string): number {
  return brightness(channels(hex).map((part) => toLinear(part / 255)) as Three);
}

/** Chroma and hue in OKLCH, where the same chroma looks about as strong in every hue. */
function chromaAndHue(hex: string): { chroma: number; hue: number } {
  const [r, g, b] = channels(hex).map((part) => toLinear(part / 255)) as Three;
  const l = Math.cbrt(0.4122214708 * r + 0.5363325363 * g + 0.0514459929 * b);
  const m = Math.cbrt(0.2119034982 * r + 0.6806995451 * g + 0.1073969566 * b);
  const s = Math.cbrt(0.0883024619 * r + 0.2817188376 * g + 0.6299787005 * b);
  const a = 1.9779984951 * l - 2.428592205 * m + 0.4505937099 * s;
  const c = 0.0259040371 * l + 0.7827717662 * m - 0.808675766 * s;
  return { chroma: Math.hypot(a, c), hue: Math.atan2(c, a) };
}

/** OKLCH to linear RGB. Parts outside 0 to 1 mean no screen can show it. */
function linearRgb(lightness: number, chroma: number, hue: number): Three {
  const a = chroma * Math.cos(hue);
  const b = chroma * Math.sin(hue);
  const l = (lightness + 0.3963377774 * a + 0.2158037573 * b) ** 3;
  const m = (lightness - 0.1055613458 * a - 0.0638541728 * b) ** 3;
  const s = (lightness - 0.0894841775 * a - 1.291485548 * b) ** 3;
  return [
    4.0767416621 * l - 3.3077115913 * m + 0.2309699292 * s,
    -1.2684380046 * l + 2.6097574011 * m - 0.3413193965 * s,
    -0.0041960863 * l - 0.7034186147 * m + 1.707614701 * s,
  ];
}

/** Halves the range until it closes in on the last value that passes. */
function lastThat(passes: (value: number) => boolean, low: number, high: number): number {
  for (let step = 0; step < 18; step++) {
    const middle = (low + high) / 2;
    if (passes(middle)) low = middle;
    else high = middle;
  }
  return low;
}

/** From here up, black text is easier to read on a colour than white text. */
const MIDDLE = 0.179;

/** Rounding to a hex colour shifts it a little, so this takes the nearest neighbour that is no
    closer to the middle. That way rounding can only ever add contrast. */
function nearestHex(linear: Three, target: number): string {
  const [r, g, b] = linear.map((part) =>
    Math.round(fromLinear(Math.min(Math.max(part, 0), 1)) * 255),
  ) as Three;
  let best = toHex([r, g, b]);
  let miss = Infinity;
  for (const red of [r - 1, r, r + 1])
    for (const green of [g - 1, g, g + 1])
      for (const blue of [b - 1, b, b + 1]) {
        if (Math.min(red, green, blue) < 0 || Math.max(red, green, blue) > 255) continue;
        const hex = toHex([red, green, blue]);
        const off = target > MIDDLE ? luminance(hex) - target : target - luminance(hex);
        if (off >= 0 && off < miss) [best, miss] = [hex, off];
      }
  return best;
}

/** The colour of this hue with exactly this luminance, as strong as asked or as a screen allows. */
function atLuminance(target: number, chroma: number, hue: number): string {
  const matched = (strength: number) =>
    linearRgb(
      lastThat((l) => brightness(linearRgb(l, strength, hue)) < target, 0, 1.2),
      strength,
      hue,
    );
  const shows = (strength: number) =>
    matched(strength).every((part) => part > -0.0005 && part < 1.0005);
  return nearestHex(matched(shows(chroma) ? chroma : lastThat(shows, 0, chroma)), target);
}

/** A spot on the wheel: hue in degrees, strength from 0 in the middle to 100 at the edge. */
export type Spot = { hue: number; strength: number };

export function spotOf(hex: string): Spot {
  const [r, g, b] = channels(hex);
  const top = Math.max(r, g, b);
  const range = top - Math.min(r, g, b);
  if (range === 0) return { hue: 0, strength: 0 };
  const sixth = top === r ? (g - b) / range : top === g ? 2 + (b - r) / range : 4 + (r - g) / range;
  return {
    hue: Math.round(sixth * 60 + 360) % 360,
    strength: Math.round((range / top) * 100),
  };
}

/** The colour the wheel shows at a spot. */
export function hexAt({ hue, strength }: Spot): string {
  const part = (offset: number) => {
    const turn = (offset + hue / 60) % 6;
    const share = Math.max(0, Math.min(turn, 4 - turn, 1));
    return Math.round(255 * (1 - (strength / 100) * share));
  };
  return toHex([part(5), part(3), part(1)]);
}

const USUAL = spotOf(GREEN).strength;

/** The bright green has contrast to spare, so a bold pick can move it towards where that hue is at
    its fullest. Without this, red would only ever be pale pink, and yellow would be mustard. */
const BRIGHT_RANGE = { low: 0.46, high: 0.78 };

function brightLuminance({ hue, strength }: Spot): number {
  const usual = luminance(GREEN);
  const boldness = Math.max(0, (strength - USUAL) / (100 - USUAL));
  const fullest = luminance(hexAt({ hue, strength: 100 }));
  const wanted = Math.min(Math.max(fullest, BRIGHT_RANGE.low), BRIGHT_RANGE.high);
  return usual + (wanted - usual) * boldness;
}

export function coloursFor(hex: string): Record<Token, Pair> {
  const spot = spotOf(hex);
  const { hue } = chromaAndHue(hex);
  const bright = brightLuminance(spot);

  function recolour(token: Token, today: string): string {
    const target = luminance(today);
    const { chroma } = chromaAndHue(today);
    if (chroma < 0.001) return today;
    const strength = chroma * (spot.strength / USUAL);
    // The parts of a whole stay a row from strong to faint, so that one keeps its place.
    if (today === GREEN && token !== "share-3") return atLuminance(bright, strength, hue);
    if (token === "on-slab-soft") {
      // Small text on the slab moves with it, so the two stay as far apart as they are today.
      const moved = ((target + 0.05) * (bright + 0.05)) / (luminance(GREEN) + 0.05) - 0.05;
      return atLuminance(Math.min(target, moved), strength, hue);
    }
    return atLuminance(target, strength, hue);
  }

  return Object.fromEntries(
    Object.entries(TODAY).map(([token, pair]) => [
      token,
      pair.map((today) => recolour(token as Token, today)),
    ]),
  ) as unknown as Record<Token, Pair>;
}

/** The CSS variables that put the whole app in this colour, in light and in dark. */
export function paletteFor(hex: string): Palette {
  return Object.fromEntries(
    Object.entries(coloursFor(hex)).map(([token, [light, dark]]) => [
      `--color-${token}`,
      light === dark ? light : `light-dark(${light}, ${dark})`,
    ]),
  ) as Palette;
}

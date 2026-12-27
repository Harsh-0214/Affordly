import { readFileSync } from "node:fs";
import { describe, expect, test } from "vitest";
import {
  coloursFor,
  GREEN,
  hexAt,
  luminance,
  paletteFor,
  spotOf,
  TODAY,
  type Token,
} from "./palette";
import { parseColour } from "./theme-cookie";

const css = readFileSync(new URL("../app/globals.css", import.meta.url), "utf8");

/** Every colour in globals.css, as its light value and its dark one. */
const CSS = Object.fromEntries(
  [...css.matchAll(/--color-([\w-]+): (?:light-dark\((#\w{6}), (#\w{6})\)|(#\w{6}));/g)].map(
    ([, name, light, dark, both]) => [name!, [light ?? both!, dark ?? both!] as const],
  ),
);

const WHITE = ["#ffffff", "#ffffff"] as const;
type Colours = Record<string, readonly [string, string]>;

const contrast = (one: string, other: string) => {
  const [low, high] = [luminance(one), luminance(other)].sort((a, b) => a - b) as [number, number];
  return (high + 0.05) / (low + 0.05);
};

/** Paints a see-through colour over a solid one. */
function over(top: string, share: number, below: string): string {
  const parts = [1, 3, 5].map((at) => {
    const [a, b] = [top, below].map((hex) => parseInt(hex.slice(at, at + 2), 16)) as [
      number,
      number,
    ];
    return Math.round(a * share + b * (1 - share))
      .toString(16)
      .padStart(2, "0");
  });
  return `#${parts.join("")}`;
}

/** What is drawn on what, wherever a recoloured token is involved. */
const TEXT: [text: string, behind: string][] = [
  ...["surface", "canvas", "tint", "tint-deep"].map((on): [string, string] => ["accent", on]),
  ...["tint", "tint-deep"].flatMap((on): [string, string][] => [
    ["ink", on],
    ["ink-soft", on],
    ["go", on],
  ]),
  ["on-action", "action"],
  ["on-action", "action-deep"],
  ["on-share-big", "share-1"],
  ["on-share-big", "share-2"],
  ["on-share-big", "share-3"],
  ["on-slab", "share-4"],
  ["on-share-small", "share-5"],
  ["on-share-small", "share-6"],
  ["on-slab", "slab"],
  ["on-slab-soft", "slab"],
  ["on-slab", "slab+10"],
  ["on-slab", "slab+12"],
  ["on-slab", "slab+20"],
  ["on-slab-soft", "slab+10"],
  ["white", "on-slab"],
  ["white", "on-slab-soft"],
  ["white", "night"],
  ["white", "night-soft"],
  ["stop-soft", "night"],
  ["stop-soft", "night-soft"],
  ["marker", "night"],
  ["marker", "night-soft"],
  ["marker", "night+white"],
  ["night", "marker"],
  ["on-slab", "marker"],
];
const GRAPHICS: [string, string][] = [
  ...["surface", "canvas", "well"].flatMap((on): [string, string][] => [
    ["accent", on],
    ["action", on],
    ["chart", on],
    ["night", on],
  ]),
  ["ink", "tint"],
  ["line-strong", "tint"],
  ["marker", "night"],
  ["marker", "night-soft"],
  ["on-slab", "slab"],
  ["slab", "on-slab"],
];

function find(name: string, colours: Colours, mode: 0 | 1): string {
  const of = (token: string) => (token === "white" ? WHITE : colours[token]!)[mode];
  if (name === "night+white") return over("#ffffff", 0.1, of("night"));
  const [base, share] = name.split("+") as [string, string?];
  return share ? over(of("on-slab"), Number(share) / 100, of(base)) : of(base);
}

const SPOTS = [0, 50, 100].flatMap((strength) =>
  Array.from({ length: 72 }, (_, step) => ({ hue: step * 5, strength })),
);

describe("the palette", () => {
  test("starts from the very colours in globals.css", () => {
    for (const [token, pair] of Object.entries(TODAY)) expect(CSS[token], token).toEqual(pair);
  });

  test("never touches the colours that carry a meaning, or the page itself", () => {
    const changed = Object.keys(paletteFor("#ff0000"));
    for (const name of Object.keys(CSS)) {
      expect(changed.includes(`--color-${name}`), name).toBe(name in TODAY);
    }
    const fixed = ["canvas", "surface", "well", "ink", "ink-soft", "line", "line-strong", "out"];
    fixed.push("go", "go-pale", "in", "wait", "wait-pale", "stop", "stop-pale", "on-stop");
    for (const name of fixed) {
      expect(CSS[name], name).toBeDefined();
      expect(name in TODAY, name).toBe(false);
    }
  });

  test.each([
    ["light", 0],
    ["dark", 1],
  ] as const)("stays as easy to read in every colour, in %s", (_, mode) => {
    const lost: string[] = [];
    for (const spot of SPOTS) {
      const colours: Colours = { ...CSS, ...coloursFor(hexAt(spot)) };
      for (const [pairs, least] of [
        [TEXT, 4.5],
        [GRAPHICS, 3],
      ] as const) {
        for (const [front, behind] of pairs) {
          if (contrast(find(front, CSS, mode), find(behind, CSS, mode)) < least) continue;
          const now = contrast(find(front, colours, mode), find(behind, colours, mode));
          if (now < least) {
            lost.push(`${front} on ${behind} at ${JSON.stringify(spot)}: ${now.toFixed(3)}`);
          }
        }
      }
    }
    expect(lost).toEqual([]);
  });

  test("keeps how light each colour is, apart from the bright green and the text on it", () => {
    for (const spot of SPOTS) {
      for (const [token, pair] of Object.entries(coloursFor(hexAt(spot)))) {
        pair.forEach((hex, mode) => {
          const today = TODAY[token as Token][mode]!;
          if (token === "on-slab-soft" || (today === GREEN && token !== "share-3")) return;
          expect(contrast(hex, today), `${token} at ${JSON.stringify(spot)}`).toBeLessThan(1.02);
        });
      }
    }
  });

  test("the middle of the wheel is grey, and picking our own green changes next to nothing", () => {
    for (const pair of Object.values(coloursFor("#ffffff"))) {
      for (const hex of pair) {
        const parts = [1, 3, 5].map((at) => parseInt(hex.slice(at, at + 2), 16));
        expect(Math.max(...parts) - Math.min(...parts), hex).toBeLessThanOrEqual(2);
      }
    }
    expect(contrast(coloursFor(GREEN).slab[0], GREEN)).toBeLessThan(1.01);
  });

  test("a bold pick keeps its own colour on the slab", () => {
    const hueOf = (hex: string) => spotOf(coloursFor(hex).slab[0]).hue;
    for (const hue of [0, 30, 55, 200, 280, 320]) {
      const off = Math.abs(hueOf(hexAt({ hue, strength: 100 })) - hue);
      expect(Math.min(off, 360 - off), `${hue}`).toBeLessThan(25);
    }
  });
});

test("a spot on the wheel survives being kept as a hex colour", () => {
  for (const strength of [30, 60, 100]) {
    for (let hue = 0; hue < 360; hue += 7) {
      const back = spotOf(hexAt({ hue, strength }));
      const off = Math.abs(back.hue - hue);
      expect(Math.min(off, 360 - off)).toBeLessThanOrEqual(1);
      expect(back.strength).toBe(strength);
    }
  }
  expect(hexAt({ hue: 0, strength: 100 })).toBe("#ff0000");
  expect(hexAt({ hue: 240, strength: 100 })).toBe("#0000ff");
  expect(hexAt({ hue: 77, strength: 0 })).toBe("#ffffff");
});

test("only a plain hex colour is taken from the cookie", () => {
  expect(parseColour("#8a2be2")).toBe("#8a2be2");
  const bad = ["", "red", "#fff", "#8A2BE2", "#8a2be2;}", "#8a2be2\n", "url(x)", "8a2be2"];
  for (const value of [undefined, ...bad]) expect(parseColour(value)).toBeUndefined();
});

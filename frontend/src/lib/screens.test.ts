import { describe, expect, test } from "vitest";
import { cut, restingPlace, screenAt } from "./screens";

const blocks = (...tops: number[]) => tops.map((top) => ({ top, name: `at ${top}` }));

describe("cutting a page into screens", () => {
  test("each holds as many whole blocks as fit", () => {
    const screens = cut(blocks(20, 300, 700, 1100, 1500), 800, 2300);
    expect(screens.map(({ top }) => top)).toEqual([0, 700, 1500]);
    expect(screens.map(({ end }) => end)).toEqual([700, 1500, 2300]);
  });

  test("a tall block gets a screen of its own, and the last one stops at the end", () => {
    const screens = cut(blocks(0, 400, 3000), 800, 3400);
    expect(screens.map(({ top }) => top)).toEqual([0, 400, 2600]);
  });

  test("a page that nearly fits is left alone", () => {
    expect(cut(blocks(0, 500), 800, 900)).toEqual([]);
    expect(cut([], 0, 900)).toEqual([]);
  });
});

describe("coming to rest", () => {
  const screens = cut(blocks(0, 700, 1500, 3800), 800, 4600);

  test("a small push goes to the next one, either way", () => {
    expect(restingPlace(screens, 0, 120, 800)).toBe(700);
    expect(restingPlace(screens, 700, 600, 800)).toBe(0);
    expect(restingPlace(screens, 0, 760, 800)).toBe(700);
  });

  test("a tall one is free to read, and is entered from its end on the way up", () => {
    expect(restingPlace(screens, 1500, 2200, 800)).toBeUndefined();
    expect(restingPlace(screens, 2900, 3100, 800)).toBe(3800);
    expect(restingPlace(screens, 3800, 3700, 800)).toBe(3000);
  });

  test("no move, no pull", () => {
    expect(restingPlace(screens, 700, 700, 800)).toBeUndefined();
    expect(restingPlace([], 0, 500, 800)).toBeUndefined();
  });

  test("knows which one is on the screen", () => {
    expect([0, 699, 700, 2000, 3800].map((y) => screenAt(screens, y))).toEqual([0, 1, 1, 2, 3]);
  });
});

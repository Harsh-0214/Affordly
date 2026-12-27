import { describe, expect, it } from "vitest";
import { earlierTurns, listOf, type Turn } from "./turns";

function turn(question: string, status: Turn["reply"]["status"] = "answered"): Turn {
  return {
    question,
    reply: { status, text: `About ${question}`, lessons: [], unchecked: [], why_built_in: null },
  };
}

describe("earlierTurns", () => {
  it("keeps the last four real answers, oldest first", () => {
    const turns = [
      ..."abcde".split("").map((letter) => turn(letter)),
      turn("weather", "off_topic"),
    ];
    expect(earlierTurns(turns).map(({ question }) => question)).toEqual(["b", "c", "d", "e"]);
    expect(earlierTurns([turn("a")])).toEqual([{ question: "a", answer: "About a" }]);
  });
});

describe("listOf", () => {
  it("reads like a sentence", () => {
    expect(listOf(["$5"])).toBe("$5");
    expect(listOf(["$5", "3%"])).toBe("$5 and 3%");
    expect(listOf(["1", "2", "3", "4", "5"])).toBe("1, 2, 3 and 2 others");
  });
});

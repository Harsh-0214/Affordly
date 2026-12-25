import { expect, it } from "vitest";
import { decodeStatement, fileProblem } from "./statement-file";

it("reads UTF-8 and older Windows files", () => {
  expect(decodeStatement(new TextEncoder().encode("MÉTRO").buffer as ArrayBuffer)).toBe("MÉTRO");
  expect(decodeStatement(new Uint8Array([0x4d, 0xc9, 0x54]).buffer)).toBe("MÉT");
});

it("explains why a file cannot be used", () => {
  expect(fileProblem({ name: "march.csv", size: 10 })).toBeNull();
  expect(fileProblem({ name: "march.xlsx", size: 10 })).toMatch(/CSV or PDF/);
  expect(fileProblem({ name: "march.csv", size: 3_000_000 })).toMatch(/too big/);
  expect(fileProblem({ name: "march.PDF", size: 3_000_000 })).toBeNull();
  expect(fileProblem({ name: "march.pdf", size: 16_000_000 })).toMatch(/too big/);
  expect(fileProblem({ name: "march.csv", size: 0 })).toMatch(/empty/);
});

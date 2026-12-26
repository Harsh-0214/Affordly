import { afterEach, expect, test, vi } from "vitest";
import { ApiError, apiLines } from "./api";

function reply(chunks: string[], status = 200) {
  const body = new ReadableStream({
    start(controller) {
      const encoder = new TextEncoder();
      for (const chunk of chunks) controller.enqueue(encoder.encode(chunk));
      controller.close();
    },
  });
  vi.stubGlobal("fetch", async () => new Response(body, { status }));
}

async function read() {
  const lines: unknown[] = [];
  for await (const line of apiLines("/ask", {})) lines.push(line);
  return lines;
}

afterEach(() => vi.unstubAllGlobals());

test("lines are read however the network cuts them", async () => {
  reply(['{"a":', '1}\n{"b":2}\n{"c"', ":3}\n"]);
  expect(await read()).toEqual([{ a: 1 }, { b: 2 }, { c: 3 }]);
});

test("a refused request is an ordinary error", async () => {
  reply(['{"error":{"code":"too_many_requests","message":"Wait."}}'], 429);
  await expect(read()).rejects.toMatchObject({ status: 429, message: "Wait." });
});

test("a broken line is an error, not a crash", async () => {
  reply(["{oops\n"]);
  await expect(read()).rejects.toBeInstanceOf(ApiError);
});

import type { components } from "./api-types";

export type Schemas = components["schemas"];

export class ApiError extends Error {
  constructor(
    readonly status: number,
    readonly code: string,
    message: string,
    readonly fields: Record<string, string> = {},
  ) {
    super(message);
  }
}

const OFFLINE = "We could not reach Affordly. Check your connection and try again.";

async function toError(response: Response): Promise<ApiError> {
  try {
    const { error } = await response.json();
    return new ApiError(response.status, error.code, error.message, error.fields);
  } catch {
    return new ApiError(
      response.status,
      "server_error",
      "Something broke on our side. Please try again.",
    );
  }
}

async function send(path: string, init?: RequestInit): Promise<Response> {
  let response: Response;
  try {
    response = await fetch(`/api${path}`, init);
  } catch {
    throw new ApiError(0, "offline", OFFLINE);
  }
  if (!response.ok) throw await toError(response);
  return response;
}

export async function api<T>(path: string, method = "GET", body?: unknown): Promise<T> {
  const response = await send(path, {
    method,
    headers: body === undefined ? undefined : { "Content-Type": "application/json" },
    body: body === undefined ? undefined : JSON.stringify(body),
  });
  return (response.status === 204 ? undefined : await response.json()) as T;
}

/** Read a reply that arrives one JSON object a line, as each line comes in. */
export async function* apiLines<T>(path: string, body: unknown): AsyncGenerator<T> {
  const response = await send(path, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
  const reader = response.body!.pipeThrough(new TextDecoderStream()).getReader();
  let rest = "";
  try {
    for (;;) {
      const { done, value } = await reader.read();
      if (done) break;
      const lines = (rest + value).split("\n");
      rest = lines.pop()!;
      for (const line of lines) if (line) yield JSON.parse(line) as T;
    }
  } catch {
    throw new ApiError(0, "offline", OFFLINE);
  } finally {
    await reader.cancel().catch(() => undefined);
  }
}

export async function logIn(email: string, password: string): Promise<void> {
  await send("/auth/login", {
    method: "POST",
    body: new URLSearchParams({ username: email, password }),
  });
}

export function messageFrom(error: unknown): string {
  return error instanceof ApiError ? error.message : OFFLINE;
}

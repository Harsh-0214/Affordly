import type { Schemas } from "@/lib/api";

export type Turn = { question: string; reply: Schemas["ChatReply"] };

/** What the next question may refer back to. Only real answers, and only the last few. */
export function earlierTurns(turns: Turn[]): Schemas["SaidEarlier"][] {
  return turns
    .filter(({ reply }) => reply.status === "answered")
    .slice(-4)
    .map(({ question, reply }) => ({ question, answer: reply.text }));
}

/** "$5", "$5 and 3%", or "$5, 3% and 2 others" when there are many. */
export function listOf(items: string[]): string {
  const shown = items.length > 4 ? [...items.slice(0, 3), `${items.length - 3} others`] : items;
  if (shown.length < 2) return shown.join("");
  return `${shown.slice(0, -1).join(", ")} and ${shown.at(-1)}`;
}

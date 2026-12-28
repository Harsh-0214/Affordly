/** Cuts a page into screens to flip through, and decides where a scroll comes to rest. */

export type Block = { top: number; name: string };
export type Screen = { top: number; end: number; name: string };

/** A step shorter than this part of the window is not worth stopping for. */
const SHORTEST = 0.3;
/** With less than this left to scroll, the end of the page belongs to the last screen. */
const LEFTOVER = 0.15;
/** Someone who turned back by this much of the window is taken at their word. */
const SLACK = 0.12;

/** Each screen starts with a whole block, and holds as many as fit in the window.
 *
 * Blocks taller than the window get a screen as tall as they are, to scroll through freely.
 */
export function cut(blocks: Block[], view: number, height: number): Screen[] {
  const last = height - view;
  if (view <= 0 || last < view * SHORTEST) return [];
  const sorted = blocks.toSorted((one, other) => one.top - other.top);
  const starts: Block[] = [{ top: 0, name: "" }];
  for (;;) {
    const from = starts.at(-1)!.top;
    const later = sorted.filter(({ top }) => top >= from + view * SHORTEST);
    const next = later.findLast(({ top }) => top <= from + view) ?? later[0];
    if (!next || from >= last - view * LEFTOVER) break;
    // The end of the page is as far as anyone can scroll.
    starts.push({ ...next, top: Math.min(next.top, last) });
  }
  return starts.map(({ top, name }, place) => ({
    top,
    name,
    end: starts[place + 1]?.top ?? height,
  }));
}

export function screenAt(screens: Screen[], y: number): number {
  return Math.max(
    screens.findLastIndex(({ top }) => top <= y + 2),
    0,
  );
}

/** Where to rest after a scroll from one place to another. Undefined when it is fine as it is. */
export function restingPlace(
  screens: Screen[],
  from: number,
  y: number,
  view: number,
): number | undefined {
  const here = screens[screenAt(screens, y)];
  if (!here || Math.abs(y - from) < 1) return undefined;
  // In the middle of a tall one, or as far as the page goes.
  if (y + view <= here.end + 2 || Math.abs(y - here.top) < 2) return undefined;
  const slack = view * SLACK;
  if (y > from) {
    return screens.find(({ top }) => top > from + 2 && top >= y - slack)?.top;
  }
  const back = screens.findLast(({ top }) => top < from - 2 && top <= y + slack) ?? screens[0]!;
  // Coming up into a tall one, its end comes first.
  return Math.max(back.top, Math.min(y, back.end - view));
}

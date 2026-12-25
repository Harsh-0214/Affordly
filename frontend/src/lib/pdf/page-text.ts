/** A piece of text and where it sits on the page, in points from the left and bottom. */
export type Word = { text: string; left: number; right: number; bottom: number; size: number };
export type Line = Word[];

/** Text from a PDF comes as loose pieces, so words that share a baseline are put back together. */
export function toLines(words: Word[]): Line[] {
  const lines: Line[] = [];
  for (const word of [...words].sort((a, b) => b.bottom - a.bottom || a.left - b.left)) {
    const line = lines.at(-1);
    const first = line?.[0];
    if (line && first && Math.abs(first.bottom - word.bottom) < 0.4 * word.size) line.push(word);
    else lines.push([word]);
  }
  return lines.map((line) => joinTouching(line.sort((a, b) => a.left - b.left)));
}

function joinTouching(words: Word[]): Line {
  const line: Line = [];
  for (const word of words) {
    const previous = line.at(-1);
    if (previous && word.left - previous.right < 0.1 * word.size) {
      previous.text += word.text;
      previous.right = word.right;
    } else line.push({ ...word });
  }
  return line;
}

export function textOf(words: Word[]): string {
  return words.map((word) => word.text).join(" ");
}

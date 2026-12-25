export type Verdict = "yes" | "not_yet" | "no";

const SIGNS: Record<Verdict, { word: string; look: string }> = {
  yes: { word: "Yes", look: "bg-go text-white" },
  not_yet: { word: "Not yet", look: "bg-sign text-tarmac" },
  no: { word: "No", look: "bg-stop text-white" },
};

/** Styled like the painted boards beside a taxiway. The word carries the meaning, not the colour. */
export function VerdictSign({ verdict }: { verdict: Verdict }) {
  const { word, look } = SIGNS[verdict];
  return (
    <p className={`inline-block rounded-sm px-2 py-1.5 ${look}`}>
      <span className="block rounded-[2px] border-2 border-current px-5 py-1 text-3xl font-bold sm:text-4xl">
        {word}
      </span>
    </p>
  );
}

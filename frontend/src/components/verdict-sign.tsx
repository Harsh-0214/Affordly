import { Icon, type IconName } from "./ui/icon";

export type Verdict = "yes" | "not_yet" | "no";

const SIGNS: Record<Verdict, { word: string; icon: IconName; text: string; disc: string }> = {
  yes: { word: "Yes", icon: "check", text: "text-go", disc: "bg-go-pale" },
  not_yet: { word: "Not yet", icon: "clock", text: "text-wait", disc: "bg-wait-pale" },
  no: { word: "No", icon: "cross", text: "text-stop", disc: "bg-stop-pale" },
};

/** The word carries the meaning. The colour and the drawn icon only support it. */
export function VerdictSign({ verdict }: { verdict: Verdict }) {
  const { word, icon, text, disc } = SIGNS[verdict];
  return (
    <div className={`flex items-center gap-4 ${text}`}>
      <span className={`flex size-14 animate-pop items-center justify-center rounded-full ${disc}`}>
        <Icon name={icon} draw className="size-8" />
      </span>
      <p className="animate-rise text-5xl font-bold tracking-tighter [animation-delay:80ms] sm:text-6xl">
        {word}
      </p>
    </div>
  );
}

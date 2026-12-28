import { Panel } from "../ui/page";

const STEPS = [
  { where: "iPhone", how: "In Safari, tap Share, then Add to Home Screen." },
  { where: "Android", how: "In Chrome, tap the three dots, then Add to Home screen or Install." },
  { where: "Computer", how: "In Chrome or Edge, press the install icon in the address bar." },
];

/** Not shown inside the installed app, where it is already done. */
export function OnYourPhone() {
  return (
    <Panel title="Keep it on your phone" className="[@media(display-mode:standalone)]:hidden">
      <p className="mb-4 max-w-prose text-ink-soft">
        Affordly can sit next to your other apps, with its own icon and the whole screen to itself.
      </p>
      <dl className="grid gap-3">
        {STEPS.map(({ where, how }) => (
          <div key={where} className="grid gap-x-4 sm:grid-cols-[6rem_1fr]">
            <dt className="font-semibold">{where}</dt>
            <dd className="text-ink-soft">{how}</dd>
          </div>
        ))}
      </dl>
    </Panel>
  );
}

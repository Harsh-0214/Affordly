"use client";

import { type PointerEvent, useEffect, useEffectEvent, useId, useRef, useState } from "react";
import { GREEN, hexAt, type Spot, spotOf } from "@/lib/palette";
import { api, messageFrom, type Schemas } from "@/lib/api";
import { useApi } from "@/lib/hooks";
import { clearColour, saveColour, showColour } from "@/lib/theme";
import { Button } from "../ui/button";
import { ErrorNote } from "../ui/feedback";
import { Panel } from "../ui/page";

/** Each name covers the hues up to its number. */
const NAMES: [upTo: number, name: string, remark: string][] = [
  [14, "Red", "Bold move. We like it."],
  [42, "Orange", "Basically a sunset."],
  [68, "Yellow", "Your money, but sunny."],
  [162, "Green", "A classic for a reason."],
  [194, "Teal", "Calm, collected, a little coastal."],
  [252, "Blue", "Cool as a lake in June."],
  [288, "Purple", "Royalty budgets too."],
  [342, "Pink", "Looking good on you."],
  [360, "Red", "Bold move. We like it."],
];

function describe({ hue, strength }: Spot): [name: string, remark: string] {
  if (strength < 8) return ["Grey", "Quiet confidence."];
  const [, name, remark] = NAMES.find(([upTo]) => hue <= upTo)!;
  return [name, remark];
}

function ColourSlider({
  label,
  strip,
  onChange,
  ...input
}: {
  label: string;
  strip: string;
  value: number;
  max: number;
  "aria-valuetext": string;
  onChange: (value: number) => void;
}) {
  const id = useId();
  return (
    <div>
      <label htmlFor={id} className="block font-semibold">
        {label}
      </label>
      <input
        {...input}
        id={id}
        type="range"
        onChange={(event) => onChange(Number(event.target.value))}
        className="colour-slider mt-2.5 block w-full"
        style={{ background: strip }}
      />
    </div>
  );
}

/** The colour of the app, picked on a wheel. The whole app is the preview. */
export function AppColour({ saved }: { saved: string | null }) {
  const { mutate } = useApi<Schemas["Me"]>("/me");
  const [problem, setProblem] = useState<string>();
  const saves = useRef(0);
  const [spot, setSpot] = useState<Spot>(() => spotOf(saved ?? GREEN));
  const [wentBack, setWentBack] = useState(false);
  const latest = useRef(spot);
  const frame = useRef(0);
  const sliders = useRef<HTMLDivElement>(null);
  const [name, remark] = describe(spot);

  /** Recolours the app at most once a frame, however fast the pointer moves. */
  function preview(next: Spot) {
    latest.current = next;
    setSpot(next);
    setWentBack(false);
    if (frame.current) return;
    frame.current = requestAnimationFrame(() => {
      frame.current = 0;
      showColour(hexAt(latest.current));
    });
  }

  /** It belongs to the account, so it is there on every device and gone after logging out. */
  async function keep(app_colour: string | null) {
    const turn = ++saves.current;
    setProblem(undefined);
    try {
      const me = await api<Schemas["Me"]>("/me", "PATCH", { app_colour });
      // Only the newest answer counts, or the app would flicker back to an older pick.
      if (turn === saves.current) await mutate(me, { revalidate: false });
    } catch (caught) {
      setProblem(messageFrom(caught));
    }
  }

  function save() {
    cancelAnimationFrame(frame.current);
    frame.current = 0;
    const hex = hexAt(latest.current);
    saveColour(hex);
    void keep(hex);
  }

  function goBack() {
    cancelAnimationFrame(frame.current);
    frame.current = 0;
    latest.current = spotOf(GREEN);
    setSpot(latest.current);
    setWentBack(true);
    clearColour();
    void keep(null);
  }

  // The browser's own change event comes on release. React's onChange comes on every step.
  const onRelease = useEffectEvent(save);
  useEffect(() => {
    const box = sliders.current;
    const release = () => onRelease();
    box?.addEventListener("change", release);
    return () => {
      box?.removeEventListener("change", release);
      cancelAnimationFrame(frame.current);
      frame.current = 0;
    };
  }, []);

  function follow(event: PointerEvent<HTMLDivElement>) {
    const box = event.currentTarget.getBoundingClientRect();
    const x = event.clientX - box.left - box.width / 2;
    const y = event.clientY - box.top - box.height / 2;
    const degrees = Math.round((Math.atan2(x, -y) * 180) / Math.PI);
    preview({
      hue: (degrees + 360) % 360,
      strength: Math.round(Math.min(Math.hypot(x, y) / (box.width / 2), 1) * 100),
    });
  }

  const angle = (spot.hue * Math.PI) / 180;
  const place = {
    left: `${50 + (spot.strength / 2) * Math.sin(angle)}%`,
    top: `${50 - (spot.strength / 2) * Math.cos(angle)}%`,
    background: hexAt(spot),
  };

  return (
    <Panel title="App colour">
      <p className="mb-6 max-w-prose text-ink-soft">
        Drag the dot and watch the whole app change. We adjust how light or dark it is, so
        everything stays easy to read.
      </p>
      <div className="flex flex-wrap items-center gap-x-7 gap-y-7">
        <div className="mx-auto shrink-0 p-3.5 sm:mx-0">
          <div
            aria-hidden
            data-testid="colour-wheel"
            className="colour-wheel relative size-56 cursor-grab touch-none rounded-full select-none active:cursor-grabbing"
            onPointerDown={(event) => {
              if (event.button !== 0 || !event.isPrimary) return;
              event.currentTarget.setPointerCapture(event.pointerId);
              follow(event);
            }}
            onPointerMove={(event) => {
              if (event.currentTarget.hasPointerCapture(event.pointerId)) follow(event);
            }}
            onLostPointerCapture={save}
          >
            <span
              className="pointer-events-none absolute size-9 -translate-1/2 rounded-full border-4 border-white shadow-[0_0_0_2px_#141815,0_4px_12px_rgb(0_0_0/0.3)]"
              style={place}
            />
          </div>
        </div>
        <div ref={sliders} className="min-w-48 flex-1 space-y-5">
          <p>
            <strong className="display block text-3xl">{name}</strong>
            <span className="mt-1.5 block text-ink-soft">{remark}</span>
          </p>
          <ColourSlider
            label="Colour"
            value={spot.hue}
            max={359}
            aria-valuetext={name}
            onChange={(hue) => preview({ ...latest.current, hue })}
            strip="linear-gradient(90deg, #ff0000, #ffff00, #00ff00, #00ffff, #0000ff, #ff00ff, #ff0000)"
          />
          <ColourSlider
            label="Strength"
            value={spot.strength}
            max={100}
            aria-valuetext={`${spot.strength}%`}
            onChange={(strength) => preview({ ...latest.current, strength })}
            strip={`linear-gradient(90deg, #ffffff, ${hexAt({ hue: spot.hue, strength: 100 })})`}
          />
        </div>
      </div>
      <div className="mt-6 flex flex-wrap items-center gap-x-5 gap-y-3">
        <Button look="secondary" onClick={goBack}>
          Back to green
        </Button>
        <p className="text-sm text-ink-soft">
          Saved to your account, so only you see it. Log out and the app goes back to green.
        </p>
        <p role="status" className="sr-only">
          {wentBack && "The app is back to its original green."}
        </p>
      </div>
      {problem && <ErrorNote>{problem}</ErrorNote>}
    </Panel>
  );
}

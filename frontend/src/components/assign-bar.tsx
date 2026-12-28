"use client";

import { type ReactNode, useEffect, useRef, useState } from "react";
import { api, type Schemas } from "@/lib/api";
import { useCategories } from "@/lib/categories";
import { plural } from "@/lib/format";
import { useAction } from "@/lib/hooks";
import { ADD_CATEGORY, CategoryDialog, CategoryOptions } from "./category-select";
import { Button } from "./ui/button";
import { ErrorNote, SuccessNote } from "./ui/feedback";
import { CheckField } from "./ui/field";
import { Icon } from "./ui/icon";

export function PickBox({
  label,
  checked,
  some = false,
  onChange,
  children,
}: {
  /** Read out in place of the text beside the box. */
  label?: string;
  checked: boolean;
  /** Only part of what this box stands for is chosen. */
  some?: boolean;
  onChange: (checked: boolean) => void;
  children?: ReactNode;
}) {
  const box = useRef<HTMLInputElement>(null);
  useEffect(() => {
    if (box.current) box.current.indeterminate = some && !checked;
  }, [some, checked]);
  return (
    <label className="-my-2 -ml-2.5 flex min-h-11 shrink-0 cursor-pointer items-center gap-1.5 font-semibold">
      <span className="flex size-11 items-center justify-center">
        <input
          ref={box}
          type="checkbox"
          aria-label={label}
          checked={checked}
          onChange={({ target }) => onChange(target.checked)}
          className="size-5 cursor-pointer accent-accent"
        />
      </span>
      {children}
    </label>
  );
}

export type Notice = {
  text: string;
  /** One thing to do about it, such as taking it back. */
  action?: { label: string; run: () => Promise<Notice | undefined> };
};

export function undoAction(changeId: string): Notice["action"] {
  return {
    label: "Undo",
    run: async () => {
      await api<Schemas["CategoryUpdated"]>(`/transactions/bulk/${changeId}/undo`, "POST");
      return { text: "Done. Everything is back the way it was." };
    },
  };
}

function NoticeCard({ notice, onDone }: { notice: Notice; onDone: (next?: Notice) => void }) {
  const { run, busy, error } = useAction();
  const { text, action } = notice;
  return (
    <div className="space-y-2">
      <div className="relative rounded-sm shadow-lg">
        <SuccessNote>
          <span className="block pr-9">
            {text}{" "}
            {action && (
              <button
                type="button"
                disabled={busy}
                onClick={() => run(async () => onDone(await action.run()))}
                className="-my-2 min-h-11 font-bold underline underline-offset-4 disabled:opacity-60"
              >
                {action.label}
              </button>
            )}
          </span>
        </SuccessNote>
        <button
          type="button"
          aria-label="Hide this message"
          onClick={() => onDone()}
          className="absolute top-0.5 right-1 flex size-11 items-center justify-center text-go"
        >
          <Icon name="cross" />
        </button>
      </div>
      {error && <ErrorNote>{error}</ErrorNote>}
    </div>
  );
}

/** Messages and the bar float here, so nobody has to scroll to find them. Put it last. */
export function Floating({
  notice,
  onNotice,
  problem,
  children,
}: {
  notice?: Notice;
  onNotice: (notice?: Notice) => void;
  problem?: string;
  children?: ReactNode;
}) {
  return (
    <div className="sticky bottom-[calc(5.75rem+env(safe-area-inset-bottom))] z-10 mt-4 space-y-3 empty:hidden lg:bottom-4">
      {notice && <NoticeCard key={notice.text} notice={notice} onDone={onNotice} />}
      {problem && <ErrorNote>{problem}</ErrorNote>}
      {children}
    </div>
  );
}

/** Pick one category for everything that is chosen. */
export function AssignBar({
  count,
  what,
  busy,
  all,
  onAll,
  ruleFor,
  asRule = false,
  onAsRule,
  onAssign,
  onRate,
  onClear,
}: {
  count: number;
  what: string;
  busy: boolean;
  /** How many there are in all, when more than what is picked could join. */
  all?: number;
  onAll?: () => void;
  /** The words searched for, when new ones that say the same can follow. */
  ruleFor?: string;
  asRule?: boolean;
  onAsRule?: (asRule: boolean) => void;
  onAssign: (category: string, name: string) => unknown;
  /** Say whether all of them were worth it. */
  onRate?: (verdict: "good" | "bad") => unknown;
  onClear: () => void;
}) {
  const { own, label } = useCategories();
  const [category, setCategory] = useState("");
  const [adding, setAdding] = useState(false);
  return (
    <section
      aria-label="Sort what you picked"
      className="animate-rise rounded-md border border-line-strong bg-surface px-4 py-3 shadow-lg sm:px-6"
    >
      <div className="flex flex-wrap items-center gap-3">
        <div className="flex min-w-0 flex-1 basis-full flex-wrap items-center gap-x-5 sm:basis-40">
          <p role="status" className="font-bold">
            {plural(count, what)} picked
          </p>
          {all && onAll && (
            <Button look="quiet" className="-my-1.5 px-0!" onClick={onAll}>
              Select all {all} that match
            </Button>
          )}
        </div>
        <Button
          look="quiet"
          className="order-1 ml-auto px-2! sm:order-last sm:ml-0"
          onClick={onClear}
        >
          Clear
        </Button>
        {onRate && (
          <div role="group" aria-label="Was it worth it?" className="flex gap-2">
            {(["good", "bad"] as const).map((verdict) => (
              <Button
                key={verdict}
                look="secondary"
                className="px-4!"
                disabled={busy || count === 0}
                onClick={() => onRate(verdict)}
              >
                <Icon name={verdict} className="size-4" />
                {verdict === "good" ? "Worth it" : "Regret"}
              </Button>
            ))}
          </div>
        )}
        <div className="order-2 flex w-full gap-3 sm:order-none sm:w-auto">
          <select
            aria-label="Category for everything you picked"
            value={category}
            disabled={busy}
            onChange={({ target }) =>
              target.value === ADD_CATEGORY ? setAdding(true) : setCategory(target.value)
            }
            className="chevron min-h-11 min-w-0 grow rounded-sm border border-line-strong bg-surface px-3.5 sm:w-64"
          >
            <option value="">Pick a category</option>
            <option value={ADD_CATEGORY}>+ Add your own category</option>
            <CategoryOptions own={own} />
          </select>
          <Button
            busy={busy}
            disabled={!category || count === 0}
            onClick={() => onAssign(category, label(category))}
          >
            {asRule ? "Next" : "Assign"}
          </Button>
        </div>
      </div>
      {ruleFor && onAsRule && (
        <div className="mt-3 border-t border-line pt-3">
          <CheckField
            label={`Do this for new ones that say “${ruleFor}” too`}
            checked={asRule}
            onChange={({ target }) => onAsRule(target.checked)}
          />
        </div>
      )}
      {adding && (
        <CategoryDialog
          forWhat={plural(count, what)}
          submitLabel={asRule ? "Add and continue" : "Add and assign"}
          close={() => setAdding(false)}
          onSaved={async ({ key, name }) => {
            setCategory(key);
            setAdding(false);
            await onAssign(key, name);
          }}
        />
      )}
    </section>
  );
}

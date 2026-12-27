"use client";

import { type FormEvent, useEffect, useState } from "react";
import useSWR from "swr";
import { api, type ApiError, type Schemas } from "@/lib/api";
import { useCategories } from "@/lib/categories";
import { money, plural, readable, shortDate } from "@/lib/format";
import { useAction } from "@/lib/hooks";
import { PickBox } from "./assign-bar";
import { ADD_CATEGORY, CategoryDialog, CategoryOptions } from "./category-select";
import { Button } from "./ui/button";
import { Dialog } from "./ui/dialog";
import { ErrorNote } from "./ui/feedback";
import { SelectField, TextField } from "./ui/field";

export type Rule = Schemas["TextRuleRead"];
export type RuleDraft = Pick<Rule, "text" | "category"> &
  Partial<Pick<Rule, "id" | "except_text">> & {
    /** Where an older rule for the same words sends them now. */
    was?: string;
  };

/** What a rule would sort. Asked again once the person stops typing. */
function usePreview(text: string, except: string, ruleId?: string) {
  const [asked, setAsked] = useState({ text, except });
  useEffect(() => {
    if (asked.text === text && asked.except === except) return;
    const timer = setTimeout(() => setAsked({ text, except }), 300);
    return () => clearTimeout(timer);
  }, [asked, text, except]);
  const body: Schemas["RulePreviewRequest"] = {
    text: asked.text,
    except_text: asked.except || null,
    rule_id: ruleId,
  };
  return useSWR<Schemas["RulePreviewRead"], ApiError>(
    asked.text.length < 3 ? null : ["/rules/preview", JSON.stringify(body)],
    () => api("/rules/preview", "POST", body),
    { keepPreviousData: true, revalidateOnFocus: false, shouldRetryOnError: false },
  );
}

function Preview({
  preview,
  left,
  onToggle,
}: {
  preview: Schemas["RulePreviewRead"];
  left: Set<string>;
  onToggle: (id: string, included: boolean) => void;
}) {
  const { label } = useCategories();
  const { count, rows, out_cents, in_cents, by_hand } = preview;
  const amounts = [
    out_cents > 0 && `${money(out_cents)} out`,
    in_cents > 0 && `${money(in_cents)} in`,
  ].filter(Boolean);
  return (
    <div className="space-y-2">
      <p role="status">
        {count === 0 ? (
          "Nothing to sort right now. We'll catch the next one."
        ) : (
          <>
            <strong>{plural(count, "match", "matches")}</strong>, {amounts.join(" and ")}.
          </>
        )}
        {by_hand > 0 &&
          ` ${plural(by_hand, "more", "more")} you set yourself will stay just as you left ${by_hand === 1 ? "it" : "them"}.`}
      </p>
      {rows.length > 0 && (
        <>
          <p className="text-sm text-ink-soft">
            Is one of these something else? Untick it and we&rsquo;ll leave it alone, now and later.
            {count > rows.length && ` Here are ${rows.length} of them, the unusual ones first.`}
          </p>
          <ul
            aria-label="What this rule sorts"
            className="max-h-40 divide-y divide-line overflow-y-auto sm:max-h-60 rounded-sm border border-line px-4"
          >
            {rows.map((row) => {
              const name = readable(row.description);
              const included = !left.has(row.id);
              return (
                <li key={row.id} className="flex items-center gap-2 py-2.5">
                  <PickBox
                    label={`${name}, ${shortDate(row.posted_on)}, ${money(row.amount_cents)}`}
                    checked={included}
                    onChange={(on) => onToggle(row.id, on)}
                  />
                  <span className="min-w-0 grow text-sm">
                    <span className="block font-semibold break-words">{name}</span>
                    <span className="text-ink-soft">
                      {shortDate(row.posted_on)}, {included ? "now" : "stays"} {label(row.category)}
                    </span>
                  </span>
                  <span
                    className={`figure shrink-0 text-sm font-bold ${row.amount_cents > 0 ? "text-go" : ""}`}
                  >
                    {row.amount_cents > 0 && "+"}
                    {money(row.amount_cents)}
                  </span>
                </li>
              );
            })}
          </ul>
        </>
      )}
    </div>
  );
}

/** Make or change a rule, and see exactly what it does before it does it. */
export function RuleDialog({
  draft,
  leaveAlone = [],
  onSaved,
  close,
}: {
  draft: RuleDraft;
  /** Rows the person already took out. */
  leaveAlone?: string[];
  onSaved?: (rule: Rule, categoryName: string) => void;
  close: () => void;
}) {
  const { own, label } = useCategories();
  const { run, busy, error } = useAction();
  const [text, setText] = useState(draft.text);
  const [except, setExcept] = useState(draft.except_text ?? "");
  const [category, setCategory] = useState(draft.category as string);
  const [left, setLeft] = useState(() => new Set(leaveAlone));
  const [adding, setAdding] = useState(false);
  const words = text.trim();
  const preview = usePreview(words, except.trim(), draft.id);

  async function submit(event: FormEvent) {
    event.preventDefault();
    const body: Schemas["RuleInput"] = {
      text: words,
      except_text: except.trim() || null,
      category,
      leave_alone: [...left],
    };
    await run(async () => {
      const saved = await (draft.id
        ? api<Rule>(`/rules/${draft.id}`, "PUT", body)
        : api<Rule>("/rules", "POST", body));
      onSaved?.(saved, label(category));
      close();
    });
  }

  if (adding) {
    return (
      <CategoryDialog
        forWhat={words ? `Everything that says “${words}”` : "Everything this rule finds"}
        close={() => setAdding(false)}
        onSaved={({ key }) => {
          setCategory(key);
          setAdding(false);
        }}
      />
    );
  }
  return (
    <Dialog
      title={draft.id ? "Change this rule" : "Sort these by themselves"}
      about={
        draft.was
          ? `You already have a rule for this. Right now it says ${draft.was}.`
          : "Say it once, and we sort old and new ones for you."
      }
      close={close}
    >
      <form onSubmit={submit} className="space-y-4">
        <div className="grid gap-4 sm:grid-cols-2">
          <TextField
            label="When it says"
            value={text}
            onChange={({ target }) => setText(target.value)}
            minLength={3}
            maxLength={60}
            placeholder="paydirect"
            autoComplete="off"
            required
          />
          <SelectField
            label="Count it as"
            value={category}
            onChange={({ target }) =>
              target.value === ADD_CATEGORY ? setAdding(true) : setCategory(target.value)
            }
            required
          >
            <option value="">Pick a category</option>
            <option value={ADD_CATEGORY}>+ Add your own category</option>
            <CategoryOptions own={own} />
          </SelectField>
        </div>
        <TextField
          label="Unless it also says (optional)"
          value={except}
          onChange={({ target }) => setExcept(target.value)}
          maxLength={60}
          placeholder="refund"
          autoComplete="off"
        />
        {words.length >= 3 && preview.data && (
          <Preview
            preview={preview.data}
            left={left}
            onToggle={(id, included) =>
              setLeft((before) => {
                const after = new Set(before);
                if (included) after.delete(id);
                else after.add(id);
                return after;
              })
            }
          />
        )}
        {preview.error && <ErrorNote>{preview.error.message}</ErrorNote>}
        {error && <ErrorNote>{error}</ErrorNote>}
        <div className="flex flex-wrap gap-3">
          <Button type="submit" busy={busy}>
            Save rule
          </Button>
          <Button look="quiet" onClick={close}>
            Cancel
          </Button>
        </div>
      </form>
    </Dialog>
  );
}

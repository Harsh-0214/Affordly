"use client";

import { type FormEvent, useState } from "react";
import { api, type Schemas } from "@/lib/api";
import { BUILT_IN, type OwnCategory } from "@/lib/categories";
import { useAction } from "@/lib/hooks";
import { Button } from "./ui/button";
import { Dialog } from "./ui/dialog";
import { ErrorNote } from "./ui/feedback";
import { SelectField, TextField } from "./ui/field";

/** The value of the choice that opens the form, which no category can have. */
export const ADD_CATEGORY = "add";

/** Money that comes in or moves between accounts, and what is not sorted yet. */
const NOT_SPENDING = ["pay", "income", "transfers", "uncategorized"];

export function CategoryOptions({
  own,
  spendingOnly = false,
}: {
  own: OwnCategory[];
  spendingOnly?: boolean;
}) {
  return (
    <>
      {own.length > 0 && (
        <optgroup label="Your categories">
          {own.map(({ key, name }) => (
            <option key={key} value={key}>
              {name}
            </option>
          ))}
        </optgroup>
      )}
      <optgroup label="Categories">
        {BUILT_IN.filter(([key]) => !spendingOnly || !NOT_SPENDING.includes(key)).map(
          ([key, label]) => (
            <option key={key} value={key}>
              {label}
            </option>
          ),
        )}
      </optgroup>
    </>
  );
}

export function CategoryForm({
  category,
  submitLabel,
  onSaved,
  close,
  children,
}: {
  category?: OwnCategory;
  submitLabel: string;
  onSaved: (saved: OwnCategory) => unknown;
  close: () => void;
  children?: React.ReactNode;
}) {
  const { run, busy, error } = useAction();
  const [problem, setProblem] = useState<string>();

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    const body: Schemas["OwnCategoryInput"] = {
      name: String(form.get("name")).trim(),
      is_need: form.get("sort") === "need",
    };
    if (BUILT_IN.some(([, label]) => label.toLowerCase() === body.name.toLowerCase())) {
      setProblem("That one is already in the list.");
      return;
    }
    setProblem(undefined);
    await run(async () =>
      onSaved(
        await (category
          ? api<OwnCategory>(`/categories/${category.key}`, "PUT", body)
          : api<OwnCategory>("/categories", "POST", body)),
      ),
    );
  }

  return (
    <form onSubmit={submit} className="space-y-5">
      <TextField
        label="Name"
        name="name"
        maxLength={60}
        placeholder="Coffee, pets, side project"
        autoComplete="off"
        defaultValue={category?.name}
        error={problem}
        required
        autoFocus
      />
      <SelectField
        label="Is it a need or a want?"
        hint="We never call a need a waste, and your budget will not trim it."
        name="sort"
        defaultValue={category?.is_need ? "need" : "want"}
      >
        <option value="want">A want: nice to have</option>
        <option value="need">A need: I have to pay it</option>
      </SelectField>
      {error && <ErrorNote>{error}</ErrorNote>}
      <div className="flex flex-wrap gap-3">
        <Button type="submit" busy={busy}>
          {submitLabel}
        </Button>
        <Button look="quiet" onClick={close}>
          Cancel
        </Button>
        {children}
      </div>
    </form>
  );
}

export function CategoryDialog({
  forWhat,
  submitLabel = "Add category",
  onSaved,
  close,
}: {
  /** The shop that will move to the new category, if any. */
  forWhat?: string;
  submitLabel?: string;
  onSaved: (saved: OwnCategory) => unknown;
  close: () => void;
}) {
  return (
    <Dialog
      title="Add your own category"
      about={
        forWhat
          ? `${forWhat} will move to it. You can use it for anything else too.`
          : "Call it whatever makes sense to you."
      }
      close={close}
    >
      <CategoryForm submitLabel={submitLabel} onSaved={onSaved} close={close} />
    </Dialog>
  );
}

"use client";

import { Dialog } from "radix-ui";
import { type FormEvent, useState } from "react";
import { api, type Schemas } from "@/lib/api";
import { BUILT_IN, type OwnCategory } from "@/lib/categories";
import { useAction } from "@/lib/hooks";
import { Button } from "./ui/button";
import { ErrorNote } from "./ui/feedback";
import { SelectField, TextField } from "./ui/field";

/** The value of the choice that opens the form, which no category can have. */
export const ADD_CATEGORY = "add";

export function CategoryOptions({ own }: { own: OwnCategory[] }) {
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
        {BUILT_IN.map(([key, label]) => (
          <option key={key} value={key}>
            {label}
          </option>
        ))}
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
  onSaved,
  close,
}: {
  /** The shop that will move to the new category. */
  forWhat: string;
  onSaved: (saved: OwnCategory) => unknown;
  close: () => void;
}) {
  return (
    <Dialog.Root open onOpenChange={(open) => !open && close()}>
      <Dialog.Portal>
        <Dialog.Overlay className="fixed inset-0 z-30 animate-fade bg-black/60" />
        <Dialog.Content className="fixed inset-x-0 bottom-0 z-40 max-h-dvh animate-sheet-in overflow-y-auto rounded-t-[2rem] bg-surface p-6 pb-8 sm:inset-0 sm:m-auto sm:h-fit sm:max-w-lg sm:animate-rise sm:rounded-md sm:p-8">
          <Dialog.Title className="text-2xl">Add your own category</Dialog.Title>
          <Dialog.Description className="mt-2 mb-5 text-ink-soft">
            {forWhat} will move to it. You can use it for anything else too.
          </Dialog.Description>
          <CategoryForm submitLabel="Add category" onSaved={onSaved} close={close} />
        </Dialog.Content>
      </Dialog.Portal>
    </Dialog.Root>
  );
}

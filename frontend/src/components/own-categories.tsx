"use client";

import { useState } from "react";
import { api } from "@/lib/api";
import { type OwnCategory, useCategories } from "@/lib/categories";
import { CategoryForm } from "./category-select";
import { Button } from "./ui/button";
import { Confirm } from "./ui/confirm";
import { Panel } from "./ui/page";

function CategoryRow({ category }: { category: OwnCategory }) {
  const [panel, setPanel] = useState<"edit" | "remove">();
  const close = () => setPanel(undefined);
  return (
    <li className="py-3">
      <div className="flex items-center justify-between gap-4">
        <div className="min-w-0">
          <h3 className="text-base break-words">{category.name}</h3>
          <p className="text-sm text-ink-soft">{category.is_need ? "A need" : "A want"}</p>
        </div>
        {!panel && (
          <Button
            look="quiet"
            className="font-normal!"
            aria-label={`Edit ${category.name}`}
            onClick={() => setPanel("edit")}
          >
            Edit
          </Button>
        )}
      </div>
      {panel === "edit" && (
        <div className="mt-3 animate-rise">
          <CategoryForm category={category} submitLabel="Save" onSaved={close} close={close}>
            <Button
              look="quiet"
              className="text-stop! sm:ml-auto"
              aria-label={`Remove ${category.name}`}
              onClick={() => setPanel("remove")}
            >
              Remove
            </Button>
          </CategoryForm>
        </div>
      )}
      {panel === "remove" && (
        <div className="mt-3">
          <Confirm
            title={`Remove ${category.name}`}
            confirmLabel="Remove category"
            action={() => api(`/categories/${category.key}`, "DELETE")}
            close={close}
          >
            Remove this category? Its purchases stay, and go back to the category we would have
            guessed.
          </Confirm>
        </div>
      )}
    </li>
  );
}

export function OwnCategories() {
  const { own } = useCategories();
  const [adding, setAdding] = useState(false);
  const close = () => setAdding(false);
  return (
    <Panel title="Your own categories">
      <p className="mb-4 max-w-prose text-ink-soft">
        They sit beside the built-in ones in Spending, Budget and everywhere else.
      </p>
      {own.length > 0 && (
        <ul className="mb-5 divide-y divide-line border-y border-line">
          {own.map((category) => (
            <CategoryRow key={category.key} category={category} />
          ))}
        </ul>
      )}
      {adding ? (
        <CategoryForm submitLabel="Add category" onSaved={close} close={close} />
      ) : (
        <Button look="secondary" onClick={() => setAdding(true)}>
          Add a category
        </Button>
      )}
    </Panel>
  );
}

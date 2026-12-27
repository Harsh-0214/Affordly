"use client";

import Link from "next/link";
import { useState } from "react";
import { api, type Schemas } from "@/lib/api";
import { useCategories } from "@/lib/categories";
import { plural } from "@/lib/format";
import { useApi } from "@/lib/hooks";
import { type Rule, RuleDialog, type RuleDraft } from "../rule-dialog";
import { Button } from "../ui/button";
import { Confirm } from "../ui/confirm";
import { Panel } from "../ui/page";

function RuleRow({ rule, onEdit }: { rule: Rule; onEdit: () => void }) {
  const { label } = useCategories();
  const [removing, setRemoving] = useState(false);
  return (
    <li className="py-3">
      <div className="flex items-center justify-between gap-4">
        <div className="min-w-0">
          <h3 className="text-base break-words">
            “{rule.text}” is {label(rule.category)}
          </h3>
          <p className="text-sm break-words text-ink-soft">
            {rule.except_text && `Unless it says “${rule.except_text}”. `}
            {rule.count > 0 ? (
              <Link
                href={`/spending?${new URLSearchParams({ search: rule.text })}`}
                aria-label={`See the ${plural(rule.count, "match", "matches")} for ${rule.text}`}
                className="font-semibold text-accent underline underline-offset-4"
              >
                {plural(rule.count, "match", "matches")}
              </Link>
            ) : (
              "Nothing yet. We are watching for it."
            )}
          </p>
        </div>
        {!removing && (
          <div className="flex shrink-0">
            <Button
              look="quiet"
              className="px-3! font-normal!"
              aria-label={`Edit the rule for ${rule.text}`}
              onClick={onEdit}
            >
              Edit
            </Button>
            <Button
              look="quiet"
              className="px-3! font-normal! text-stop!"
              aria-label={`Delete the rule for ${rule.text}`}
              onClick={() => setRemoving(true)}
            >
              Delete
            </Button>
          </div>
        )}
      </div>
      {removing && (
        <div className="mt-3">
          <Confirm
            title={`Delete the rule for ${rule.text}`}
            confirmLabel="Delete rule"
            action={() => api(`/rules/${rule.id}`, "DELETE")}
            close={() => setRemoving(false)}
          >
            Delete this rule? Its transactions stay, and go back to how we would have sorted them.
            Anything you set yourself stays put.
          </Confirm>
        </div>
      )}
    </li>
  );
}

/** The person's own sorting rules. */
export function TextRules() {
  const rules = useApi<Schemas["RuleList"]>("/rules").data?.rules ?? [];
  const [draft, setDraft] = useState<RuleDraft>();
  return (
    <Panel title="Your sorting rules">
      <p className="mb-4 max-w-prose text-ink-soft">
        Got something that always means the same thing? Tell us the words to look for, and we sort
        it every time. One that you change yourself is never touched.
      </p>
      {rules.length > 0 && (
        <ul className="mb-5 divide-y divide-line border-y border-line">
          {rules.map((rule) => (
            <RuleRow key={rule.id} rule={rule} onEdit={() => setDraft(rule)} />
          ))}
        </ul>
      )}
      <Button look="secondary" onClick={() => setDraft({ text: "", category: "" })}>
        Add a rule
      </Button>
      {draft && <RuleDialog draft={draft} close={() => setDraft(undefined)} />}
    </Panel>
  );
}

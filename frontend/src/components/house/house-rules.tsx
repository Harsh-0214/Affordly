"use client";

import type { Schemas } from "@/lib/api";
import { longDate } from "@/lib/format";
import { useApi } from "@/lib/hooks";
import { LoadFailed, Loading } from "../ui/feedback";

function sourceName(url: string): string {
  if (url.includes("cmhc-schl")) return "CMHC";
  if (url.includes("osfi-bsif")) return "OSFI";
  if (url.includes("department-finance")) return "Department of Finance";
  return "Financial Consumer Agency of Canada";
}

export function HouseRules() {
  const { data, error, mutate } = useApi<Schemas["RulesRead"]>("/house/rules");
  return (
    <details className="mt-6 rounded-md border border-line bg-surface p-5 sm:p-6">
      <summary className="min-h-11 content-center text-xl font-semibold">
        The Canadian rules behind this
      </summary>
      {error ? (
        <LoadFailed error={error} retry={() => mutate()} />
      ) : !data ? (
        <Loading what="the rules" />
      ) : (
        <div className="mt-2">
          <p className="max-w-prose text-sm text-ink-soft">
            Last checked {longDate(data.last_verified)}. {data.how_verified}
          </p>
          <ul className="mt-4 divide-y divide-line border-t border-line">
            {data.rules.map((rule) => (
              <li key={rule.title} className="py-4">
                <h3 className="flex flex-wrap items-center gap-x-3 gap-y-1 text-base">
                  {rule.title}
                  {rule.status === "unverified" && (
                    <span className="rounded-sm bg-tint px-2.5 py-0.5 text-sm font-normal">
                      Not confirmed
                    </span>
                  )}
                </h3>
                <p className="mt-1 max-w-prose">{rule.summary}</p>
                <p className="mt-1 flex flex-wrap gap-x-4 text-sm">
                  {rule.sources.map((url) => (
                    <a
                      key={url}
                      href={url}
                      target="_blank"
                      rel="noreferrer"
                      className="py-1 underline underline-offset-4"
                    >
                      {sourceName(url)}
                      <span className="sr-only">
                        {" "}
                        on {rule.title.toLowerCase()}, opens a new tab
                      </span>
                    </a>
                  ))}
                </p>
              </li>
            ))}
          </ul>
          {data.upcoming.map((change) => (
            <p key={change.source} className="max-w-prose border-t border-line pt-4">
              <strong>Coming {longDate(change.date)}:</strong> {change.summary}{" "}
              <a
                href={change.source}
                target="_blank"
                rel="noreferrer"
                className="underline underline-offset-4"
              >
                Read the notice
                <span className="sr-only">, opens a new tab</span>
              </a>
            </p>
          ))}
        </div>
      )}
    </details>
  );
}

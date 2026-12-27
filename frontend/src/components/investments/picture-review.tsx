"use client";

import { useEffect, useState } from "react";
import type { Schemas } from "@/lib/api";
import { plural } from "@/lib/format";
import { useApi } from "@/lib/hooks";
import { type Draft, draftFromPicture } from "@/lib/portfolio/draft";
import type { FoundPortfolio } from "@/lib/portfolio/parse";
import { PictureProblem, readPortfolio } from "@/lib/portfolio/read-image";
import { Button } from "../ui/button";
import { ErrorNote, SuccessNote } from "../ui/feedback";
import { Icon } from "../ui/icon";
import { HoldingsEditor } from "./holdings-editor";

type Read = { drafts: Draft[]; found?: FoundPortfolio; problem?: string };

function pictureAddress(file: File): Promise<string> {
  return new Promise((resolve, reject) => {
    const reader = new FileReader();
    reader.onload = () => resolve(String(reader.result));
    reader.onerror = () => reject(new Error("Could not read the picture"));
    reader.readAsDataURL(file);
  });
}

async function readHoldings(file: File): Promise<Read> {
  try {
    const found = await readPortfolio(file);
    return { drafts: found.holdings.map(draftFromPicture), found };
  } catch (error) {
    const problem =
      error instanceof PictureProblem ? error.message : "We could not read that picture.";
    return { drafts: [], problem };
  }
}

/** One screenshot of a broker's app: what we read from it, beside the picture, to check. */
export function PictureReview({ file, onRemove }: { file: File; onRemove: () => void }) {
  const accounts = useApi<Schemas["Investments"]>("/investments").data?.accounts;
  const [address, setAddress] = useState<string>();
  const [read, setRead] = useState<Read>();
  const [saved, setSaved] = useState<string>();

  useEffect(() => {
    let current = true;
    void pictureAddress(file)
      .then((next) => current && setAddress(next))
      .catch(() => undefined);
    void readHoldings(file).then((next) => current && setRead(next));
    return () => {
      current = false;
    };
  }, [file]);

  const gaps = read?.drafts.filter((draft) => !draft.symbol || !draft.value).length ?? 0;
  const unsure = read?.found?.holdings.filter((holding) => holding.unsure) ?? [];
  const missedUsd = read?.found?.hasUsd && !read.drafts.some(({ currency }) => currency !== "CAD");
  if (saved) return <SuccessNote>{saved}</SuccessNote>;
  return (
    <section
      aria-label={`Holdings in ${file.name}`}
      className="animate-rise rounded-md bg-surface p-5 sm:p-6"
    >
      <h2 className="text-lg">Your investments</h2>
      {!read || !accounts ? (
        <div className="mt-1 flex flex-wrap items-center justify-between gap-4">
          <p role="status" className="text-ink-soft">
            Reading {file.name}. This can take a few seconds.
          </p>
          <Button look="quiet" onClick={onRemove}>
            Cancel
          </Button>
        </div>
      ) : (
        <>
          <p className="mt-1 mb-5 max-w-prose text-ink-soft">
            {read.drafts.length > 0
              ? `We found ${plural(read.drafts.length, "holding")}. Check the numbers against the picture before you save.`
              : "We found no holdings in this picture. You can type them in."}
          </p>
          {read.problem && (
            <div className="mb-5">
              <ErrorNote>{read.problem}</ErrorNote>
            </div>
          )}
          {gaps > 0 && (
            <p className="mb-5 flex items-start gap-2 text-wait">
              <Icon name="alert" className="mt-0.5" />
              We could not read all of {plural(gaps, "row")}. Fill in what is missing below.
            </p>
          )}
          {unsure.length > 0 && (
            <p className="mb-5 flex items-start gap-2 text-wait">
              <Icon name="alert" className="mt-0.5" />
              <span>
                Hard to read: <strong>{unsure.map(({ symbol }) => symbol).join(", ")}</strong>.
                Check those numbers twice.
              </span>
            </p>
          )}
          {missedUsd && (
            <p className="mb-5 flex items-start gap-2 text-wait">
              <Icon name="alert" className="mt-0.5" />
              Some of this looks like US dollars. Check the currency in each row.
            </p>
          )}
          {address && (
            <details className="mb-5" open>
              <summary className="cursor-pointer font-semibold">The picture</summary>
              <div
                role="region"
                aria-label="The picture"
                tabIndex={0}
                className="mt-2 max-h-72 overflow-auto md:max-h-[32rem] rounded-sm border border-line bg-canvas"
              >
                {/* eslint-disable-next-line @next/next/no-img-element -- it never leaves the browser */}
                <img src={address} alt={`${file.name}, as you added it`} className="mx-auto" />
              </div>
            </details>
          )}
          <HoldingsEditor
            accounts={accounts}
            startWith={read.drafts}
            usdRate={read.found?.usdRate}
            isPart
            onSaved={(name, count) => setSaved(`${plural(count, "holding")} saved to ${name}.`)}
            close={onRemove}
          />
        </>
      )}
    </section>
  );
}

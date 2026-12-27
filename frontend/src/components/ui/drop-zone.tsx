"use client";

import { type DragEvent, type ReactNode, useEffect, useId, useRef, useState } from "react";
import { buttonClass } from "./button";
import { Icon } from "./icon";

/** Drop, choose or paste files. Pasting is the quickest way in for a fresh screenshot. */
export function DropZone({
  label,
  accept,
  compact = false,
  disabled = false,
  onFiles,
  children,
}: {
  label: string;
  accept: string;
  compact?: boolean;
  disabled?: boolean;
  onFiles: (files: File[]) => void;
  children?: ReactNode;
}) {
  const id = useId();
  const [over, setOver] = useState(false);
  const latest = useRef(onFiles);

  useEffect(() => {
    latest.current = onFiles;
  });
  useEffect(() => {
    function paste(event: ClipboardEvent) {
      const files = [...(event.clipboardData?.files ?? [])];
      if (files.length === 0) return;
      event.preventDefault();
      latest.current(files);
    }
    if (disabled) return;
    document.addEventListener("paste", paste);
    return () => document.removeEventListener("paste", paste);
  }, [disabled]);

  function drop(event: DragEvent) {
    event.preventDefault();
    setOver(false);
    const files = [...event.dataTransfer.files];
    if (files.length > 0 && !disabled) onFiles(files);
  }

  return (
    <div
      onDragOver={(event) => {
        event.preventDefault();
        setOver(true);
      }}
      onDragLeave={() => setOver(false)}
      onDrop={drop}
      className={`flex flex-col items-center gap-3 rounded-md border-2 border-dashed px-5 text-center transition-colors ${
        over ? "border-accent bg-tint" : "border-line-strong bg-surface"
      } ${compact ? "py-5" : "py-10 sm:py-14"}`}
    >
      {!compact && <Icon name="file" className="size-9 text-accent" />}
      {children}
      <div>
        <input
          id={id}
          type="file"
          multiple
          accept={accept}
          disabled={disabled}
          onChange={(event) => {
            const files = [...(event.target.files ?? [])];
            event.target.value = "";
            if (files.length > 0) onFiles(files);
          }}
          className="peer sr-only"
        />
        <label
          htmlFor={id}
          className={buttonClass(
            compact ? "secondary" : "primary",
            "cursor-pointer peer-focus-visible:outline-3 peer-focus-visible:outline-offset-2 peer-focus-visible:outline-accent",
          )}
        >
          {label}
        </label>
      </div>
    </div>
  );
}

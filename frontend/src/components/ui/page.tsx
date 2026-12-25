import { type ReactNode, useId } from "react";

export function PageHeader({ title, children }: { title: string; children?: ReactNode }) {
  return (
    <header className="mb-8 animate-rise sm:mb-10">
      <h1 className="text-4xl sm:text-5xl">{title}</h1>
      {children && <div className="mt-3 max-w-prose text-lg text-ink-soft">{children}</div>}
    </header>
  );
}

export function Panel({
  title,
  aside,
  children,
}: {
  title: string;
  aside?: ReactNode;
  children: ReactNode;
}) {
  const id = useId();
  return (
    <section aria-labelledby={id} className="animate-rise rounded-md bg-surface p-5 sm:p-7">
      <div className="mb-4 flex flex-wrap items-baseline justify-between gap-x-4 gap-y-1">
        <h2 id={id} className="text-xl">
          {title}
        </h2>
        {aside}
      </div>
      {children}
    </section>
  );
}

export function Disclaimer() {
  return (
    <p className="mt-8 max-w-prose text-sm text-ink-soft">
      This is general information, not financial advice.
    </p>
  );
}

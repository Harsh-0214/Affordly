import { type ReactNode, useId } from "react";

export function PageHeader({ title, children }: { title: string; children?: ReactNode }) {
  return (
    <header className="mb-6 sm:mb-8">
      <h1 className="text-2xl sm:text-3xl">{title}</h1>
      {children && <div className="mt-2 max-w-prose text-ink-soft">{children}</div>}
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
    <section aria-labelledby={id} className="rounded-md bg-paper p-5 sm:p-6">
      <div className="mb-4 flex flex-wrap items-baseline justify-between gap-x-4 gap-y-1">
        <h2 id={id} className="text-lg">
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

import { type ReactNode, useId } from "react";

export function PageHeader({ title, children }: { title: string; children?: ReactNode }) {
  return (
    <header className="mb-7 animate-rise">
      <h1 className="text-4xl sm:text-5xl">{title}</h1>
      {children && <div className="mt-3 max-w-prose text-ink-soft">{children}</div>}
    </header>
  );
}

export function Panel({
  title,
  aside,
  className = "",
  children,
}: {
  title: string;
  aside?: ReactNode;
  className?: string;
  children: ReactNode;
}) {
  const id = useId();
  return (
    <section
      aria-labelledby={id}
      className={`animate-rise rounded-md bg-surface p-5 sm:p-7 ${className}`}
    >
      <div className="mb-6 flex flex-wrap items-baseline justify-between gap-x-4 gap-y-2">
        <h2 id={id} className="card-title">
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

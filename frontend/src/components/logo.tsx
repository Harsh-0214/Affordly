export function Logo() {
  return (
    <span className="inline-flex items-center gap-2.5 text-xl font-bold tracking-tight">
      <svg aria-hidden viewBox="0 0 32 32" className="size-8">
        <rect width="32" height="32" rx="10" fill="var(--color-night)" />
        <path d="M8 25 13.5 7h5L24 25z" fill="var(--color-sky)" />
        <path d="M16 9.5v2.5m0 3v3m0 3.5v3.5" stroke="var(--color-night)" strokeWidth="2" />
      </svg>
      Runway
    </span>
  );
}

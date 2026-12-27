/** Three months in ink, and a marker line under them: the total. */
export function Logo() {
  return (
    <span className="inline-flex items-center gap-2.5 text-xl font-bold tracking-tight">
      <svg aria-hidden viewBox="0 0 32 32" className="size-8">
        <rect width="32" height="32" rx="7" fill="var(--color-night)" />
        <path d="M9.5 19v-3.5M16 19v-7M22.5 19V7.5" stroke="#fff" strokeWidth="4" />
        <path d="M7.5 24h17" stroke="var(--color-marker)" strokeWidth="3" />
      </svg>
      Affordly
    </span>
  );
}

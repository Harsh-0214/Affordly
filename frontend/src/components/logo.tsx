/** An A whose crossbar is a tick: yes, you can afford it. */
export function Logo() {
  return (
    <span className="inline-flex items-center gap-2.5 text-xl font-bold tracking-tight">
      <svg aria-hidden viewBox="0 0 32 32" className="size-8">
        <rect width="32" height="32" rx="10" fill="var(--color-night)" />
        <path
          d="M8 24.5 16 7.5l8 17M12 18.5l3.2 3 5-5.5"
          fill="none"
          stroke="var(--color-fresh)"
          strokeWidth="2.8"
          strokeLinecap="round"
          strokeLinejoin="round"
        />
      </svg>
      Affordly
    </span>
  );
}

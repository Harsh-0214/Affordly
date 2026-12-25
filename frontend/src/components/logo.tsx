export function Logo() {
  return (
    <span className="inline-flex items-center gap-2 text-lg font-bold">
      <svg aria-hidden viewBox="0 0 20 24" className="h-6 w-5">
        <path d="M5 24 8.5 0h3L15 24z" fill="var(--color-sign)" />
        <path
          d="M10 3v4m0 4v4m0 4v4"
          stroke="var(--color-tarmac)"
          strokeWidth="1.4"
          strokeDasharray="none"
        />
      </svg>
      Runway
    </span>
  );
}

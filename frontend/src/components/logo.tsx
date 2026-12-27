/** Three months, each a little better than the last. */
export function Logo() {
  return (
    <span className="inline-flex items-center gap-2.5 text-xl font-extrabold tracking-tight [font-stretch:115%]">
      <svg aria-hidden viewBox="0 0 32 32" className="size-8">
        <rect width="32" height="32" rx="9" className="fill-on-slab" />
        <path
          d="M9 23v-4M16 23v-9M23 23V9"
          className="stroke-slab"
          strokeWidth="4.5"
          strokeLinecap="round"
        />
      </svg>
      Affordly
    </span>
  );
}

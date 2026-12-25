/** Digits roll into place. The real figure is there from the first frame, so it is never wrong. */
export function Rolling({ text }: { text: string }) {
  return (
    <span key={text} className="figure whitespace-nowrap">
      <span className="sr-only">{text}</span>
      <span aria-hidden className="inline-flex">
        {[...text].map((character, index) => (
          <span key={index} className="-my-[0.1em] inline-block overflow-y-clip py-[0.1em]">
            <span
              className="inline-block animate-roll"
              style={{ animationDelay: `${index * 45}ms` }}
            >
              {character}
            </span>
          </span>
        ))}
      </span>
    </span>
  );
}

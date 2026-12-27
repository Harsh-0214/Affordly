import type { ComponentProps } from "react";

const LOOKS = {
  primary:
    "bg-action text-on-action hover:bg-action-deep in-[.on-night]:bg-marker in-[.on-night]:text-night in-[.on-night]:hover:bg-white",
  secondary: "bg-tint text-ink hover:bg-tint-deep",
  quiet: "text-ink underline decoration-line-strong underline-offset-4 hover:decoration-ink",
  danger: "bg-stop text-on-stop hover:brightness-90",
};

export type ButtonLook = keyof typeof LOOKS;

export function buttonClass(look: ButtonLook = "primary", extra = ""): string {
  return `inline-flex min-h-11 items-center justify-center gap-2.5 rounded-sm px-5 py-2 text-center font-semibold transition duration-200 ease-glide active:scale-[0.97] disabled:cursor-not-allowed disabled:opacity-60 ${LOOKS[look]} ${extra}`;
}

type Props = ComponentProps<"button"> & { look?: ButtonLook; busy?: boolean };

export function Button({
  look,
  busy = false,
  className,
  disabled,
  type,
  children,
  ...rest
}: Props) {
  return (
    <button
      type={type ?? "button"}
      className={buttonClass(look, className)}
      disabled={disabled || busy}
      aria-busy={busy || undefined}
      {...rest}
    >
      {busy && (
        <span
          aria-hidden
          className="size-4 animate-spin rounded-full border-2 border-current border-t-transparent"
        />
      )}
      {children}
    </button>
  );
}

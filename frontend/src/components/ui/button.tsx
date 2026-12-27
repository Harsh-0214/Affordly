import type { ComponentProps } from "react";

const LOOKS = {
  primary:
    "bg-action text-on-action hover:bg-action-deep in-[.on-night]:bg-marker in-[.on-night]:text-night in-[.on-night]:hover:bg-white in-[.on-slab]:bg-on-slab in-[.on-slab]:text-white in-[.on-slab]:hover:bg-on-slab-soft",
  secondary:
    "bg-well text-ink hover:bg-tint-deep in-[.on-slab]:bg-on-slab/12 in-[.on-slab]:text-on-slab in-[.on-slab]:hover:bg-on-slab/20",
  quiet: "text-ink underline decoration-line-strong underline-offset-4 hover:decoration-ink",
  danger: "bg-stop text-on-stop hover:brightness-90",
};

export type ButtonLook = keyof typeof LOOKS;

export function buttonClass(look: ButtonLook = "primary", extra = ""): string {
  return `inline-flex min-h-11 items-center justify-center gap-2.5 rounded-full px-6 py-2 text-center font-semibold transition-[background-color,transform,filter,text-decoration-color] duration-150 ease-glide active:scale-[0.97] disabled:cursor-not-allowed disabled:opacity-60 ${LOOKS[look]} ${extra}`;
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

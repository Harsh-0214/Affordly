import type { ComponentProps } from "react";

const LOOKS = {
  primary:
    "bg-night text-white hover:bg-night-soft in-[.on-night]:bg-white in-[.on-night]:text-night in-[.on-night]:hover:bg-ice",
  secondary: "bg-ice text-night hover:bg-sky",
  quiet: "text-ink underline decoration-line-strong underline-offset-4 hover:decoration-ink",
  danger: "bg-stop text-white hover:bg-[#921c31]",
};

export type ButtonLook = keyof typeof LOOKS;

export function buttonClass(look: ButtonLook = "primary", extra = ""): string {
  return `inline-flex min-h-12 items-center justify-center gap-2.5 rounded-full px-6 py-2.5 text-center font-semibold transition duration-200 ease-glide active:scale-[0.97] disabled:cursor-not-allowed disabled:opacity-60 ${LOOKS[look]} ${extra}`;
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

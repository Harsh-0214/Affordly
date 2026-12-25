import type { ComponentProps } from "react";

const LOOKS = {
  primary: "bg-sign text-tarmac hover:bg-sign-deep",
  secondary: "border-2 border-tarmac bg-paper text-tarmac hover:bg-apron",
  quiet: "text-tarmac underline underline-offset-4 hover:decoration-2",
  danger: "bg-stop text-white hover:bg-[#872a14]",
};

export type ButtonLook = keyof typeof LOOKS;

export function buttonClass(look: ButtonLook = "primary", extra = ""): string {
  return `inline-flex min-h-11 items-center justify-center gap-2 rounded-sm px-5 py-2 text-center font-bold transition-colors disabled:cursor-not-allowed disabled:opacity-60 ${LOOKS[look]} ${extra}`;
}

type Props = ComponentProps<"button"> & { look?: ButtonLook; busy?: boolean };

export function Button({ look, busy = false, className, disabled, type, ...rest }: Props) {
  return (
    <button
      type={type ?? "button"}
      className={buttonClass(look, className)}
      disabled={disabled || busy}
      aria-busy={busy || undefined}
      {...rest}
    />
  );
}

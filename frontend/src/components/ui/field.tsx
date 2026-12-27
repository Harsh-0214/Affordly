import { type ComponentProps, type ReactNode, useId } from "react";

const CONTROL =
  "min-h-11 w-full rounded-sm border border-line-strong bg-surface px-3.5 py-2 text-ink transition-colors placeholder:text-ink-soft hover:border-ink aria-invalid:border-2 aria-invalid:border-stop";

type FieldProps = {
  label: string;
  hint?: ReactNode;
  error?: string;
  children: (props: {
    id: string;
    className: string;
    "aria-describedby"?: string;
    "aria-invalid"?: true;
  }) => ReactNode;
};

export function Field({ label, hint, error, children }: FieldProps) {
  const id = useId();
  const described = [hint && `${id}-hint`, error && `${id}-error`].filter(Boolean).join(" ");
  return (
    <div>
      <label htmlFor={id} className="mb-1.5 block font-semibold">
        {label}
      </label>
      {hint && (
        <p id={`${id}-hint`} className="mb-1.5 text-sm text-ink-soft">
          {hint}
        </p>
      )}
      {children({
        id,
        className: CONTROL,
        "aria-describedby": described || undefined,
        "aria-invalid": error ? true : undefined,
      })}
      {error && (
        <p
          id={`${id}-error`}
          className="mt-1 text-sm font-bold text-stop in-[.on-night]:text-stop-soft"
        >
          {error}
        </p>
      )}
    </div>
  );
}

type InputProps = Omit<ComponentProps<"input">, "id" | "className"> &
  Pick<FieldProps, "label" | "hint" | "error">;

export function TextField({ label, hint, error, ...input }: InputProps) {
  return (
    <Field label={label} hint={hint} error={error}>
      {(props) => <input {...input} {...props} />}
    </Field>
  );
}

export function MoneyField({ label, hint, error, ...input }: InputProps) {
  return (
    <Field label={label} hint={hint} error={error}>
      {({ className, ...props }) => (
        <div className="relative">
          <span aria-hidden className="figure absolute inset-y-0 left-4 flex items-center text-ink">
            $
          </span>
          <input
            {...input}
            {...props}
            inputMode="decimal"
            autoComplete="off"
            className={`${className} figure pl-8`}
          />
        </div>
      )}
    </Field>
  );
}

export function CheckField({
  label,
  hint,
  ...input
}: Omit<ComponentProps<"input">, "type" | "id" | "className"> & { label: string; hint?: string }) {
  const id = useId();
  return (
    <div className="flex gap-3">
      <input
        {...input}
        type="checkbox"
        id={id}
        aria-describedby={hint && `${id}-hint`}
        className="mt-0.5 size-6 shrink-0 accent-accent"
      />
      <div>
        <label htmlFor={id} className="font-semibold">
          {label}
        </label>
        {hint && (
          <p id={`${id}-hint`} className="text-sm text-ink-soft">
            {hint}
          </p>
        )}
      </div>
    </div>
  );
}

type SelectProps = Omit<ComponentProps<"select">, "id" | "className"> &
  Pick<FieldProps, "label" | "hint" | "error">;

export function SelectField({ label, hint, error, ...select }: SelectProps) {
  return (
    <Field label={label} hint={hint} error={error}>
      {({ className, ...props }) => (
        <select {...select} {...props} className={`${className} chevron`} />
      )}
    </Field>
  );
}

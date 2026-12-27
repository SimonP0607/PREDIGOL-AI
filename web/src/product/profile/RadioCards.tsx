/**
 * Choices of one word as cards side by side (sheet U03; UX-150, UX-515): the example over its name - «2,05 · Decimal» -. The whole
 * card is the system's radio (`ui/radio-group`): it takes the finger, the keyboard's focus, the role, the state and the test id
 * (`<testId>-<value>`).
 */
import { useId, type ReactNode } from "react";
import { RadioGroup, RadioGroupItem } from "@/components/ui/radio-group";
import { cn } from "@/lib/utils";

export interface RadioCard<T extends string> {
  value: T;
  title: ReactNode;
  example: ReactNode;
}

export function RadioCards<T extends string>({
  value,
  options,
  onChange,
  label,
  testId,
}: {
  value: T;
  options: readonly RadioCard<T>[];
  onChange: (value: T) => void;
  label: string;
  testId: string;
}) {
  const base = useId();
  return (
    <RadioGroup
      value={value}
      onValueChange={(v) => onChange(v as T)}
      aria-label={label}
      data-testid={testId}
      className="grid-cols-3"
    >
      {options.map((o) => {
        const id = `${base}-${o.value}`;
        const on = o.value === value;
        return (
          <label
            key={o.value}
            htmlFor={id}
            className={cn(
              "relative flex min-w-0 cursor-pointer flex-col items-center gap-0.5 rounded-card border px-1 py-3 transition-colors",
              on
                ? "border-primary/70 bg-primary-soft/40"
                : "border-border bg-card hover:bg-elevated",
            )}
          >
            <RadioGroupItem
              id={id}
              value={o.value}
              data-testid={`${testId}-${o.value}`}
              className="absolute inset-0 aspect-auto h-full w-full rounded-card border-0 bg-transparent [&>span]:hidden"
            />
            <span className="numeric font-display text-base font-bold">{o.example}</span>
            <span className="max-w-full break-words text-center text-xs text-muted-foreground">
              {o.title}
            </span>
          </label>
        );
      })}
    </RadioGroup>
  );
}

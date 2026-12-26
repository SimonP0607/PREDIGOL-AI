/**
 * One choice out of a few, as chips in a strip that scrolls sideways when they do not fit (UX-516): the glossary's groups, the
 * forecasts of «Cómo le va a PrediGol», the kinds of Novedades. For two or three short words that share a line there is `Segmented`;
 * this one never cuts a word. A radio group to a screen reader and to the keyboard: one stop of Tab, and the arrows (and Home and
 * End) move the choice.
 */
import { useRef, type KeyboardEvent, type ReactNode } from "react";
import { cn } from "@/lib/utils";
import { ScrollStrip } from "./ScrollStrip";

export interface ChipOption<T extends string> {
  value: T;
  label: ReactNode;
}

export function ChipChoice<T extends string>({
  value,
  onChange,
  options,
  label,
  className,
  testId,
}: {
  value: T;
  onChange: (next: T) => void;
  options: ReadonlyArray<ChipOption<T>>;
  /** What is being chosen: the group's accessible name. */
  label: string;
  className?: string | undefined;
  /** `<testId>` on the group and `<testId>-<value>` on each chip. */
  testId?: string | undefined;
}) {
  const refs = useRef<Array<HTMLButtonElement | null>>([]);
  const move = (to: number) => {
    const at = (to + options.length) % options.length;
    const next = options[at];
    if (!next) return;
    onChange(next.value);
    refs.current[at]?.focus();
  };
  const onKeyDown = (event: KeyboardEvent, at: number) => {
    if (event.key === "ArrowRight" || event.key === "ArrowDown") move(at + 1);
    else if (event.key === "ArrowLeft" || event.key === "ArrowUp") move(at - 1);
    else if (event.key === "Home") move(0);
    else if (event.key === "End") move(options.length - 1);
    else return;
    event.preventDefault();
  };
  return (
    <div role="radiogroup" aria-label={label} data-testid={testId} className={className}>
      {/* py-1: the chips' 44 px reach (tap-y) stays inside the strip */}
      <ScrollStrip className="flex gap-2 py-1">
        {options.map((option, at) => {
          const on = option.value === value;
          return (
            <button
              key={option.value}
              ref={(el) => {
                refs.current[at] = el;
              }}
              type="button"
              role="radio"
              aria-checked={on}
              tabIndex={on ? 0 : -1}
              onClick={() => onChange(option.value)}
              onKeyDown={(event) => onKeyDown(event, at)}
              data-testid={testId ? `${testId}-${option.value}` : undefined}
              className={cn(
                "tap-y relative inline-flex h-9 shrink-0 items-center gap-1.5 whitespace-nowrap rounded-full border px-3.5 text-[0.8125rem] font-semibold transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-inset focus-visible:ring-ring",
                on
                  ? "border-primary/50 bg-primary/12 text-primary"
                  : "border-border bg-card text-muted-foreground hover:border-border-strong hover:text-foreground",
              )}
            >
              {option.label}
            </button>
          );
        })}
      </ScrollStrip>
    </div>
  );
}

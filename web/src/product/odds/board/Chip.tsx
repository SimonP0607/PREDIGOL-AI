/** A chip of a row of choices: one of a set, pressed while it is the one on show. */
import type { ReactNode, Ref } from "react";
import { cn } from "@/lib/utils";

export function Chip({
  on,
  onClick,
  children,
  testId,
  expanded,
  ref,
}: {
  on: boolean;
  onClick: () => void;
  children: ReactNode;
  testId?: string | undefined;
  /** It opens a sheet: whether it is open. */
  expanded?: boolean | undefined;
  ref?: Ref<HTMLButtonElement> | undefined;
}) {
  return (
    <button
      ref={ref}
      type="button"
      {...(expanded === undefined
        ? { "aria-pressed": on }
        : {
            "aria-haspopup": "dialog" as const,
            "aria-expanded": expanded,
            // the market on show is one of its own: the strip brings it into view
            "aria-current": on ? ("true" as const) : undefined,
          })}
      onClick={onClick}
      data-testid={testId}
      className={cn(
        "tap-y relative inline-flex h-9 min-w-11 shrink-0 items-center justify-center gap-1.5 whitespace-nowrap rounded-full border px-2.5 text-[0.8125rem] font-semibold max-[374px]:text-xs sm:px-3.5 transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring",
        on
          ? "border-primary/55 bg-primary-soft text-primary"
          : "border-border text-foreground-soft hover:border-border-strong hover:text-foreground",
      )}
    >
      {children}
    </button>
  );
}

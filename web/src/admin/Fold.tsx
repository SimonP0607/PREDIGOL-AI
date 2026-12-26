/** The console's rows (UX-518): one that opens a part of the page when it is asked for, and one, alike, that leads to another page. */
import { Link } from "@tanstack/react-router";
import { ChevronDown, ChevronRight } from "lucide-react";
import { useState, type ReactNode } from "react";
import { fmtInt } from "@/lib/i18n/format";
import { cn } from "@/lib/utils";

/** A part that opens: its title, how many it holds and, in a line, what is inside. */
export function Fold({
  title,
  count,
  note,
  open,
  lazy = false,
  testId,
  className,
  children,
}: {
  title: string;
  count?: number | undefined;
  note?: string | undefined;
  open?: boolean | undefined;
  /** What is inside is drawn - and asked for - the first time it opens. */
  lazy?: boolean | undefined;
  testId?: string | undefined;
  className?: string | undefined;
  children: ReactNode;
}) {
  const [seen, setSeen] = useState(!lazy || open === true);
  return (
    <details
      className={cn("surface-panel group/fold overflow-hidden rounded-card", className)}
      data-testid={testId}
      open={open}
      onToggle={(e) => {
        if (e.currentTarget.open) setSeen(true);
      }}
    >
      <summary className="flex min-h-14 cursor-pointer list-none items-center gap-3 px-4 py-3 transition-colors hover:bg-elevated focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-inset focus-visible:ring-ring [&::-webkit-details-marker]:hidden">
        <span className="min-w-0 flex-1">
          <span className="flex flex-wrap items-baseline gap-x-2">
            <h2 className="text-title">{title}</h2>
            {count === undefined ? null : (
              <span className="numeric rounded-full bg-foreground/[0.07] px-2 py-0.5 text-caption font-semibold text-foreground-soft">
                {fmtInt(count)}
              </span>
            )}
          </span>
          {note ? <span className="block text-caption text-muted-foreground">{note}</span> : null}
        </span>
        <ChevronDown
          aria-hidden
          className="h-4 w-4 shrink-0 text-subtle-foreground transition-transform group-open/fold:rotate-180 motion-reduce:transition-none"
        />
      </summary>
      <div className="border-t border-border/70">{seen ? children : null}</div>
    </details>
  );
}

/** A row that leads to the page where the rest is. */
export function LinkRow({
  to,
  title,
  note,
  testId,
}: {
  to: string;
  title: string;
  note?: string | undefined;
  testId?: string | undefined;
}) {
  return (
    <Link
      to={to as never}
      data-testid={testId}
      className="surface-panel flex min-h-14 items-center gap-3 rounded-card px-4 py-3 transition-colors hover:bg-elevated"
    >
      <span className="min-w-0 flex-1">
        <span className="block text-title">{title}</span>
        {note ? (
          <span className="block break-words text-caption text-muted-foreground">{note}</span>
        ) : null}
      </span>
      <ChevronRight aria-hidden className="h-4 w-4 shrink-0 text-subtle-foreground" />
    </Link>
  );
}

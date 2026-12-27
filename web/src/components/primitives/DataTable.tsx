import { useCallback, useRef, useState } from "react";
import { Loading } from "@/components/system/Loading";
import { cn } from "@/lib/utils";
import { t } from "@/lib/i18n";
import { int } from "@/lib/format";
import { useScrollCue, type ScrollCue } from "@/lib/scrollCue";
import { Hint } from "@/components/system/Hint";

export function TableShell({
  children,
  className,
  compact = false,
}: {
  children: React.ReactNode;
  className?: string;
  /** Drop the 36rem minimum width: for narrow tables that fit a side column. */
  compact?: boolean;
}) {
  // A table wider than a phone or a tablet scrolls inside its card; its edge fades where columns wait beyond it.
  // `relative` keeps what is positioned inside the table (a level's `sr-only` words) inside this box: without it they
  // escaped to the page and widened it on a phone (the matrix console scrolled sideways to 1016 px at 390, UX-323).
  const shell = useRef<HTMLDivElement>(null);
  // Columns that wait beyond the edge are reached with the keyboard too: by a control of the table or, without one, by the table itself
  // (WCAG 2.1.1, UX-518).
  const [stop, setStop] = useState(false);
  const onCue = useCallback(({ start, end }: ScrollCue) => {
    setStop(
      (start || end) && !shell.current?.querySelector("a[href], button, input, select, summary"),
    );
  }, []);
  useScrollCue(shell, onCue);
  return (
    <div
      ref={shell}
      tabIndex={stop ? 0 : undefined}
      className={cn(
        "scroll-fade relative w-full overflow-x-auto focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-inset focus-visible:ring-ring",
        className,
      )}
    >
      <table
        className={cn("w-full border-collapse text-sm", compact ? "min-w-0" : "min-w-[36rem]")}
      >
        {children}
      </table>
    </div>
  );
}

export function THead({ children }: { children: React.ReactNode }) {
  return (
    <thead className="sticky top-0 z-10 bg-card">
      <tr className="border-b border-border">{children}</tr>
    </thead>
  );
}

export function TH({
  children,
  align = "left",
  className,
  title,
}: {
  children: React.ReactNode;
  align?: "left" | "right" | "center";
  className?: string;
  title?: string;
}) {
  return (
    <th
      scope="col"
      className={cn(
        // A header with a control in it (a definition, a sort) is a 44 px row on a touch screen: shorter, the
        // table's scroll box clipped the control's reach to 38 px (mobile UX audit, Admin on a tablet).
        "px-3 py-2 text-label font-semibold text-subtle-foreground whitespace-nowrap pointer-coarse:has-[button]:h-11",
        align === "right" && "text-right",
        align === "center" && "text-center",
        align === "left" && "text-left",
        className,
      )}
    >
      {/* A column's definition opens on a tap as well as on hover: the native title never shows on a phone. */}
      <Hint text={title}>{children}</Hint>
    </th>
  );
}

export function TRow({
  children,
  onClick,
  selected,
  className,
  "data-testid": testId,
}: {
  children: React.ReactNode;
  onClick?: () => void;
  selected?: boolean;
  className?: string;
  "data-testid"?: string;
}) {
  return (
    <tr
      data-testid={testId}
      onClick={onClick}
      tabIndex={onClick ? 0 : undefined}
      onKeyDown={
        onClick
          ? (e) => {
              if (e.key === "Enter" || e.key === " ") {
                e.preventDefault();
                onClick();
              }
            }
          : undefined
      }
      className={cn(
        "border-b border-border/60 transition-colors last:border-0",
        onClick &&
          "cursor-pointer hover:bg-elevated/70 focus:bg-elevated focus:outline-none focus-visible:ring-1 focus-visible:ring-ring",
        selected && "bg-primary/8 hover:bg-primary/10",
        className,
      )}
    >
      {children}
    </tr>
  );
}

export function TD({
  children,
  align = "left",
  className,
  colSpan,
}: {
  children: React.ReactNode;
  align?: "left" | "right" | "center";
  className?: string;
  colSpan?: number;
}) {
  return (
    <td
      colSpan={colSpan}
      className={cn(
        "px-3 py-2.5 align-middle",
        align === "right" && "text-right",
        align === "center" && "text-center",
        className,
      )}
    >
      {children}
    </td>
  );
}

export function TableSkeleton({ rows = 6, cols = 6 }: { rows?: number; cols?: number }) {
  return (
    <Loading className="space-y-2 p-4">
      {Array.from({ length: rows }).map((_, r) => (
        <div key={r} className="flex gap-3">
          {Array.from({ length: cols }).map((_, c) => (
            <div
              key={c}
              className="h-4 flex-1 animate-pulse rounded bg-muted"
              style={{ animationDelay: `${(r * cols + c) * 20}ms` }}
            />
          ))}
        </div>
      ))}
    </Loading>
  );
}

/** Sortable column header. Announces sort state via aria-sort. */
export function SortableTH({
  children,
  active,
  direction,
  onClick,
  align = "left",
  className,
  title,
}: {
  children: React.ReactNode;
  active: boolean;
  direction: "asc" | "desc";
  onClick: () => void;
  align?: "left" | "right" | "center";
  className?: string;
  title?: string;
}) {
  return (
    <th
      scope="col"
      title={title}
      aria-sort={active ? (direction === "asc" ? "ascending" : "descending") : "none"}
      className={cn(
        // A header with a control in it (a definition, a sort) is a 44 px row on a touch screen: shorter, the
        // table's scroll box clipped the control's reach to 38 px (mobile UX audit, Admin on a tablet).
        "px-3 py-2 text-label font-semibold text-subtle-foreground whitespace-nowrap pointer-coarse:has-[button]:h-11",
        align === "right" && "text-right",
        align === "center" && "text-center",
        className,
      )}
    >
      <button
        type="button"
        onClick={onClick}
        className={cn(
          "inline-flex items-center gap-1 rounded transition-colors hover:text-foreground focus-visible:outline-none focus-visible:ring-1 focus-visible:ring-ring",
          active && "text-foreground",
          align === "right" && "flex-row-reverse",
        )}
      >
        {children}
        <span aria-hidden className="text-[0.65em] opacity-70">
          {active ? (direction === "asc" ? "▲" : "▼") : "↕"}
        </span>
      </button>
    </th>
  );
}

/** Mobile representation of a table row: label/value stack instead of scroll. */
export function CardRow({
  title,
  subtitle,
  badges,
  fields,
  onClick,
  footer,
}: {
  title: React.ReactNode;
  subtitle?: React.ReactNode;
  badges?: React.ReactNode;
  fields: Array<{ label: string; value: React.ReactNode }>;
  onClick?: () => void;
  footer?: React.ReactNode;
}) {
  const Wrapper = onClick ? "button" : "div";
  return (
    <Wrapper
      {...(onClick ? { type: "button" as const, onClick } : {})}
      className={cn(
        "w-full border-b border-border/60 px-4 py-3 text-left last:border-0",
        onClick &&
          "transition-colors hover:bg-elevated/70 focus-visible:outline-none focus-visible:ring-1 focus-visible:ring-ring",
      )}
    >
      <div className="flex items-start justify-between gap-3">
        <div className="min-w-0">
          <div className="truncate text-sm">{title}</div>
          {subtitle ? (
            <div className="truncate text-caption text-subtle-foreground">{subtitle}</div>
          ) : null}
        </div>
        {badges ? <div className="flex shrink-0 flex-wrap justify-end gap-1">{badges}</div> : null}
      </div>
      <dl className="mt-2.5 grid grid-cols-2 gap-x-4 gap-y-1.5">
        {fields.map((f) => (
          <div key={f.label} className="flex items-baseline justify-between gap-2">
            <dt className="text-caption uppercase tracking-wider text-subtle-foreground">
              {f.label}
            </dt>
            <dd className="numeric text-xs">{f.value}</dd>
          </div>
        ))}
      </dl>
      {footer ? <div className="mt-2">{footer}</div> : null}
    </Wrapper>
  );
}

/**
 * A long table, a page at a time: the first `step` rows, then a button for the next
 * `step` and one for all of them. The rows are rendered by `children`.
 */
export function LimitedRows<T>({
  rows,
  step = 50,
  children,
}: {
  rows: T[];
  step?: number;
  children: (shown: T[]) => React.ReactNode;
}) {
  const [limit, setLimit] = useState(step);
  const shown = rows.length > limit ? rows.slice(0, limit) : rows;
  const rest = rows.length - shown.length;
  return (
    <>
      {children(shown)}
      {rest > 0 ? (
        <div
          className="flex flex-wrap items-center justify-center gap-3 border-t border-border px-4 py-2.5 text-xs"
          data-testid="limited-rows"
        >
          <span className="text-subtle-foreground">
            {t("admin.ui.showingRows", { shown: int(shown.length), total: int(rows.length) })}
          </span>
          <button
            type="button"
            onClick={() => setLimit((l) => l + step)}
            className="rounded-md border border-border px-2.5 py-1 font-medium hover:bg-elevated pointer-coarse:min-h-11 focus-visible:outline-none focus-visible:ring-1 focus-visible:ring-ring"
          >
            {t("admin.ui.showMore", { n: int(Math.min(step, rest)) })}
          </button>
          <button
            type="button"
            onClick={() => setLimit(rows.length)}
            className="rounded-md px-1.5 py-1 text-primary hover:underline pointer-coarse:min-h-11 focus-visible:outline-none focus-visible:ring-1 focus-visible:ring-ring"
          >
            {t("admin.ui.showAll")}
          </button>
        </div>
      ) : null}
    </>
  );
}

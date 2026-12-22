/**
 * The zone marks of a table, drawn (UX-325, UX-326): a row's mark and the legend under the table. What each row carries, and
 * where it comes from (the season's rules or the provider's words), is decided in `zoneMarkModel.ts`.
 */
import type { TableRow } from "@/lib/api/v1/types_center";
import { cn } from "@/lib/utils";
import type { ZoneMark } from "@/product/teams/phaseTable";
import { MARK_CLASS, markOf, zt } from "./zoneMarkModel";

/** A row's mark: its meaning (and its own place) for a screen reader, the same on hover; an empty slot keeps the column even. */
export function RowMark({
  row,
  reviewed,
  size = "regular",
}: {
  row: TableRow;
  reviewed: boolean;
  size?: "regular" | "compact";
}) {
  const info = markOf(row, reviewed);
  const box = size === "compact" ? "h-3 w-1" : "h-3.5 w-1";
  if (!info)
    return <span aria-hidden className={cn(box, "shrink-0 rounded-full bg-transparent")} />;
  return (
    <span
      role="img"
      aria-label={info.said}
      title={info.detail ?? info.meaning}
      data-mark={info.mark}
      className={cn(box, "shrink-0 rounded-full", MARK_CLASS[info.mark])}
    />
  );
}

/** The legend: one item per mark the table has, and where the marks come from. Nothing when the table has none. */
export function MarksLegend({
  marks,
  reviewed,
  testId,
  className,
}: {
  marks: readonly ZoneMark[];
  reviewed: boolean;
  testId?: string;
  className?: string;
}) {
  if (marks.length === 0) return null;
  return (
    <p
      className={cn(
        "flex flex-wrap items-center gap-x-4 gap-y-1 text-caption text-muted-foreground",
        className,
      )}
      data-testid={testId}
      data-reviewed={reviewed ? "true" : "false"}
    >
      {marks.map((m) => (
        <span key={m} className="inline-flex items-center gap-1.5">
          <span aria-hidden className={cn("h-3 w-1 rounded-full", MARK_CLASS[m])} />
          {zt(m)}
        </span>
      ))}
      <span>{zt(reviewed ? "sourceRules" : "sourceProvider")}</span>
    </p>
  );
}

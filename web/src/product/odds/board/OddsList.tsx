/**
 * The day's matches in groups that open and close (UX-514), as Partidos has them: a league with its crest and how many matches it has, or
 * an hour. The big leagues and the reader's own come open and the rest closed, one line each; the names of the columns are said once, in
 * the group's own header on a phone and over the table on a wide screen, and stay in sight while its matches scroll past.
 */
import { Fragment, useState, type ReactNode } from "react";
import { ChevronDown } from "lucide-react";
import { t } from "../oddsText";
import { cn } from "@/lib/utils";
import { firstOf } from "@/product/matches/open";
import type { ColumnGroup } from "./columns";
import type { OddsLine } from "./model";
import { gridOf, StackedRow, WideRow, type RowsEnv } from "./OddsRows";

export interface ListGroup {
  id: number;
  /** The league with its crest, or the hour. */
  heading: ReactNode;
  items: readonly OddsLine[];
  /** How many matches show before «Ver los N partidos»; none: all of them. */
  limit?: number | undefined;
}

const HEADER =
  "flex min-h-11 w-full items-center gap-2 py-2 text-left transition-colors hover:bg-elevated/40 focus-visible:outline-none focus-visible:ring-1 focus-visible:ring-inset focus-visible:ring-ring";

function GroupButton({
  group,
  open,
  controls,
  onToggle,
  className,
}: {
  group: ListGroup;
  open: boolean;
  controls: string;
  onToggle: (id: number, open: boolean) => void;
  className?: string;
}) {
  return (
    <button
      type="button"
      onClick={() => onToggle(group.id, !open)}
      aria-expanded={open}
      aria-controls={controls}
      className={cn(HEADER, className)}
    >
      {group.heading}
      <span className="ml-auto flex shrink-0 items-center gap-2 pl-1">
        <span className="numeric text-caption text-subtle-foreground">
          {t("matches.group.count", { count: group.items.length })}
        </span>
        <ChevronDown
          aria-hidden
          className={cn(
            "h-4 w-4 text-subtle-foreground transition-transform",
            open && "rotate-180",
          )}
        />
      </span>
    </button>
  );
}

/** The matches of an open group, and the way to the ones past its limit. */
function Rows({
  group,
  id,
  env,
  stacked,
  own,
}: {
  group: ListGroup;
  id: string;
  env: RowsEnv;
  stacked: boolean;
  own: (line: OddsLine) => boolean;
}) {
  const [all, setAll] = useState(false);
  const first = firstOf({ items: group.items }, group.limit, own);
  const cut = first.length < group.items.length;
  const Row = stacked ? StackedRow : WideRow;
  return (
    <ul id={id} className="divide-y divide-border/60">
      {(all ? group.items : first).map((line) => (
        <Row key={line.id} line={line} env={env} />
      ))}
      {cut ? (
        <li>
          <button
            type="button"
            onClick={() => setAll((v) => !v)}
            aria-expanded={all}
            aria-controls={id}
            data-testid="odds-group-more"
            className={cn(HEADER, "justify-between px-3 text-sm font-semibold")}
          >
            {all
              ? t("matches.group.fewer")
              : t("matches.group.viewAll", { count: group.items.length })}
            <ChevronDown
              aria-hidden
              className={cn("h-4 w-4 text-subtle-foreground", all && "rotate-180")}
            />
          </button>
        </li>
      ) : null}
    </ul>
  );
}

/** The columns' names, for the eye: each price says its own selection to a screen reader. */
function Labels({ group, className }: { group: ColumnGroup; className?: string }) {
  if (!group.labels) return null;
  return (
    <div
      aria-hidden
      className={cn("grid gap-1.5 text-center text-caption text-muted-foreground", className)}
      style={{ gridTemplateColumns: `repeat(${group.size}, minmax(0, 1fr))` }}
    >
      {group.labels.map((label, i) => (
        <span key={i} className="break-words">
          {label}
        </span>
      ))}
    </div>
  );
}

function WideHead({ columns, aside }: Pick<RowsEnv, "columns" | "aside">) {
  return (
    <div
      aria-hidden
      data-testid="odds-head"
      className="sticky top-[var(--app-sticky-top)] z-[15] grid items-end gap-x-2.5 rounded-t-card border-b border-border bg-card px-3 py-2.5"
      style={gridOf(columns, aside)}
    >
      {aside === "time" ? <span /> : null}
      <span className="text-caption text-muted-foreground">{t("oddspage.match")}</span>
      {columns.map((c) => (
        <div key={c.key} className="space-y-1">
          {c.title ? (
            <p className="text-center text-xs font-semibold text-foreground-soft">{c.title}</p>
          ) : null}
          <Labels group={c} className="gap-1" />
        </div>
      ))}
    </div>
  );
}

export function OddsList({
  groups,
  isOpen,
  own,
  onToggle,
  env,
  wide,
  after,
}: {
  groups: readonly ListGroup[];
  isOpen: (group: ListGroup) => boolean;
  /** The reader's own matches are in sight wherever they are in a long league. */
  own: (line: OddsLine) => boolean;
  onToggle: (id: number, open: boolean) => void;
  env: RowsEnv;
  wide: boolean;
  /** What goes after the first group that is open: the prices above the fair one. */
  after?: ReactNode;
}) {
  const stacked = !wide || env.columns.some((c) => c.size > 3);
  const firstOpen = groups.findIndex(isOpen);
  if (wide)
    return (
      <div className="card-surface" data-testid="odds-list">
        {stacked ? null : <WideHead columns={env.columns} aside={env.aside} />}
        {groups.map((g, i) => {
          const open = isOpen(g);
          const id = `odds-group-${g.id}`;
          return (
            <section
              key={g.id}
              data-testid="odds-group"
              data-group={g.id}
              data-open={open ? "true" : "false"}
              className={cn(i > 0 && "border-t border-border/70")}
            >
              <h2 className={cn("font-sans", open && "border-b border-border/60")}>
                <GroupButton
                  group={g}
                  open={open}
                  controls={id}
                  onToggle={onToggle}
                  className={cn(
                    "bg-foreground/[0.02] px-3",
                    i === 0 && stacked && "rounded-t-card",
                    i === groups.length - 1 && !open && "rounded-b-card",
                  )}
                />
              </h2>
              {open ? <Rows group={g} id={id} env={env} stacked={stacked} own={own} /> : null}
            </section>
          );
        })}
      </div>
    );
  return (
    <div data-testid="odds-list">
      {groups.map((g, i) => {
        const open = isOpen(g);
        const id = `odds-group-${g.id}`;
        const [before, next] = [groups[i - 1], groups[i + 1]];
        // closed ones one after another are one card with a line between them, a table of contents of the day
        const up = !open && before !== undefined && !isOpen(before);
        const down = !open && next !== undefined && !isOpen(next);
        const labels = env.columns[0];
        return (
          <Fragment key={g.id}>
            <section
              data-testid="odds-group"
              data-group={g.id}
              data-open={open ? "true" : "false"}
              className={cn(
                "card-surface",
                i > 0 && !up && "mt-2.5",
                up && "rounded-t-none border-t-0",
                down && "rounded-b-none",
              )}
            >
              <div
                className={cn(
                  "sticky top-[calc(var(--app-sticky-top)+var(--odds-bar-h,0px))] z-[15] bg-card",
                  open ? "rounded-t-card border-b border-border/70" : "rounded-[inherit]",
                )}
              >
                <h2 className="font-sans">
                  <GroupButton
                    group={g}
                    open={open}
                    controls={id}
                    onToggle={onToggle}
                    className="rounded-[inherit] px-3"
                  />
                </h2>
                {open && labels ? (
                  <Labels group={labels} className="px-3 pb-1.5 max-[309px]:hidden" />
                ) : null}
              </div>
              {open ? <Rows group={g} id={id} env={env} stacked own={own} /> : null}
            </section>
            {i === firstOpen ? after : null}
          </Fragment>
        );
      })}
    </div>
  );
}

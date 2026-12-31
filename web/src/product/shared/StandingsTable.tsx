/**
 * A league table as the Match Center draws it (plan F2): every number named by its short label, with the long one on a tap, on
 * hover and for assistive technology, and the rows of the teams that matter highlighted. Shared by the Match Center
 * (`ContextBlocks.tsx`) and a competition's page (plan PM, PM-09-04; UX-178).
 */
import { Hint } from "@/components/system/Hint";
import type { TableRow } from "@/lib/api/v1/types_center";
import { t } from "@/lib/i18n";
import { fmtInt, fmtLine } from "@/lib/i18n/format";
import { cn } from "@/lib/utils";
import { Fragment } from "react";
import { TableTeam } from "./TableTeam";
import { dockedIn, rankedRows, type Split } from "./standings";
import { marksIn } from "./zoneMarkModel";
import { MarksLegend, RowMark } from "./zoneMarks";

/** Widths of the figure columns. The tables are `table-fixed`: the header row is the first row, so it is what sets them. */
const COLUMN_WIDTHS = {
  // under 300 px each figure keeps only what it needs: «Bournemouth» and «Manchester» were cut in two (UX-505)
  regular: {
    rank: "w-8 max-[299px]:w-6",
    played: "w-9 max-[299px]:w-7",
    diff: "w-11 max-[299px]:w-9",
    points: "w-10 max-[299px]:w-8",
  },
  compact: {
    rank: "w-7 max-[299px]:w-6",
    played: "w-8 max-[299px]:w-7",
    diff: "w-10 max-[299px]:w-9",
    points: "w-9 max-[299px]:w-8",
  },
} as const;

/**
 * The header both tables of this block share (plan F2): a number in a table is never bare. Each column is named by its short
 * label, with the long one on a tap, on hover and for assistive technology (`Hint`).
 */
export function StandingsHead({ size }: { size: keyof typeof COLUMN_WIDTHS }) {
  const w = COLUMN_WIDTHS[size];
  return (
    <thead>
      <tr className="text-caption text-subtle-foreground">
        <th scope="col" className={cn(w.rank, "pb-1.5 text-left font-medium")}>
          <Hint text={t("match.standings.rankLong")}>{t("match.standings.rank")}</Hint>
        </th>
        <th scope="col" className="pb-1.5 text-left font-medium">
          {t("match.standings.team")}
        </th>
        <th scope="col" className={cn(w.played, "pb-1.5 text-right font-medium")}>
          <Hint text={t("match.standings.playedLong")}>{t("match.standings.played")}</Hint>
        </th>
        <th scope="col" className={cn(w.diff, "pb-1.5 text-right font-medium")}>
          <Hint text={t("match.standings.goalDiffLong")}>{t("match.standings.goalDiff")}</Hint>
        </th>
        <th scope="col" className={cn(w.points, "pb-1.5 text-right font-medium")}>
          <Hint text={t("match.standings.pointsLong")}>{t("match.standings.points")}</Hint>
        </th>
      </tr>
    </thead>
  );
}

/**
 * One table of the full view, named for assistive technology, with the two teams of the match highlighted. With `marks` (the
 * Match Center, as láminas int-02 and P11 draw it; UX-326), each row carries its zone mark and a legend follows: by the season's
 * rules when the table says its zones were reviewed (`reviewed`, IA-391), else by the provider's words. A competition's page
 * marks them too since UX-363.
 */
export function FullTable({
  rows,
  mine,
  label,
  marks = false,
  reviewed = false,
  opens = false,
  split = "all",
  whole,
}: {
  rows: TableRow[];
  mine: ReadonlySet<number>;
  label: string;
  marks?: boolean;
  reviewed?: boolean;
  /** Each team opens its page (UX-530): on a competition's. Inside a match the table is there to be read, with its two teams marked. */
  opens?: boolean;
  /** The games it counts (UX-331): all, or the home or away ones ranked by points (zones belong to the whole table). */
  split?: Split;
  /** The table `rows` are a part of, when only some of its places are drawn (UX-623): where some are missing, it shows. */
  whole?: readonly TableRow[] | undefined;
}) {
  const zoned = marks && split === "all";
  const legend = zoned ? marksIn(rows, reviewed) : [];
  return (
    <>
      <FullTableBody
        rows={rows}
        mine={mine}
        label={label}
        marks={zoned}
        reviewed={reviewed}
        opens={opens}
        split={split}
        part={whole !== undefined}
      />
      <MarksLegend marks={legend} reviewed={reviewed} testId="table-marks" className="mt-2" />
      {split === "all" ? <DockedNote rows={rows} whole={whole ?? rows} className="mt-2" /> : null}
    </>
  );
}

/** The points a decision took from a club, under its table: without them, its place has no reason (UX-574). */
export function DockedNote({
  rows,
  whole = rows,
  className,
}: {
  /** The ones drawn. */
  rows: readonly TableRow[];
  /** The table they come from, when it is drawn in part. */
  whole?: readonly TableRow[];
  className?: string;
}) {
  const docked = dockedIn(whole).filter((d) => rows.includes(d.row));
  const [only] = docked;
  if (!only) return null;
  return (
    <p className={cn("text-caption text-muted-foreground", className)} data-testid="table-docked">
      {docked.length === 1
        ? t("match.standings.docked", { team: only.row.team, count: only.points })
        : t("match.standings.dockedMany", {
            teams: docked.map((d) => `${d.row.team}, ${fmtInt(d.points)}`).join(" · "),
          })}
    </p>
  );
}

function FullTableBody({
  rows,
  mine,
  label,
  marks,
  reviewed,
  opens,
  split,
  part,
}: {
  rows: TableRow[];
  mine: ReadonlySet<number>;
  label: string;
  marks: boolean;
  reviewed: boolean;
  opens: boolean;
  split: Split;
  part: boolean;
}) {
  return (
    <table className="w-full table-fixed text-xs">
      <caption className="sr-only">{label}</caption>
      <StandingsHead size="compact" />
      <tbody className="divide-y divide-border/40">
        {rankedRows(rows, split).map(({ rank, row, figures: f }, i, all) => (
          <Fragment key={row.team_id}>
            {part && i > 0 && rank - (all[i - 1]?.rank ?? rank) > 1 ? (
              <tr data-testid="table-gap">
                <td colSpan={5} className="py-0.5 pl-0.5 text-muted-foreground">
                  <span aria-hidden>⋯</span>
                  <span className="sr-only">{t("match.glance.between")}</span>
                </td>
              </tr>
            ) : null}
            <tr className={cn(mine.has(row.team_id) && "bg-primary/8 font-semibold")}>
              <td className="numeric py-1 text-muted-foreground">
                {marks ? (
                  <span className="inline-flex items-center gap-1.5">
                    <RowMark row={row} reviewed={reviewed} size="compact" />
                    {rank}
                  </span>
                ) : (
                  rank
                )}
              </td>
              <td className="py-1 pr-2">
                <TableTeam
                  id={row.team_id}
                  here={!opens}
                  name={row.team}
                  logo={row.team_logo}
                  size={16}
                  wrap
                  yields
                />
              </td>
              <td className="numeric py-1 text-right text-muted-foreground">{f.played}</td>
              <td className="numeric py-1 text-right">{fmtLine(f.goalDiff, true)}</td>
              <td className="numeric py-1 text-right font-semibold">{f.points}</td>
            </tr>
          </Fragment>
        ))}
      </tbody>
    </table>
  );
}

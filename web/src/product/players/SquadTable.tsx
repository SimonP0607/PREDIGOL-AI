/**
 * A squad as a table that sorts by column, by position: the tab «Plantilla» of a club or a national side (UX-350), with each one's
 * number and whether he may miss the next match. Every column fits a phone: nothing to slide. A figure the API does not tell is «—»
 * and goes last, never a 0.
 */
import { useMemo, useState } from "react";
import { Link } from "@tanstack/react-router";
import { ArrowDown } from "lucide-react";
import { PlayerPhoto } from "@/components/football/Logos";
import type { PlayerSummary } from "@/lib/api/v1/types_center";
import { intlTag, t as base } from "@/lib/i18n";
import { cn } from "@/lib/utils";
import { squadGroups } from "@/product/teams/model";
import { t } from "@/product/teams/teamTableText";
import { measured, sortSquad, squadFigure, type SquadSort } from "./squad";
import { useOfWomen } from "@/product/shared/Women";

const SORTS: readonly SquadSort[] = ["apps", "minutes", "goals", "assists", "rating"];
/** On a phone of 360 px the figures take what they need, so that «Donnarumma» and «Braithwaite» are whole (UX-407). */
const WIDTH: Record<SquadSort, string> = {
  apps: "w-9 max-[379px]:w-7 sm:w-20 lg:w-28",
  minutes: "w-12 max-[379px]:w-[2.625rem] sm:w-20 lg:w-28",
  goals: "w-7 max-[379px]:w-[1.625rem] sm:w-16 lg:w-24",
  assists: "w-7 max-[379px]:w-[1.625rem] sm:w-24 lg:w-32",
  rating: "w-11 max-[379px]:w-[2.375rem] sm:w-24 lg:w-32",
};
/** Under 320 px a column of 50 px broke «Quiroga» in two: of five figures, the minutes, the goals and the rating stay (UX-511). */
const ONLY_WIDER: ReadonlySet<SquadSort> = new Set(["apps", "assists"]);
const STATE_TONE = {
  baja: "bg-negative-soft text-negative",
  duda: "bg-warning-soft text-warning",
  sancionado: "bg-negative-soft text-negative",
} as const;

export type AbsenceState = keyof typeof STATE_TONE;

/** «Baja», «Duda» or «Sancionado»: the word and its colour. */
export function StatePill({ state }: { state: AbsenceState }) {
  const her = useOfWomen();
  return (
    <span
      className={cn(
        "shrink-0 rounded-full px-2 py-0.5 text-micro font-semibold max-[379px]:px-1.5",
        STATE_TONE[state],
      )}
      data-state={state}
    >
      {her(t(`teamtable.state.${state}`))}
    </span>
  );
}

function figureText(p: PlayerSummary, col: SquadSort, locale: string): string {
  const v = squadFigure(p, col);
  if (v === null) return "—";
  const digits = col === "rating" ? 1 : 0;
  return new Intl.NumberFormat(locale, {
    minimumFractionDigits: digits,
    maximumFractionDigits: digits,
  }).format(v);
}

/** Goalkeepers, defenders, midfielders and forwards apart, each sorted by the column. */
export function SquadTable({
  players,
  stateOf,
}: {
  players: readonly PlayerSummary[];
  stateOf: (playerId: number) => AbsenceState | null;
}) {
  const [picked, setCol] = useState<SquadSort>("minutes");
  const locale = intlTag();
  const her = useOfWomen();
  // without a match of anyone, only who they are; and a column nobody has a figure in is left out (UX-379), never drawn as zeros
  const told = measured(players);
  const columns = told ? SORTS.filter((c) => players.some((p) => squadFigure(p, c) !== null)) : [];
  // where how many matches each one played is not known (UX-385), by goals
  const col = columns.length === 0 || columns.includes(picked) ? picked : columns[0]!;
  const wider = (c: SquadSort) =>
    columns.length === SORTS.length && ONLY_WIDER.has(c) && "max-[319px]:hidden";
  const groups = useMemo(
    () => squadGroups(players).map((g) => ({ ...g, players: sortSquad(g.players, col) })),
    [players, col],
  );
  return (
    <table className="w-full table-fixed border-collapse text-sm" data-testid="squad-table">
      <colgroup>
        <col />
        {columns.map((c) => (
          <col key={c} className={cn(WIDTH[c], wider(c))} />
        ))}
      </colgroup>
      <thead className={cn(!told && "sr-only")}>
        <tr className="border-b border-border text-caption text-muted-foreground">
          <th scope="col" className="py-1 text-left font-medium">
            {her(t("teamtable.squad.player"))}
          </th>
          {columns.map((c) => (
            <th
              key={c}
              scope="col"
              aria-sort={col === c ? "descending" : "none"}
              className={cn("py-1 text-right font-medium", wider(c))}
            >
              <button
                type="button"
                onClick={() => setCol(c)}
                data-testid={`squad-sort-${c}`}
                className={cn(
                  "relative inline-flex min-h-9 w-full items-center justify-end gap-0.5 rounded-md focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring pointer-coarse:min-h-11",
                  col === c && "font-semibold text-foreground",
                )}
              >
                {col === c ? <ArrowDown aria-hidden className="h-3 w-3 shrink-0" /> : null}
                <span className="sm:hidden">{t(`teamtable.squad.${c}`)}</span>
                <span className="hidden sm:inline">{t(`teamtable.squad.wide.${c}`)}</span>
                <span className="sr-only">
                  {". "}
                  {t("teamtable.squad.sortBy", { col: t(`teamtable.squad.long.${c}`) })}
                </span>
              </button>
            </th>
          ))}
        </tr>
      </thead>
      {groups.map((g) => (
        <tbody key={g.group} className="divide-y divide-border">
          <tr>
            <th
              scope="rowgroup"
              // never more columns than the narrowest table has: the ones it asked for took their share of the name's
              colSpan={Math.min(4, columns.length + 1)}
              className="pb-1 pt-4 text-left text-overline text-subtle-foreground"
            >
              {her(base(`profiles.positions.${g.group}`))}
            </th>
          </tr>
          {g.players.map((p) => {
            const state = stateOf(p.id);
            return (
              <tr key={p.id} data-testid="squad-row">
                <th scope="row" className="py-2 pr-2 text-left font-normal max-[349px]:pr-0.5">
                  <Link
                    to="/players/$playerId"
                    params={{ playerId: String(p.id) }}
                    className="tap-y relative flex min-h-9 min-w-0 items-center gap-2 rounded-md hover:text-primary focus-visible:outline-none focus-visible:ring-1 focus-visible:ring-ring sm:gap-3"
                  >
                    {/* on the narrowest phones the name needs the face's room (UX-427) */}
                    <PlayerPhoto
                      src={p.photo_url ?? null}
                      name={p.name}
                      size={28}
                      className="max-[349px]:hidden"
                    />
                    <span className="min-w-0">
                      <span className="block break-words font-semibold leading-tight">
                        {p.name}
                      </span>
                      {p.shirt_number || state ? (
                        <span className="mt-0.5 flex flex-wrap items-center gap-x-1.5 gap-y-0.5 text-caption text-muted-foreground">
                          {p.shirt_number ? (
                            <span>{t("teamtable.squad.shirt", { n: p.shirt_number })}</span>
                          ) : null}
                          {state ? <StatePill state={state} /> : null}
                        </span>
                      ) : null}
                    </span>
                  </Link>
                </th>
                {columns.map((c) => (
                  <td
                    key={c}
                    className={cn(
                      "numeric text-right",
                      col === c ? "font-semibold text-foreground" : "text-foreground-soft",
                      wider(c),
                    )}
                  >
                    {figureText(p, c, locale)}
                  </td>
                ))}
              </tr>
            );
          })}
        </tbody>
      ))}
    </table>
  );
}

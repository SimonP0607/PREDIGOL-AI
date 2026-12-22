/**
 * A squad as a table that sorts by column: the tab «Plantilla» of a club or a national side (UX-350: by position, with each one's
 * number and whether he may miss the next match) and the squad that a team's filter brings in «Jugadores» (UX-339). Every column
 * fits a phone: nothing to slide. A figure the API does not tell is «—» and goes last, never a 0.
 */
import { useMemo, useState } from "react";
import { Link } from "@tanstack/react-router";
import { ArrowDown } from "lucide-react";
import { PlayerPhoto } from "@/components/football/Logos";
import type { PlayerSummary } from "@/lib/api/v1/types_center";
import { intlTag, t as base } from "@/lib/i18n";
import { cn } from "@/lib/utils";
import { squadGroups } from "@/product/teams/model";
import { positionKey } from "@/product/teams/playerTabs";
import { t as tp } from "@/product/teams/profileText";
import { t } from "@/product/teams/teamTableText";
import { sortSquad, squadFigure, type SquadSort } from "./squad";

const SORTS: readonly SquadSort[] = ["apps", "minutes", "goals", "assists", "rating"];
const WIDTH: Record<SquadSort, string> = {
  apps: "w-9 sm:w-20 lg:w-28",
  minutes: "w-12 sm:w-20 lg:w-28",
  goals: "w-7 sm:w-16 lg:w-24",
  assists: "w-7 sm:w-24 lg:w-32",
  rating: "w-11 sm:w-24 lg:w-32",
};
const STATE_TONE = {
  baja: "bg-negative-soft text-negative",
  duda: "bg-warning-soft text-warning",
  sancionado: "bg-negative-soft text-negative",
} as const;

export type AbsenceState = keyof typeof STATE_TONE;

/** «Baja», «Duda» or «Sancionado»: the word and its colour. */
export function StatePill({ state }: { state: AbsenceState }) {
  return (
    <span
      className={cn(
        "shrink-0 rounded-full px-2 py-0.5 text-micro font-semibold",
        STATE_TONE[state],
      )}
      data-state={state}
    >
      {t(`teamtable.state.${state}`)}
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

export function SquadTable({
  players,
  byPosition = false,
  stateOf,
}: {
  players: readonly PlayerSummary[];
  /** Goalkeepers, defenders, midfielders and forwards apart, each sorted by the column. */
  byPosition?: boolean;
  stateOf?: ((playerId: number) => AbsenceState | null) | undefined;
}) {
  const [col, setCol] = useState<SquadSort>("minutes");
  const locale = intlTag();
  const groups = useMemo(
    () =>
      byPosition
        ? squadGroups(players).map((g) => ({
            title: base(`profiles.positions.${g.group}`),
            players: sortSquad(g.players, col),
          }))
        : [{ title: null, players: sortSquad(players, col) }],
    [players, col, byPosition],
  );
  // a league without figures per player: only who they are, never a column of zeros
  const measured = players.some((p) => p.apps > 0);
  const columns = measured ? SORTS : [];
  return (
    <table className="w-full table-fixed border-collapse text-sm" data-testid="squad-table">
      <colgroup>
        <col />
        {columns.map((c) => (
          <col key={c} className={WIDTH[c]} />
        ))}
      </colgroup>
      <thead className={cn(!measured && "sr-only")}>
        <tr className="border-b border-border text-caption text-muted-foreground">
          <th scope="col" className="py-1 text-left font-medium">
            {t("teamtable.squad.player")}
          </th>
          {columns.map((c) => (
            <th
              key={c}
              scope="col"
              aria-sort={col === c ? "descending" : "none"}
              className="py-1 text-right font-medium"
            >
              <button
                type="button"
                onClick={() => setCol(c)}
                aria-label={t("teamtable.squad.sortBy", {
                  col: t(`teamtable.squad.long.${c}`),
                })}
                data-testid={`squad-sort-${c}`}
                className={cn(
                  "inline-flex min-h-9 w-full items-center justify-end gap-0.5 rounded-md focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring pointer-coarse:min-h-11",
                  col === c && "font-semibold text-foreground",
                )}
              >
                {col === c ? <ArrowDown aria-hidden className="h-3 w-3 shrink-0" /> : null}
                <span className="sm:hidden">{t(`teamtable.squad.${c}`)}</span>
                <span className="hidden sm:inline">{t(`teamtable.squad.wide.${c}`)}</span>
              </button>
            </th>
          ))}
        </tr>
      </thead>
      {groups.map((g) => (
        <tbody key={g.title ?? "all"} className="divide-y divide-border">
          {g.title ? (
            <tr>
              <th
                scope="rowgroup"
                colSpan={columns.length + 1}
                className="pb-1 pt-4 text-left text-overline text-subtle-foreground"
              >
                {g.title}
              </th>
            </tr>
          ) : null}
          {g.players.map((p) => {
            const position = byPosition ? null : positionKey(p.position);
            const state = stateOf?.(p.id) ?? null;
            const about = [
              position ? tp(`playerprofile.position.${position}`) : null,
              p.shirt_number ? t("teamtable.squad.shirt", { n: p.shirt_number }) : null,
            ].filter(Boolean);
            return (
              <tr key={p.id} data-testid="squad-row">
                <th scope="row" className="py-2 pr-2 text-left font-normal">
                  <Link
                    to="/players/$playerId"
                    params={{ playerId: String(p.id) }}
                    className="flex min-h-9 min-w-0 items-center gap-2 rounded-md hover:text-primary focus-visible:outline-none focus-visible:ring-1 focus-visible:ring-ring sm:gap-3"
                  >
                    <PlayerPhoto src={p.photo_url ?? null} name={p.name} size={28} />
                    <span className="min-w-0">
                      <span className="block break-words font-semibold leading-tight">
                        {p.name}
                      </span>
                      {about.length > 0 || state ? (
                        <span className="mt-0.5 flex flex-wrap items-center gap-x-1.5 gap-y-0.5 text-caption text-muted-foreground">
                          {about.length > 0 ? <span>{about.join(" · ")}</span> : null}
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

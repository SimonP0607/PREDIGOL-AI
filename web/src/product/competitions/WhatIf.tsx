/**
 * «¿Qué pasa si…?» (plan PM, PM-09-03; UX-181; lámina I07, M05): under the season tables, the reader chooses the result of the
 * matches still to be played that the table counts and sees the table of their scenario, who enters and who leaves each zone, and
 * which clubs are left level (the regulation decides those). Computed in the browser by `whatIf.ts`; nothing is estimated and no
 * figure is a forecast: the block is labelled as the reader's own calculation, and every number in it is points or a quotient.
 *
 * What changes is always in sight (UX-543): in a line that stays under the header while the matches go by or, where the block is wide enough
 * (its own width, not the window's: at a desk it is half the page), beside them. The line is there from the start: a choice moves nothing.
 *
 * Shown only while `FBI_WHAT_IF` is on (the owner's signature of publication, DM-14) and the season tables are served.
 */
import { useMemo, useRef, useState } from "react";
import { ArrowDown, ArrowUp, Calculator, Check, RotateCcw } from "lucide-react";
import type { SeasonTable, SeasonTables, SeasonTeam } from "@/lib/api/v1/types_season_tables";
import { intlTag } from "@/lib/i18n";
import { formatKickoff } from "@/lib/time";
import { cn } from "@/lib/utils";
import { ordinal } from "@/product/shared/ordinal";
import { TeamCell } from "./SeasonTables";
import {
  applyChoices,
  inPlace,
  levelOf,
  movesOf,
  zoneShifts,
  type Choice,
  type WhatIfLine,
} from "./scenario";
import { ZONE_WORD, scenarioAverage } from "./seasonZones";
import { t } from "./text";

const CHOICES: readonly Choice[] = ["home", "draw", "away"];
/** The matches offered at once: the next rounds (a calendar of 40 rows would not be read). */
const MAX_MATCHES = 12;

function ChoiceRow({
  home,
  away,
  value,
  onChange,
  label,
}: {
  home: string;
  away: string;
  value: Choice | undefined;
  onChange: (c: Choice | undefined) => void;
  label: string;
}) {
  return (
    <div
      role="group"
      aria-label={label}
      className="grid grid-cols-3 gap-1 rounded-full bg-elevated p-1"
    >
      {CHOICES.map((c) => {
        const on = value === c;
        return (
          <button
            key={c}
            type="button"
            aria-pressed={on}
            onClick={() => onChange(on ? undefined : c)}
            className={cn(
              "inline-flex min-h-11 items-center justify-center gap-1 rounded-full px-2 text-sm font-semibold transition-colors focus-visible:outline-none focus-visible:ring-1 focus-visible:ring-ring",
              on ? "bg-primary-soft text-primary" : "text-foreground-soft hover:bg-card",
            )}
            title={c === "home" ? home : c === "away" ? away : undefined}
          >
            {on ? <Check aria-hidden className="h-4 w-4" /> : null}
            {t(`competitions.whatIf.choice.${c}`)}
          </button>
        );
      })}
    </div>
  );
}

function Movement({ line }: { line: WhatIfLine }) {
  const d = line.before - line.position;
  if (d === 0) return <span className="sr-only">{t("competitions.whatIf.same")}</span>;
  const up = d > 0;
  return (
    <span
      className={cn(
        "inline-flex items-center gap-0.5 text-caption",
        up ? "text-positive" : "text-negative",
      )}
    >
      {up ? (
        <ArrowUp aria-hidden className="h-3.5 w-3.5" />
      ) : (
        <ArrowDown aria-hidden className="h-3.5 w-3.5" />
      )}
      <span>
        {t(up ? "competitions.whatIf.up" : "competitions.whatIf.down", { n: Math.abs(d) })}
      </span>
    </span>
  );
}

const together = (names: readonly string[]) =>
  new Intl.ListFormat(intlTag(), { type: "conjunction" }).format(names);

/**
 * What the chosen results change, in words: who enters and who leaves each zone; where no zone changes hands - or the table has none, as the
 * Mexican average -, who moves; and, if nobody does, that.
 */
export function changesOf(
  table: SeasonTable,
  lines: readonly WhatIfLine[],
  teams: ReadonlyMap<number, SeasonTeam>,
): string[] {
  const name = (id: number) => teams.get(id)?.name ?? `#${id}`;
  const shifts = zoneShifts(
    table.zones,
    table.rows.map((r) => r.team.provider_team_id),
    lines.map((l) => l.team),
  );
  const said = shifts.flatMap(({ zone, entered, left }) => {
    const { kind, target } = table.zones[zone]!;
    const word = ZONE_WORD[kind];
    const where = (way: "to" | "from") =>
      word ? t(`competitions.whatIf.${way}.${word}`) : (target ?? kind);
    const say = (key: "enters" | "leaves", way: "to" | "from", ids: readonly number[]) =>
      ids.length === 0
        ? []
        : [
            t(`competitions.whatIf.${key}`, {
              count: ids.length,
              teams: together(ids.map(name)),
              [way]: where(way),
            }),
          ];
    return [...say("enters", "to", entered), ...say("leaves", "from", left)];
  });
  if (said.length > 0) return said;
  const moves = movesOf(lines);
  if (moves.length === 0) return [t("competitions.whatIf.still")];
  if (moves.length > 3) return [t("competitions.whatIf.moves", { count: moves.length })];
  const each = moves.map((l) =>
    t(l.position < l.before ? "competitions.whatIf.climbs" : "competitions.whatIf.drops", {
      team: name(l.team),
      place: ordinal(l.position),
    }),
  );
  return [together(each)];
}

/** How the table would look: what changes, who is left level, and the rows (FE-014: its own block, to be tested). */
export function Scenario({
  table,
  lines,
  teams,
  played,
  onClear,
}: {
  table: SeasonTable;
  lines: readonly WhatIfLine[];
  teams: ReadonlyMap<number, SeasonTeam>;
  /** The clubs of the matches chosen: only who one of them leaves level is said to be. */
  played: ReadonlySet<number>;
  onClear: () => void;
}) {
  const name = (id: number) => teams.get(id)?.name ?? `#${id}`;
  return (
    <div className="space-y-3 rounded-field border border-primary/30 bg-primary/5 p-3">
      <p className="text-overline text-primary">{t("competitions.whatIf.yourScenario")}</p>
      <div className="space-y-1 text-small" aria-live="polite">
        {changesOf(table, lines, teams).map((x) => (
          <p key={x} className="font-semibold" data-testid="what-if-change">
            {x}
          </p>
        ))}
        {levelOf(table.kind, lines, played).map((group) => (
          <p key={group.join()} className="text-muted-foreground" data-testid="what-if-tied">
            {t("competitions.whatIf.tied", { teams: together(group.map(name)) })}
          </p>
        ))}
      </div>
      <table className="w-full table-fixed text-sm" data-testid="what-if-table">
        <caption className="sr-only">{t("competitions.whatIf.yourScenario")}</caption>
        <thead>
          <tr className="text-left text-caption text-subtle-foreground">
            <th scope="col" className="w-6 pb-1 font-medium">
              #
            </th>
            <th scope="col" className="pb-1 font-medium">
              {t("competitions.tables.team")}
            </th>
            <th scope="col" className="w-7 pb-1 text-right font-medium">
              {t("competitions.tables.played")}
            </th>
            <th scope="col" className="w-9 pb-1 text-right font-medium">
              {t("competitions.tables.points")}
            </th>
            {table.kind === "average" ? (
              <th scope="col" className="w-13 pb-1 text-right font-medium">
                {t("competitions.tables.average")}
              </th>
            ) : null}
          </tr>
        </thead>
        <tbody className="divide-y divide-border/60">
          {lines.map((l) => {
            const team = teams.get(l.team);
            return (
              <tr key={l.team} className={cn(l.before !== l.position && "font-semibold")}>
                <td className="numeric py-1.5 text-muted-foreground">{l.position}</td>
                <td className="py-1.5 pr-2">
                  {team ? <TeamCell team={team} /> : `#${l.team}`} <Movement line={l} />
                </td>
                <td className="numeric py-1.5 text-right text-muted-foreground">{l.played}</td>
                <td className="numeric py-1.5 text-right">{l.points}</td>
                {table.kind === "average" ? (
                  <td className="numeric py-1.5 text-right">
                    {scenarioAverage(l.points, l.played)}
                  </td>
                ) : null}
              </tr>
            );
          })}
        </tbody>
      </table>
      <button
        type="button"
        onClick={onClear}
        className="inline-flex min-h-11 w-full items-center justify-center gap-2 rounded-full border border-border bg-card text-sm font-semibold hover:border-border-strong"
      >
        <RotateCcw aria-hidden className="h-4 w-4" />
        {t("competitions.whatIf.clear")}
      </button>
    </div>
  );
}

export function WhatIf({ data, table }: { data: SeasonTables; table: SeasonTable }) {
  const matches = useMemo(
    () => data.remaining.filter((m) => m.tables.includes(table.key)).slice(0, MAX_MATCHES),
    [data.remaining, table.key],
  );
  // by match, not by its place in the list: another competition's table, or a match that has just been played, never inherits a choice (UX-530)
  const [choices, setChoices] = useState<Record<number, Choice | undefined>>({});
  const teams = useMemo(() => {
    const out = new Map<number, SeasonTeam>();
    for (const r of table.rows) out.set(r.team.provider_team_id, r.team);
    return out;
  }, [table.rows]);
  const result = useRef<HTMLDivElement>(null);
  if (matches.length === 0) return null;
  const rows = table.rows.map((r) => ({
    team: r.team.provider_team_id,
    played: r.played,
    points: r.points,
    counts_now: r.window.length === 0 || r.window.includes(data.season),
  }));
  const chosen = inPlace(matches, choices);
  const lines = applyChoices(
    table.kind,
    rows,
    matches.map((m) => [m.home.provider_team_id, m.away.provider_team_id] as const),
    chosen,
    data.points,
  );
  const any = Object.keys(chosen).length > 0;
  const played = new Set(
    matches
      .filter((_, i) => chosen[String(i)])
      .flatMap((m) => [m.home.provider_team_id, m.away.provider_team_id]),
  );
  const see = () => {
    result.current?.focus({ preventScroll: true });
    result.current?.scrollIntoView({ block: "start" });
  };
  return (
    <section
      aria-labelledby="what-if-title"
      className="@container space-y-3 border-t border-border pt-4"
      data-testid="what-if"
    >
      <h3 id="what-if-title" className="flex items-center gap-2 text-title">
        <Calculator aria-hidden className="h-5 w-5 text-subtle-foreground" />
        {t("competitions.whatIf.title")}
      </h3>
      <p className="text-small text-muted-foreground">{t("competitions.whatIf.intro")}</p>
      <div className="space-y-4 @2xl:grid @2xl:grid-cols-2 @2xl:items-start @2xl:gap-6 @2xl:space-y-0">
        <div className="min-w-0 space-y-3">
          {/* the table is a screen and a half below the first match */}
          <div className="top-sticky sticky z-[5] bg-card py-1 short:static @2xl:hidden">
            <div className="flex min-h-14 items-center gap-3 rounded-field border border-primary/30 bg-primary/5 px-3 py-1.5">
              <p
                className={cn(
                  "min-w-0 flex-1 text-sm leading-snug",
                  any ? "line-clamp-2 font-semibold" : "text-muted-foreground",
                )}
                data-testid="what-if-line"
              >
                {any ? changesOf(table, lines, teams)[0] : t("competitions.whatIf.hint")}
              </p>
              {any ? (
                <button
                  type="button"
                  onClick={see}
                  className="inline-flex min-h-11 min-w-11 shrink-0 items-center justify-center gap-1 rounded-md text-sm font-semibold text-primary focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
                  data-testid="what-if-see"
                >
                  {/* on the narrowest phones the arrow alone, so that the sentence is whole */}
                  <span className="sr-only @xs:not-sr-only">{t("competitions.whatIf.see")}</span>
                  <ArrowDown aria-hidden className="h-4 w-4" />
                </button>
              ) : null}
            </div>
          </div>
          <ul className="space-y-3">
            {matches.map((m) => {
              const label = `${m.home.name} – ${m.away.name}`;
              return (
                <li key={m.provider_fixture_id} className="space-y-1.5">
                  {/* the day and the hour go whole to the next line when they do not fit beside the match */}
                  <p className="flex flex-wrap items-baseline gap-x-2 text-sm font-semibold">
                    <span className="min-w-0 break-words">{label}</span>{" "}
                    {m.kickoff_at ? (
                      <span className="whitespace-nowrap text-caption font-normal text-muted-foreground">
                        {formatKickoff(m.kickoff_at)}
                      </span>
                    ) : null}
                  </p>
                  <ChoiceRow
                    home={m.home.name}
                    away={m.away.name}
                    label={label}
                    value={choices[m.provider_fixture_id]}
                    onChange={(c) => setChoices((s) => ({ ...s, [m.provider_fixture_id]: c }))}
                  />
                </li>
              );
            })}
          </ul>
          <p className="text-caption text-muted-foreground">{t("competitions.whatIf.unchosen")}</p>
        </div>
        <div
          ref={result}
          tabIndex={-1}
          className="min-w-0 scroll-mt-[calc(var(--app-sticky-top,4rem)+1rem)] outline-none @2xl:sticky @2xl:top-[calc(var(--app-sticky-top,4rem)+1rem)]"
        >
          {any ? (
            <Scenario
              table={table}
              lines={lines}
              teams={teams}
              played={played}
              onClear={() => setChoices({})}
            />
          ) : (
            <p className="hidden rounded-field border border-dashed border-border p-4 text-small text-muted-foreground @2xl:block">
              {t("competitions.whatIf.hint")}
            </p>
          )}
        </div>
      </div>
      <p className="text-caption text-muted-foreground" data-testid="what-if-disclaimer">
        {t("competitions.whatIf.disclaimer")}
      </p>
    </section>
  );
}

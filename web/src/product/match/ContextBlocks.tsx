/** The match in context: recent form, the table, head to head, absences, line-up status. */
import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { Link } from "@tanstack/react-router";
import { CheckCircle2, ChevronRight, Shirt, Swords, TrendingUp, Trophy, UserX } from "lucide-react";
import { cn } from "@/lib/utils";
import { t } from "@/lib/i18n";
import { live } from "@/lib/api/v1/queries";
import { tableLabel } from "@/product/shared/rounds";
import { groupRows, mixedGroups } from "@/product/teams/phaseTable";
import { fmtLine } from "@/lib/i18n/format";
import { formatDateYear, formatDay, formatRelative } from "@/lib/time";
import { track } from "@/lib/track";
import type { TeamRef } from "@/lib/api/v1/types";
import type { Absence, H2HMatch, Side, StandingLine, TableRow } from "@/lib/api/v1/types_center";
import { PlayerPhoto, TeamName } from "@/components/football/Logos";
import { OwnScore } from "@/components/football/OwnScore";
import { usePmReaderSwitches } from "@/lib/auth/AuthProvider";
import { sectionCodeText } from "@/components/system/sectionCode";
import { ErrorState, LoadingBlock } from "@/product/shared/States";
import type { MatchCtx } from "./context";
import { injuryLabel } from "@/product/shared/injury";
import { PlayerSummary, SeasonLine } from "./PlayerSummary";
import { absenceKind, absenceReason, h2hSummary, keyAbsences, lastN, type FormChip } from "./model";
import { captionLabels } from "./tableLabel";
import { NOT_BEGUN } from "@/product/shared/leagueTable";
import { matchTables } from "@/product/shared/standings";
import { FullTable, StandingsHead } from "@/product/shared/StandingsTable";
import { Block, CenterSection, FormChips, MoreButton, Nobody, SectionNote } from "./ui";
import { useOfWomen } from "@/product/shared/Women";

const SIDES: readonly Side[] = ["home", "away"];

function teamOf(ctx: MatchCtx, side: Side): TeamRef {
  return side === "home" ? ctx.match.home : ctx.match.away;
}

// ── Form ────────────────────────────────────────────────────────────────────

/**
 * What was known BEFORE the kick-off (UX-275): form and head to head describe the match's past, never the match itself. The
 * server already leaves the match out; this keeps it out even if a refresh lands a result in the lists while the match is
 * played or just over - a result that is not the one the reader is looking at must not seem to be its past.
 */
export function beforeThisMatch<T extends { fixture_id: number; kickoff_at: string }>(
  ctx: MatchCtx,
  rows: readonly T[],
): T[] {
  const kickoff = Date.parse(ctx.match.kickoff_at);
  return rows.filter(
    (r) =>
      String(r.fixture_id) !== ctx.fixtureId &&
      !(Number.isFinite(kickoff) && Date.parse(r.kickoff_at) >= kickoff),
  );
}

/** The results the form block lists (second audit: the last six, newest first, under the squares). */
const FORM_SHOWN = 6;

/** «Rival (V) · 0–2 · G», the newest first: who, where, the score as it was played and how it ended. Only the matches the data names. */
function FormList({ chips }: { chips: readonly FormChip[] }) {
  const named = [...chips].reverse().filter((c) => c.opponent !== null);
  if (named.length === 0) return null;
  return (
    <ol className="mt-2 space-y-1" data-testid="form-list">
      {named.map((c, i) => (
        <li
          key={`${c.fixtureId ?? "f"}-${i}`}
          className="grid grid-cols-[minmax(0,1fr)_auto_1.5rem] items-center gap-x-2 text-caption"
        >
          <span className="min-w-0 break-words text-muted-foreground">
            {c.opponent}{" "}
            {c.venue ? (
              <span className="text-subtle-foreground">({t(`match.form.venue.${c.venue}`)})</span>
            ) : null}
          </span>
          <span className="numeric font-semibold">
            {c.goalsFor !== null && c.goalsAgainst !== null ? (
              <OwnScore away={c.venue === "A"} own={c.goalsFor} rival={c.goalsAgainst} />
            ) : null}
          </span>
          <span
            title={t(`match.form.long.${c.result}`)}
            className="numeric text-right font-extrabold"
          >
            {t(`match.form.short.${c.result}`)}
          </span>
        </li>
      ))}
    </ol>
  );
}

function FormBody({ ctx }: { ctx: MatchCtx }) {
  const { center } = ctx;
  if (center.loading) return <LoadingBlock className="h-24" />;
  if (center.error)
    return <ErrorState error={center.error} onRetry={center.retry} className="py-5" />;
  const c = center.data;
  const forms = (c?.form.status === "ok" ? c.form.data : []).map((f) => ({
    ...f,
    matches: beforeThisMatch(ctx, f.matches),
  }));
  // the table's own form string counts the match when the table already does: once it is under way, only a table from before it
  const table = (c?.standings.status === "ok" ? c.standings.data : []).filter(
    (s) => ctx.phase === "scheduled" || s.before_kickoff,
  );
  const rows = SIDES.map((side) => ({
    side,
    chips: lastN(
      forms.find((f) => f.side === side),
      table.find((s) => s.side === side),
      FORM_SHOWN,
    ),
  }));
  if (rows.every((r) => r.chips.length === 0)) {
    return <SectionNote status={c ? c.form.status : (center.status ?? "not_available")} />;
  }
  return (
    <div>
      <ul className="divide-y divide-border/60">
        {rows.map(({ side, chips }) => {
          const team = teamOf(ctx, side);
          const withGoals = chips.filter((x) => x.goalsFor !== null && x.goalsAgainst !== null);
          const gf = withGoals.reduce((n, x) => n + (x.goalsFor ?? 0), 0);
          const ga = withGoals.reduce((n, x) => n + (x.goalsAgainst ?? 0), 0);
          return (
            <li key={side} className="py-3 first:pt-0">
              <div className="flex items-center justify-between gap-3 max-[299px]:flex-col max-[299px]:items-start max-[299px]:gap-1.5">
                <div className="min-w-0">
                  <TeamName
                    name={team.name}
                    logo={team.logo_url}
                    size={22}
                    strong
                    wrap
                    yields
                    className="text-sm"
                  />
                  {withGoals.length > 0 ? (
                    <p className="mt-0.5 pl-[30px] text-caption text-muted-foreground max-[359px]:pl-0">
                      {t("match.form.goals", { scored: gf, conceded: ga })}
                    </p>
                  ) : null}
                </div>
                {chips.length > 0 ? (
                  <FormChips chips={chips} className="shrink-0" />
                ) : (
                  <span className="text-caption text-subtle-foreground">
                    {t("match.note.noData")}
                  </span>
                )}
              </div>
              <FormList chips={chips} />
            </li>
          );
        })}
      </ul>
      <p className="mt-1 text-right text-caption text-subtle-foreground">
        {t("match.form.newestRight")}
      </p>
    </div>
  );
}

export function FormBlock({ ctx }: { ctx: MatchCtx }) {
  return (
    <Block
      title={t("match.form.title")}
      icon={<TrendingUp />}
      right={
        <span className="text-caption text-subtle-foreground">
          {t("match.form.lastN", { count: FORM_SHOWN })}
        </span>
      }
    >
      <FormBody ctx={ctx} />
    </Block>
  );
}

// ── Table ───────────────────────────────────────────────────────────────────

/** Which table the rows come from: "Tabla: Clausura", each team's group, and why for a knock-out round. */
export function TableCaption({
  rows,
  competition,
}: {
  rows: StandingLine[];
  competition: string | null;
}) {
  const labels = captionLabels(rows, competition).map(tableLabel);
  if (labels.length === 0) return null;
  const first = rows.find((r) => r.table);
  const stage = first?.fixture_stage ?? null;
  const reason =
    first?.selection && first.selection !== "fixture_stage" && stage
      ? t(`match.standings.selection.${first.selection}`, { stage, table: labels.join(" / ") })
      : null;
  return (
    <div className="mb-2 space-y-0.5" data-testid="table-caption">
      <p className="text-caption text-muted-foreground">
        {t("match.standings.tableOf", { table: labels.join(" · ") })}{" "}
        {labels.length > 1 ? (
          <span className="text-subtle-foreground">{t("match.standings.eachGroup")}</span>
        ) : null}
      </p>
      {reason ? <p className="text-caption text-subtle-foreground">{reason}</p> : null}
    </div>
  );
}

// The table's header and the full table live in `product/shared/StandingsTable.tsx` since UX-178 (the competition's page draws
// the same tables); re-exported here so the Match Center's imports do not change.
export { FullTable };

/**
 * Auditoría correctiva (5-dic-2026): a group stage whose groups the provider sends in one table (the Colombian cuadrangular:
 * ranks 1 to 4 twice). Only this match's group is drawn: the home side and the rivals it met in that stage, read from its
 * matches; while that is unknown, the two sides alone - never eight teams as one group.
 */
function GroupTable({
  ctx,
  rows,
  stage,
  label,
  mine,
  reviewed,
}: {
  ctx: MatchCtx;
  rows: TableRow[];
  stage: string | null;
  label: string;
  mine: ReadonlySet<number>;
  /** IA-391: the table's zones were read with the season's rules (UX-326 paints its marks from them). */
  reviewed: boolean;
}) {
  const home = ctx.match.home.id;
  const q = useQuery(live.team(String(home)));
  const detail = q.data?.data;
  const group = detail
    ? groupRows(rows, stage, home, [...detail.recent, ...detail.upcoming])
    : null;
  const shown = group ?? rows.filter((r) => mine.has(r.team_id));
  return <FullTable rows={shown} mine={mine} label={label} marks reviewed={reviewed} />;
}

/** Whether the page has the whole table and not only the two rows of the match. */
function wholeTables(ctx: MatchCtx, rows: StandingLine[]): boolean {
  return matchTables(rows, ctx.center.data?.standings_tables).some((tb) => tb.rows.length > 2);
}

/** The whole table(s) the two rows come from, opened on demand; both teams highlighted. */
function FullTables({
  ctx,
  rows,
  open,
  onToggle,
}: {
  ctx: MatchCtx;
  rows: StandingLine[];
  open: boolean;
  /** The Análisis shows the whole table without asking for it (second audit): there, no button. */
  onToggle?: (() => void) | undefined;
}) {
  const tables = matchTables(rows, ctx.center.data?.standings_tables);
  if (!wholeTables(ctx, rows)) return null;
  const mine = new Set([ctx.match.home.id, ctx.match.away.id]);
  // the one table there is goes by the name over it, also for who hears it («W-League Women» is the A-League's; UX-559)
  const [only, ...others] = captionLabels(rows, ctx.match.competition.name);
  const nameOf = (label: string) =>
    tableLabel(tables.length === 1 && only && others.length === 0 ? only : label);
  return (
    <div className="mt-2">
      {onToggle ? (
        <button
          type="button"
          className="tap relative inline-flex min-h-8 items-center text-caption text-primary hover:underline focus-visible:outline-none focus-visible:ring-1 focus-visible:ring-ring"
          aria-expanded={open}
          onClick={onToggle}
        >
          {open ? t("match.standings.hideFull") : t("match.standings.showFull")}
        </button>
      ) : null}
      {open
        ? tables.map((tb) => (
            <div key={tb.key} className="mt-2">
              {tables.length > 1 ? (
                <p className="mb-1 text-caption font-medium text-muted-foreground">
                  {nameOf(tb.label)}
                </p>
              ) : null}
              {mixedGroups(tb.rows) ? (
                <GroupTable
                  ctx={ctx}
                  rows={tb.rows}
                  stage={tb.stage}
                  label={nameOf(tb.label)}
                  mine={mine}
                  reviewed={tb.zones_reviewed === true}
                />
              ) : (
                <FullTable
                  rows={tb.rows}
                  mine={mine}
                  label={nameOf(tb.label)}
                  marks
                  reviewed={tb.zones_reviewed === true}
                />
              )}
            </div>
          ))
        : null}
    </div>
  );
}

/** The way to the competition's own page (plan PM, lámina I04; UX-243): its results, its scorers and its rules beside the table. */
export function CompetitionTableLinkTo({
  competitionId,
  name,
}: {
  competitionId: number;
  name: string;
}) {
  return (
    <Link
      to="/competitions/$competitionId"
      params={{ competitionId: String(competitionId) }}
      className="tap relative mt-1 inline-flex min-h-8 items-center gap-1 text-caption text-primary hover:underline focus-visible:outline-none focus-visible:ring-1 focus-visible:ring-ring"
      data-testid="competition-table-link"
    >
      {t("match.standings.competitionMore", { competition: name })}
      <ChevronRight aria-hidden className="h-3.5 w-3.5" />
    </Link>
  );
}

/** Behind `FBI_COMPETITION_PAGE`: without the competition's page there is nowhere to go, so nothing is drawn. */
export function CompetitionTableLink({ ctx }: { ctx: MatchCtx }) {
  const { competitionPage } = usePmReaderSwitches();
  if (!competitionPage) return null;
  const { id, name } = ctx.match.competition;
  return <CompetitionTableLinkTo competitionId={id} name={name} />;
}

/**
 * What the table is while the match is under way or over (UX-275): final when it already counts this match and the match
 * is over, live when it counts it and the match goes on, provisional when it does not count it yet. Read from the
 * provider's own flag (`before_kickoff`); nothing is projected here. Before kick-off the table is just the table.
 */
export function standingsState(
  phase: MatchCtx["phase"],
  rows: readonly StandingLine[],
): "final" | "live" | "provisionalLive" | "provisionalAfter" | null {
  if (phase === "scheduled") return null;
  const counts = rows.some((r) => !r.before_kickoff);
  if (phase === "live") return counts ? "live" : "provisionalLive";
  if (phase === "finished" || phase === "awaiting") return counts ? "final" : "provisionalAfter";
  return null;
}

function StandingsTable({
  ctx,
  rows,
  full = false,
}: {
  ctx: MatchCtx;
  rows: StandingLine[];
  full?: boolean;
}) {
  const [asked, setAsked] = useState(false);
  const whole = wholeTables(ctx, rows);
  const open = full || asked;
  const sorted = [...rows].sort((a, b) => a.rank - b.rank);
  const state = standingsState(ctx.phase, rows);
  return (
    <>
      <TableCaption rows={rows} competition={ctx.match.competition.name} />
      {state ? (
        <p
          data-testid="table-state"
          data-state={state}
          className={cn(
            "mb-2 inline-flex items-center gap-1.5 rounded-full border px-2 py-0.5 text-caption font-semibold",
            state === "live"
              ? "border-primary/40 text-primary"
              : state === "final"
                ? "border-positive/40 text-positive"
                : "border-border-strong text-muted-foreground",
          )}
        >
          {state === "live" ? (
            <span aria-hidden className="h-1.5 w-1.5 rounded-full bg-primary" />
          ) : null}
          {t(`match.standingsState.${state}`)}
        </p>
      ) : null}
      {/* where the whole table is in view, the two teams are in it, marked: their two rows above it said it twice (UX-505) */}
      {full && whole ? null : (
        <table className="w-full table-fixed text-sm">
          <StandingsHead size="regular" />
          <tbody className="divide-y divide-border/60">
            {sorted.map((s) => {
              const team = teamOf(ctx, s.side);
              return (
                <tr key={s.side}>
                  <td className="numeric py-2 text-muted-foreground">{s.rank}</td>
                  <td className="py-2 pr-2">
                    {/* Whole, wrapping: beside the form chips or in a fixed table, "Zorya Luh…" at 320 px. */}
                    <TeamName
                      name={team.name}
                      logo={team.logo_url}
                      size={20}
                      wrap
                      yields
                      className="min-w-0 max-[359px]:text-xs"
                    />
                  </td>
                  <td className="numeric py-2 text-right text-muted-foreground">{s.played}</td>
                  <td className="numeric py-2 text-right">
                    {fmtLine(s.goals_for - s.goals_against, true)}
                  </td>
                  <td className="numeric py-2 text-right font-semibold">{s.points}</td>
                </tr>
              );
            })}
          </tbody>
        </table>
      )}
      <FullTables
        ctx={ctx}
        rows={rows}
        open={open}
        onToggle={full ? undefined : () => setAsked((v) => !v)}
      />
      <TableFreshness rows={rows} />
      {/* «Ver tabla completa» and «Tabla completa de la competición», one under the other, were two ways to the same thing (UX-505): while
          the whole table can still be opened here, that is the only one */}
      {whole && !open ? null : <CompetitionTableLink ctx={ctx} />}
    </>
  );
}

/** "Tabla actualizada hace 2 h", and a plain note when it does not show the last match yet. */
export function TableFreshness({ rows }: { rows: StandingLine[] }) {
  const newest = rows.reduce<string | null>(
    (acc, r) => (acc === null || r.snapshot_at > acc ? r.snapshot_at : acc),
    null,
  );
  if (!newest) return null;
  const state = rows.find((r) => r.table_state && r.table_state !== "FRESH")?.table_state;
  return (
    <p className="mt-2 text-caption text-subtle-foreground" data-testid="table-freshness">
      {t("match.standings.updated", { ago: formatRelative(newest) })}{" "}
      {state === "STALE" ? (
        <span className="text-warning">{t("match.standings.stale")}</span>
      ) : state === "UNAVAILABLE" ? (
        <span>{t("match.standings.providerLag")}</span>
      ) : null}
    </p>
  );
}

export function StandingsBlock({ ctx, full = false }: { ctx: MatchCtx; full?: boolean }) {
  // not «there is no table of this competition»: there is one, and nobody has played in it yet (UX-628)
  if (ctx.center.data?.standings.code === NOT_BEGUN) return null;
  return (
    <Block title={t("match.standings.title")} icon={<Trophy />}>
      <CenterSection center={ctx.center} pick={(c) => c.standings}>
        {(rows) => <StandingsTable ctx={ctx} rows={rows} full={full} />}
      </CenterSection>
    </Block>
  );
}

// ── Head to head ────────────────────────────────────────────────────────────

function H2HBody({ ctx, rows: all }: { ctx: MatchCtx; rows: H2HMatch[] }) {
  const { home, away } = ctx.match;
  const rows = beforeThisMatch(ctx, all);
  const recent = [...rows]
    .sort((a, b) => Date.parse(b.kickoff_at) - Date.parse(a.kickoff_at))
    .slice(0, 5);
  const sum = h2hSummary(rows, home.name, away.name);
  const pct = (n: number) => (sum.counted > 0 ? (n / sum.counted) * 100 : 0);
  return (
    <div className="space-y-3">
      {sum.counted > 0 ? (
        <div>
          <div className="grid grid-cols-3 gap-2 text-center max-[339px]:gap-1">
            {[
              {
                n: sum.homeWins,
                label: t("match.h2h.wins", { team: home.name }),
                tone: "text-primary",
              },
              { n: sum.draws, label: t("match.h2h.draws"), tone: "text-muted-foreground" },
              {
                n: sum.awayWins,
                label: t("match.h2h.wins", { team: away.name }),
                tone: "text-info",
              },
            ].map((x) => (
              <div key={x.label} className="min-w-0">
                <div className={cn("numeric text-xl font-semibold", x.tone)}>{x.n}</div>
                <div className="break-words text-caption leading-tight text-muted-foreground">
                  {x.label}
                </div>
              </div>
            ))}
          </div>
          <div aria-hidden className="mt-2 flex h-1.5 overflow-hidden rounded-full bg-muted">
            <span className="h-full bg-primary" style={{ width: `${pct(sum.homeWins)}%` }} />
            <span
              className="h-full bg-subtle-foreground/60"
              style={{ width: `${pct(sum.draws)}%` }}
            />
            <span className="h-full bg-info" style={{ width: `${pct(sum.awayWins)}%` }} />
          </div>
        </div>
      ) : null}
      <ul className="divide-y divide-border/60">
        {recent.map((r) => (
          <li key={r.fixture_id}>
            <Link
              to="/matches/$fixtureId"
              params={{ fixtureId: String(r.fixture_id) }}
              className="block rounded-md py-2 transition-colors hover:bg-elevated/50 focus-visible:outline-none focus-visible:ring-1 focus-visible:ring-ring"
            >
              <div className="grid grid-cols-[minmax(0,1fr)_auto_minmax(0,1fr)] items-center gap-2 text-sm">
                <span
                  className={cn(
                    "break-words text-right leading-snug",
                    r.goals_home > r.goals_away ? "font-semibold" : "text-muted-foreground",
                  )}
                >
                  {r.home}
                </span>
                <span className="numeric rounded-md bg-elevated px-2 py-0.5 text-xs font-semibold">
                  {r.goals_home}–{r.goals_away}
                </span>
                <span
                  className={cn(
                    "break-words leading-snug",
                    r.goals_away > r.goals_home ? "font-semibold" : "text-muted-foreground",
                  )}
                >
                  {r.away}
                </span>
              </div>
              {/* how it was settled goes with the competition: beside the score it left «Manchester» no room on a phone (UX-505) */}
              <div className="mt-0.5 break-words text-center text-caption text-subtle-foreground">
                {formatDateYear(r.kickoff_at)} · {r.competition}
                {r.after_extra_time ? (
                  <span className="whitespace-nowrap">
                    {" "}
                    {r.penalties_home !== null && r.penalties_away !== null
                      ? t("match.h2h.pens", { home: r.penalties_home, away: r.penalties_away })
                      : t("match.h2h.aet")}
                  </span>
                ) : null}
              </div>
            </Link>
          </li>
        ))}
      </ul>
    </div>
  );
}

export function H2HBlock({ ctx }: { ctx: MatchCtx }) {
  const rows = beforeThisMatch(
    ctx,
    ctx.center.data?.h2h?.status === "ok" ? ctx.center.data.h2h.data : [],
  );
  return (
    <Block
      title={t("match.h2h.title")}
      icon={<Swords />}
      right={
        rows.length > 0 ? (
          <span className="text-caption text-subtle-foreground">
            {t("match.h2h.meetings", { count: rows.length })}
          </span>
        ) : null
      }
    >
      <CenterSection
        center={ctx.center}
        pick={(c) => c.h2h ?? { status: "not_available" as const, data: [], reason: null }}
      >
        {(data) => <H2HBody ctx={ctx} rows={data} />}
      </CenterSection>
    </Block>
  );
}

// ── Absences ────────────────────────────────────────────────────────────────

const KIND_TONE = {
  missing: "border-negative/35 bg-negative-soft text-negative",
  questionable: "border-warning/40 bg-warning-soft text-warning",
  other: "border-border-strong bg-elevated text-muted-foreground",
} as const;

/**
 * How long he has not played for the team (BE-141, PM-05-06): «Sin jugar desde el 3 nov (4 partidos)». It is about matches and never
 * about his injury: he may have been on the bench before. A match in between that does not tell who played leaves only the last one
 * we know of, and null where there is nothing sure to say.
 */
export function idleText(idle: Absence["idle"], kickoff: string | null | undefined): string | null {
  if (!idle) return null;
  const last = idle.last_played_at;
  if (!last)
    return idle.missed > 0 && idle.unknown === 0
      ? t("match.absences.idle.none", { count: idle.missed })
      : null;
  // «3 dic» of another year would read as this one's
  const day =
    kickoff && last.slice(0, 4) !== kickoff.slice(0, 4) ? formatDateYear(last) : formatDay(last);
  if (idle.unknown > 0) return t("match.absences.idle.known", { day });
  return idle.missed === 0
    ? t("match.absences.idle.last", { day })
    : t("match.absences.idle.since", { day, count: idle.missed });
}

/**
 * Why he is out, in the reader's words (owner, 21-dic; UX-342). When the list of absences does not say it and a page read for this match did (IA-587), what
 * that page told goes in its place, with who told it and the way there: «Lesión de rodilla, según AS» (UX-539).
 */
export function AbsenceReason({ absence }: { absence: Absence }) {
  const her = useOfWomen();
  const { cause } = absence;
  const reason = cause?.reason ?? absence.reason;
  return (
    <span data-testid="absence-reason">
      {her(injuryLabel(reason) ?? t(`match.absences.reason.${absenceReason(reason)}`))}
      {cause ? (
        <>
          {", "}
          {cause.source_url ? (
            <a
              href={cause.source_url}
              target="_blank"
              rel="noopener noreferrer"
              onClick={() => track("news_link_clicked")}
              className="tap-y relative text-foreground/90 underline decoration-border-strong underline-offset-2 hover:decoration-current"
              data-testid="absence-told-by"
            >
              {t("match.absences.toldBy", { source: cause.source_name })}
              <span className="sr-only">{t("match.news.newTab")}</span>
            </a>
          ) : (
            <span data-testid="absence-told-by">
              {t("match.absences.toldBy", { source: cause.source_name })}
            </span>
          )}
        </>
      ) : null}
    </span>
  );
}

function AbsenceList({ ctx, rows }: { ctx: MatchCtx; rows: Absence[] }) {
  const her = useOfWomen();
  const groups: Array<{ side: Side | null; rows: Absence[] }> = [
    { side: "home", rows: rows.filter((a) => a.side === "home") },
    { side: "away", rows: rows.filter((a) => a.side === "away") },
    { side: null, rows: rows.filter((a) => a.side === null) },
  ].filter((g) => g.rows.length > 0) as Array<{ side: Side | null; rows: Absence[] }>;
  const key = keyAbsences(rows);
  // The ones that weigh most go first inside each team (a stable sort keeps the provider's order for the rest).
  for (const g of groups)
    g.rows = [...g.rows].sort((a, b) => Number(key.has(b)) - Number(key.has(a)));
  return (
    // each side is a column of its own where both fit (UX-454, as in the chronicle): one under the other, a desk read 15 rows of 1,100 px
    <div className="@container">
      <div className="grid gap-x-10 gap-y-4 @3xl:grid-cols-2">
        {groups.map((g) => {
          const team = g.side ? teamOf(ctx, g.side) : null;
          return (
            <div key={g.side ?? "unknown"} className="min-w-0">
              <div className="mb-1.5 flex items-center justify-between gap-2">
                {team ? (
                  <TeamName
                    name={team.name}
                    logo={team.logo_url}
                    size={28}
                    strong
                    className="text-sm"
                  />
                ) : (
                  <span className="text-sm font-semibold text-muted-foreground">
                    {t("match.absences.unknownTeam")}
                  </span>
                )}
                <span className="numeric text-caption text-subtle-foreground">{g.rows.length}</span>
              </div>
              <ul className="divide-y divide-border/60">
                {g.rows.map((a, i) => {
                  const kind = absenceKind(a);
                  const weight = key.get(a);
                  const idle = idleText(a.idle, ctx.match.kickoff_at);
                  return (
                    <li
                      key={`${a.player_id ?? a.player ?? "p"}-${i}`}
                      className={cn(
                        "flex items-start gap-2.5 py-2 text-sm",
                        weight &&
                          "-mx-2 rounded-md border-l-2 border-l-warning bg-warning/5 pl-1.5 pr-2",
                      )}
                      data-testid="absence"
                      data-key-absence={weight}
                    >
                      <PlayerPhoto src={a.photo_url ?? null} name={a.player ?? "?"} size={32} />
                      {/* as in P07 and P13: his name with the tag beside it, and everything else under it, with the whole width */}
                      <div className="min-w-0 flex-1">
                        <div className="flex items-start justify-between gap-2">
                          <PlayerSummary
                            name={a.player}
                            photo={a.photo_url}
                            position={a.position}
                            team={team?.name}
                            season={a.season}
                            competition={ctx.match.competition.name}
                            playerId={a.player_id}
                            admin={ctx.showAdmin}
                            className="tap-y relative block min-w-0 break-words font-medium leading-snug"
                          >
                            {a.player ?? <Nobody />}
                          </PlayerSummary>
                          <span
                            className={cn(
                              "shrink-0 rounded-full border px-1.5 py-px text-micro font-semibold",
                              KIND_TONE[kind],
                            )}
                          >
                            {t(`match.absences.kind.${kind}`)}
                          </span>
                        </div>
                        <p className="flex flex-wrap gap-x-2 text-caption leading-snug text-muted-foreground">
                          <AbsenceReason absence={a} />
                          {weight ? (
                            <span className="font-semibold text-warning">
                              {her(t(`match.absences.key.${weight}`))}
                            </span>
                          ) : null}
                        </p>
                        <SeasonLine season={a.season} />
                        {idle ? (
                          <p
                            className="text-caption leading-snug tabular-nums text-muted-foreground"
                            data-testid="absence-idle"
                          >
                            {idle}
                          </p>
                        ) : null}
                      </div>
                    </li>
                  );
                })}
              </ul>
            </div>
          );
        })}
      </div>
    </div>
  );
}

/** When the list was last read (plan UX, A10). What the press says, with its own sources, is in Alineaciones and Noticias. */
function AbsenceSource({ rows }: { rows: Absence[] }) {
  const newest = rows.reduce<string | null>(
    (best, a) =>
      a.fetched_at && (!best || Date.parse(a.fetched_at) > Date.parse(best)) ? a.fetched_at : best,
    null,
  );
  return newest ? (
    <p
      className="mt-2 text-caption leading-snug text-subtle-foreground"
      data-testid="absences-source"
    >
      {t("match.absences.source", { when: formatRelative(newest) })}
    </p>
  ) : null;
}

export function AbsencesBlock({ ctx }: { ctx: MatchCtx }) {
  const n = ctx.center.data?.absences.status === "ok" ? ctx.center.data.absences.data.length : 0;
  return (
    <Block
      title={t("match.absences.title")}
      icon={<UserX />}
      right={
        n > 0 ? (
          <span className="text-caption text-subtle-foreground">
            {t("match.absences.count", { count: n })}
          </span>
        ) : null
      }
    >
      <CenterSection center={ctx.center} pick={(c) => c.absences}>
        {(rows) => (
          <>
            <AbsenceList ctx={ctx} rows={rows} />
            <AbsenceSource rows={rows} />
          </>
        )}
      </CenterSection>
    </Block>
  );
}

// ── Line-ups teaser ─────────────────────────────────────────────────────────

export function LineupsTeaser({ ctx }: { ctx: MatchCtx }) {
  return (
    <Block title={t("match.lineups.title")} icon={<Shirt />}>
      <CenterSection
        center={ctx.center}
        pick={(c) => c.lineups}
        empty={(_, code) => {
          const why = sectionCodeText(code);
          return (
            <div className="space-y-1">
              <p className="text-sm text-muted-foreground">{t("match.lineups.unavailable")}</p>
              {why ? <p className="text-caption text-subtle-foreground">{why}</p> : null}
            </div>
          );
        }}
      >
        {(lineups) => (
          <div className="space-y-2.5">
            <p className="flex items-center gap-1.5 text-sm font-medium text-positive">
              <CheckCircle2 aria-hidden className="h-4 w-4" />
              {t("match.lineups.confirmed")}
            </p>
            <ul className="space-y-1.5">
              {SIDES.map((side) => {
                const team = teamOf(ctx, side);
                const l = lineups.find((x) => x.side === side);
                return (
                  <li key={side} className="flex items-center justify-between gap-2">
                    <TeamName
                      name={team.name}
                      logo={team.logo_url}
                      size={20}
                      className="min-w-0 text-sm"
                    />
                    <span className="numeric shrink-0 rounded-md border border-border-strong bg-elevated px-1.5 py-0.5 text-xs">
                      {l?.formation ?? "—"}
                    </span>
                  </li>
                );
              })}
            </ul>
            <MoreButton onClick={() => ctx.goTo("lineups")}>{t("match.lineups.view")}</MoreButton>
          </div>
        )}
      </CenterSection>
    </Block>
  );
}

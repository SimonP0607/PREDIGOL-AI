/**
 * A competition's page (plan PM, PM-09-04; UX-178; lámina I07): its tables, its calendar and results, its leaders and the level of
 * what PrediGol has of it. Built from routes readers already have - the competition (`/competitions/{id}`), its tables by stage
 * (`/standings`), the provider's leaders and rounds (`/reference`), its matches (`/matches?competition_id=`) - and, where they are on,
 * C-16 (`FBI_AVAILABILITY`: the level and what each tab may show) and the season tables computed from the regulation (BE-082,
 * `FBI_COMPETITION_TABLES`). Each tab is shown by the level of its own data (`model.ts`): a competition at level D shows only its
 * calendar and results, and says once what it does not offer. «Formato» (UX-392) is how it is played, from its regulation or its sheet
 * (`/competitions/{id}/format`, `FormatTab.tsx`).
 *
 * Shown only while `FBI_COMPETITION_PAGE` is on. Nothing here is a forecast; «Qué se juega» waits for its signature (DM-14).
 */
import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { Link, useNavigate, useSearch } from "@tanstack/react-router";
import {
  CalendarDays,
  ChevronRight,
  LineChart,
  ListOrdered,
  ShieldCheck,
  Trophy,
} from "lucide-react";
import { Segmented } from "@/components/ui/segmented";
import { TeamName } from "@/components/football/Logos";
import { LiveApiError } from "@/lib/api/v1/client";
import { live } from "@/lib/api/v1/queries";
import type { CompetitionAvailability } from "@/lib/api/v1/types_availability";
import type {
  CompetitionReference,
  CompetitionTable,
  LeaderListName,
} from "@/lib/api/v1/types_center";
import type { MatchSummary } from "@/lib/api/v1/types";
import type { SeasonTables } from "@/lib/api/v1/types_season_tables";
import { useAuth, usePmReaderSwitches, useUxFixSwitches } from "@/lib/auth/AuthProvider";
import { formatKickoff } from "@/lib/time";
import { useHold } from "@/lib/useHold";
import { useNamedTab } from "@/lib/useNamedTab";
import { FullTable } from "@/product/shared/StandingsTable";
import { countryLabel } from "@/product/matches/country";
import { CoverageChip, LevelBadge } from "@/product/shared/CoverageLevel";
import { EntityHeader } from "@/product/shared/intelligence/Pieces";
import { NotOffered } from "@/product/shared/Unavailable";
import { leaderFigure } from "@/product/shared/reference";
import {
  defaultSection,
  hasCompleteSplits,
  tableSections,
  type Split,
} from "@/product/shared/standings";
import { matchRound, stageLabel, tableLabel } from "@/product/shared/rounds";
import { mixedGroups, splitGroups } from "@/product/teams/phaseTable";
import {
  Card,
  EmptyState,
  ErrorState,
  SkeletonBlock,
  SkeletonCards,
} from "@/product/shared/States";
import { MissingPage } from "@/product/shared/MissingPage";
import {
  chosenTab,
  competitionModules,
  FAMILY_ORDER,
  familyLevel,
  hasFormat,
  type CompetitionTab,
} from "./model";
import { competitionApi } from "./api";
import { Block } from "./Block";
import { ExpectedTableView } from "./ExpectedTableBlock";
import { expectedToShow } from "./expectedModel";
import { FormatTab } from "./FormatTab";
import { matchdayText } from "./matchday";
import { SeasonTablesBlock, tableViews } from "./SeasonTables";
import { WhatIf } from "./WhatIf";
import { t } from "./text";

const NO_TEAMS: ReadonlySet<number> = new Set();

const SPLITS: readonly Split[] = ["all", "home", "away"];

/** A table's name for assistive technology, with the side it counts when it is not the whole table («Premier League · Local»). */
function withSide(label: string, side: string | null): string {
  return side ? `${label} · ${side}` : label;
}

// ── the tables ──────────────────────────────────────────────────────────────────────────────────────────────────────────────

export function ProviderTables({
  table,
  matches = [],
  initialSplit = "all",
}: {
  table: CompetitionTable;
  /** The competition's latest matches, asked only when a table puts two groups together (IA-348): they tell the groups apart. */
  matches?: readonly MatchSummary[];
  /** The games shown first (the tests draw each choice); the reader then chooses. */
  initialSplit?: Split;
}) {
  const sections = tableSections(table);
  const [chosen, setChosen] = useState<string | null>(null);
  const [split, setSplit] = useState<Split>(initialSplit);
  const id = chosen ?? defaultSection(sections);
  const section = sections.find((s) => s.id === id) ?? sections[0];
  if (!section)
    return <p className="text-sm text-muted-foreground">{t("competitions.table.none")}</p>;
  // UX-331 (PM-05-08, lámina I07 «Tablas»): «General · Local · Visitante», only when every row of the stage brings both sides
  const sides = section.tables.every((tb) => hasCompleteSplits(tb.rows));
  const shown: Split = sides ? split : "all";
  const sideWord = shown === "all" ? null : t(`competitions.table.venue.${shown}`);
  return (
    <div className="space-y-3" data-testid="provider-tables">
      {sections.length > 1 ? (
        <div className="-mx-1 overflow-x-auto px-1 py-1 [scrollbar-width:none]">
          <Segmented<string>
            full={false}
            className="min-w-max"
            value={section.id}
            onChange={setChosen}
            label={t("competitions.table.stage")}
            testId="table-stages"
            options={sections.map((s) => ({
              value: s.id,
              label: s.stage
                ? stageLabel(s.stage)
                : tableLabel(s.tables[0]?.label ?? t("competitions.table.other")),
            }))}
          />
        </div>
      ) : null}
      {sides ? (
        <Segmented<Split>
          full
          value={shown}
          onChange={setSplit}
          label={t("competitions.table.venue.label")}
          testId="table-venue"
          options={SPLITS.map((v) => ({ value: v, label: t(`competitions.table.venue.${v}`) }))}
        />
      ) : null}
      {section.tables.map((tb, i, all) => {
        // IA-348: the two cuadrangulares come as one table (ranks 1 to 4 twice); the stage's matches split it into its groups
        const groups = splitGroups(tb.rows, tb.stage, matches);
        // BE-121 (UX-330): «Jornada 17 de 38» in the table's head, only when the API sends it (the stage's whole calendar)
        const matchday = matchdayText(tb.matchday);
        const named = tableLabel(tb.label);
        // two tables under one name (the provider's «USL Championship» for each of its two conferences) are told apart by their number
        const label = all.some((x) => x !== tb && tableLabel(x.label) === named)
          ? t("competitions.table.groupLabel", { table: named, n: i + 1, count: all.length })
          : named;
        const head = all.length > 1 ? label : null;
        // UX-363: what each place gives, as a club's page and a match already mark it - by the season's rules when they were read
        const reviewed = tb.zones_reviewed === true;
        return (
          <div key={tb.key} className="space-y-1">
            {head || matchday ? (
              <p className="text-caption font-medium text-muted-foreground">
                {head}
                {head && matchday ? " · " : null}
                {matchday ? <span data-testid="table-matchday">{matchday}</span> : null}
              </p>
            ) : null}
            {groups ? (
              <div className="space-y-4" data-testid="table-groups">
                <p className="text-caption text-muted-foreground">
                  {t("competitions.table.groups", { count: groups.length })}
                </p>
                {groups.map((rows, i) => (
                  <FullTable
                    key={rows[0]?.team_id ?? i}
                    rows={rows}
                    split={shown}
                    mine={NO_TEAMS}
                    marks
                    reviewed={reviewed}
                    label={withSide(
                      t("competitions.table.groupLabel", {
                        table: label,
                        n: i + 1,
                        count: groups.length,
                      }),
                      sideWord,
                    )}
                  />
                ))}
              </div>
            ) : (
              <FullTable
                rows={tb.rows}
                split={shown}
                mine={NO_TEAMS}
                marks
                reviewed={reviewed}
                label={withSide(label, sideWord)}
              />
            )}
          </div>
        );
      })}
      {shown !== "all" ? (
        <p className="text-caption text-muted-foreground" data-testid="table-venue-note">
          {t(`competitions.table.venue.note.${shown}`)}
        </p>
      ) : null}
      {table.computed ? (
        <p className="text-caption text-subtle-foreground" data-testid="table-source">
          {t("competitions.table.computed")}
        </p>
      ) : null}
    </div>
  );
}

/**
 * IA-508: the block is of the last season played, while the one of the header has not begun. The provider opens a season weeks before
 * its first match - 23 competitions had 2027 open on 22-dec-2026 -, and the page showed the 2026 tables under «Temporada 2027».
 */
export function LastSeasonNote({
  of,
  current,
  what,
}: {
  of: number | null | undefined;
  current: number | null | undefined;
  what: "table" | "tables" | "leaders";
}) {
  if (!of || !current || of >= current) return null;
  return (
    <p className="text-caption text-muted-foreground" data-testid="last-season">
      {t(`competitions.lastSeason.${what}`, { season: of, current })}
    </p>
  );
}

/**
 * The card of the tables PrediGol computes. FE-014: nothing at all when none of them is one the block shows - Scotland, Denmark or
 * Argentina compute only the league's own final table, which «Tabla» already is, and their page opened on an empty box.
 */
export function OwnTables({
  data,
  current,
  whatIf,
}: {
  data: SeasonTables;
  current: number | null;
  whatIf: boolean;
}) {
  if (tableViews(data).length === 0) return null;
  return (
    <Card className="p-4 sm:p-5">
      <SeasonTablesBlock
        data={data}
        note={<LastSeasonNote of={data.season} current={current} what="tables" />}
      >
        {/* plan PM, PM-09-03 (UX-181): the reader's own calculation, behind FBI_WHAT_IF (DM-14) */}
        {(table, places) =>
          whatIf && !places ? <WhatIf key={table.key} data={data} table={table} /> : null
        }
      </SeasonTablesBlock>
    </Card>
  );
}

export function TableTab({
  id,
  season,
  current,
}: {
  id: string;
  season: number | undefined;
  current: number | null;
}) {
  const { competitionTables, whatIf, expectedTable } = usePmReaderSwitches();
  const standings = useQuery(live.standings(id));
  // PM-09-06 (UX-333): the expected table of the season the provider's table shows, while FBI_EXPECTED_TABLE is on
  const expected = useQuery({
    ...live.competitionExpectedTable(id, standings.data?.data?.season),
    enabled: expectedTable && !standings.isPending,
  });
  const xt = expectedTable ? expectedToShow(expected.data) : null;
  // IA-348: only a table that puts two groups together needs the matches that tell them apart (the latest 100 of the competition)
  const mixed = (standings.data?.data?.tables ?? []).some((tb) => mixedGroups(tb.rows));
  const stageMatches = useQuery({
    ...live.matches({ competition_id: Number(id), order: "desc", limit: 100 }),
    enabled: mixed && Number.isFinite(Number(id)),
  });
  // until they arrive the table would read as one group with its places twice: its place is kept instead (IA-508)
  const groupsPending = mixed && stageMatches.isPending;
  const tables = useQuery({
    ...competitionApi.seasonTables(id, season),
    enabled: competitionTables,
  });
  const computed = tables.data?.status === "ok" ? tables.data.data : null;
  return (
    <div className="max-lg:settles grid grid-cols-1 gap-4 lg:grid-cols-[minmax(0,1fr)_minmax(0,1fr)] lg:items-start">
      {competitionTables && tables.isPending ? (
        // the computed tables arrive after the provider's: their place is kept so the page does not jump (CLS, PM-15-02)
        <Card className="p-4 sm:p-5">
          <SkeletonCards count={6} />
        </Card>
      ) : null}
      {computed ? <OwnTables data={computed} current={current} whatIf={whatIf} /> : null}
      <Block title={t("competitions.table.title")} icon={<ListOrdered className="h-4 w-4" />}>
        {standings.isPending || groupsPending ? (
          <SkeletonCards count={1} />
        ) : standings.data?.data ? (
          <>
            <LastSeasonNote of={standings.data.data.season} current={current} what="table" />
            <ProviderTables table={standings.data.data} matches={stageMatches.data?.data ?? []} />
          </>
        ) : standings.isError && !missing(standings.error) ? (
          <ErrorState error={standings.error} onRetry={() => void standings.refetch()} />
        ) : (
          <p className="text-sm text-muted-foreground">{t("competitions.table.none")}</p>
        )}
      </Block>
      {xt ? (
        <Block title={t("competitions.expected.title")} icon={<LineChart className="h-4 w-4" />}>
          <ExpectedTableView data={xt} />
        </Block>
      ) : null}
    </div>
  );
}

// ── the calendar and the results ────────────────────────────────────────────────────────────────────────────────────────────

export function MatchItem({ m }: { m: MatchSummary }) {
  return (
    <Link
      to="/matches/$fixtureId"
      params={{ fixtureId: String(m.id) }}
      className="flex min-h-12 items-center gap-3 py-2 hover:text-primary"
      data-testid="competition-match"
    >
      <span className="numeric w-24 shrink-0 text-caption text-muted-foreground">
        {formatKickoff(m.kickoff_at)}
        {m.round ? (
          <span className="block text-subtle-foreground">{matchRound(m, m.competition.name)}</span>
        ) : null}
      </span>
      <span className="min-w-0 flex-1 space-y-0.5 text-sm">
        <TeamName name={m.home.name} logo={m.home.logo_url} size={18} wrap />
        <TeamName name={m.away.name} logo={m.away.logo_url} size={18} wrap />
      </span>
      {m.score ? (
        <span className="numeric flex shrink-0 flex-col items-end text-sm font-semibold">
          <span>{m.score.home}</span>
          <span>{m.score.away}</span>
        </span>
      ) : null}
      <ChevronRight aria-hidden className="h-4 w-4 shrink-0 text-subtle-foreground" />
    </Link>
  );
}

function MatchList({ query, empty }: { query: ReturnType<typeof useMatchesOf>; empty: string }) {
  if (query.isPending) return <SkeletonCards count={2} />;
  if (query.isError) return <ErrorState error={query.error} onRetry={() => void query.refetch()} />;
  const rows = query.data?.data ?? [];
  if (rows.length === 0) return <p className="text-sm text-muted-foreground">{empty}</p>;
  return (
    <div className="divide-y divide-border">
      {rows.map((m) => (
        <MatchItem key={m.id} m={m} />
      ))}
    </div>
  );
}

function useMatchesOf(id: number, status: "scheduled" | "finished") {
  return useQuery(
    live.matches({
      competition_id: id,
      status,
      order: status === "scheduled" ? "asc" : "desc",
      limit: 20,
    }),
  );
}

function CalendarTab({
  id,
  name,
  reference,
}: {
  id: number;
  name: string;
  reference: CompetitionReference | null;
}) {
  const upcoming = useMatchesOf(id, "scheduled");
  const results = useMatchesOf(id, "finished");
  const current = reference?.current_rounds ?? [];
  const known = reference?.rounds.status === "ok" ? reference.rounds.data : [];
  return (
    <div className="max-lg:settles grid gap-4 lg:grid-cols-2">
      <Block
        title={t("competitions.calendar.upcoming")}
        icon={<CalendarDays className="h-4 w-4" />}
      >
        {current.length > 0 ? (
          <p className="text-caption text-muted-foreground">
            {t("competitions.calendar.current", {
              rounds: current
                .map((round) => matchRound(known.find((r) => r.round === round) ?? { round }, name))
                .join(" · "),
            })}
          </p>
        ) : null}
        <MatchList query={upcoming} empty={t("competitions.calendar.upcomingNone")} />
      </Block>
      <Block title={t("competitions.calendar.results")} icon={<CalendarDays className="h-4 w-4" />}>
        <MatchList query={results} empty={t("competitions.calendar.resultsNone")} />
      </Block>
    </div>
  );
}

// ── the leaders ─────────────────────────────────────────────────────────────────────────────────────────────────────────────

const LEADER_KINDS: readonly LeaderListName[] = [
  "topscorers",
  "topassists",
  "topyellowcards",
  "topredcards",
];

export function LeadersTab({ reference }: { reference: CompetitionReference }) {
  // «Jugadores» (UX-339), with the shots, key passes, dribbles and rating PrediGol computes: one tap away while it is on
  const { playersHub } = useUxFixSwitches();
  const lists = reference.leaders.status === "ok" ? reference.leaders.data : [];
  const kinds = LEADER_KINDS.filter((k) => lists.some((l) => l.kind === k && l.rows.length > 0));
  const [kind, setKind] = useState<LeaderListName | null>(null);
  const shown = lists.find((l) => l.kind === (kind ?? kinds[0]));
  if (!shown)
    return (
      <Card className="p-4">
        <EmptyState title={t("competitions.leaders.none")} />
      </Card>
    );
  return (
    <Block
      title={t("competitions.leaders.title")}
      icon={<Trophy className="h-4 w-4" />}
      testId="competition-leaders"
    >
      <LastSeasonNote of={shown.season} current={reference.season} what="leaders" />
      {kinds.length > 1 ? (
        <div className="-mx-1 overflow-x-auto px-1 py-1 [scrollbar-width:none]">
          <Segmented<LeaderListName>
            full={false}
            className="min-w-max"
            value={shown.kind}
            onChange={setKind}
            label={t("competitions.leaders.choose")}
            testId="leader-kinds"
            options={kinds.map((k) => ({ value: k, label: t(`competitions.leaders.kind.${k}`) }))}
          />
        </div>
      ) : null}
      <ol className="divide-y divide-border">
        {shown.rows.slice(0, 10).map((r) => {
          const who = (
            <span className="min-w-0 flex-1">
              <span className="block truncate text-sm font-semibold">{r.name ?? "—"}</span>
              {r.team ? (
                <span className="block truncate text-caption text-muted-foreground">{r.team}</span>
              ) : null}
            </span>
          );
          return (
            <li
              key={`${r.rank}-${r.provider_player_id}`}
              className="flex min-h-12 items-center gap-3 py-1.5"
            >
              <span className="numeric w-6 shrink-0 text-caption text-muted-foreground">
                {r.rank}
              </span>
              {r.player_id !== null ? (
                <Link
                  to="/players/$playerId"
                  params={{ playerId: String(r.player_id) }}
                  className="tap-y relative flex min-w-0 flex-1 items-center hover:text-primary"
                >
                  {who}
                </Link>
              ) : (
                who
              )}
              <span className="numeric shrink-0 text-base font-bold">
                {leaderFigure(shown.kind, r) ?? "—"}
              </span>
            </li>
          );
        })}
      </ol>
      {shown.matches || shown.unnamed ? (
        <p className="text-caption text-subtle-foreground">
          {[
            shown.matches ? t("competitions.leaders.counted", { count: shown.matches }) : null,
            shown.unnamed ? t("competitions.leaders.unnamed", { count: shown.unnamed }) : null,
          ]
            .filter(Boolean)
            .join(" ")}
        </p>
      ) : null}
      {playersHub ? (
        <Link
          to="/teams"
          search={{ tab: "players", c: reference.competition_id } as never}
          className="inline-flex min-h-11 items-center gap-1 text-sm font-semibold text-primary hover:underline"
          data-testid="competition-leaders-hub"
        >
          {t("competitions.leaders.allPlayers")}
          <ChevronRight aria-hidden className="h-4 w-4" />
        </Link>
      ) : null}
    </Block>
  );
}

// ── the coverage ────────────────────────────────────────────────────────────────────────────────────────────────────────────

export function CoverageTab({ availability }: { availability: CompetitionAvailability }) {
  return (
    <Block
      title={t("competitions.coverage.title")}
      icon={<ShieldCheck className="h-4 w-4" />}
      testId="competition-coverage"
    >
      <p className="text-small text-muted-foreground">{t("competitions.coverage.intro")}</p>
      <ul className="divide-y divide-border">
        {FAMILY_ORDER.map((f) => {
          const level = familyLevel(availability, f);
          return (
            <li key={f} className="flex min-h-12 items-center gap-3 py-2">
              {level ? <LevelBadge level={level} /> : <span className="w-8" />}
              <span className="min-w-0 flex-1">
                <span className="block text-sm font-semibold">
                  {t(`competitions.coverage.family.${f}`)}
                </span>
                <span className="block text-caption text-muted-foreground">
                  {level
                    ? t(`competitions.coverage.meaning.${level}`)
                    : t("competitions.coverage.unmeasured")}
                </span>
              </span>
            </li>
          );
        })}
      </ul>
      <p className="text-caption text-subtle-foreground">{t("competitions.coverage.note")}</p>
    </Block>
  );
}

// ── the page ────────────────────────────────────────────────────────────────────────────────────────────────────────────────

/** league, cup, supercup or friendly (core.competitions.type); anything else reads as a league. */
export function competitionKind(type: string): "league" | "cup" | "supercup" | "friendly" {
  return type === "cup" || type === "supercup" || type === "friendly" ? type : "league";
}

function missing(error: unknown): boolean {
  return error instanceof LiveApiError && error.status === 404;
}

export function CompetitionPage({ competitionId }: { competitionId: string }) {
  const auth = useAuth();
  const { competitionPage } = usePmReaderSwitches();
  const availabilityOn = auth.user?.availability === true;
  const search = useSearch({ strict: false }) as { tab?: string };
  const navigate = useNavigate();
  const detail = useQuery({ ...live.competition(competitionId), enabled: competitionPage });
  const standings = useQuery({ ...live.standings(competitionId), enabled: competitionPage });
  const reference = useQuery({
    ...live.competitionReference(competitionId),
    enabled: competitionPage,
  });
  const coverage = useQuery({
    ...competitionApi.availability(competitionId),
    enabled: competitionPage && availabilityOn,
    retry: false,
  });
  // UX-392: how it is played, from its regulation or its sheet; only the friendlies have nothing to say
  const format = useQuery({ ...competitionApi.format(competitionId), enabled: competitionPage });
  // which tabs it has is known with these four: until then the bar and what is under it keep their place, two seconds at most, so no
  // tab comes or goes under a finger (UX-488, as in a match)
  const undecided = useHold(
    competitionPage &&
      (standings.isPending ||
        reference.isPending ||
        format.isPending ||
        (availabilityOn && coverage.isPending)),
    competitionId,
  );
  useNamedTab(detail.data?.data.competition.name);
  if (!competitionPage)
    return (
      <Card className="p-4">
        <EmptyState page title={t("competitions.closed")} />
      </Card>
    );
  if (detail.isPending) return <SkeletonCards count={3} />;
  if (detail.isError)
    return missing(detail.error) ? (
      <MissingPage
        title={t("competitions.missing")}
        to="/competitions"
        list={t("competitions.directory.title")}
      />
    ) : (
      <Card>
        <ErrorState page error={detail.error} onRetry={() => void detail.refetch()} />
      </Card>
    );
  const c = detail.data.data.competition;
  const ref = reference.data?.data ?? null;
  const availability = coverage.data?.data.competitions[0] ?? null;
  const hasLeaders =
    !!ref && ref.leaders.status === "ok" && ref.leaders.data.some((l) => l.rows.length > 0);
  // the computed tables are of leagues the provider gives a table of too: a cup with none opens on its matches (IA-508)
  // a question that failed says nothing about the league: its tab stays, with what happened and a way to ask again (UX-443)
  const unread = (q: { isError: boolean; error: unknown }) => q.isError && !missing(q.error);
  const hasTable = standings.isPending || unread(standings) || !!standings.data?.data;
  const modules = competitionModules(availability, {
    table: hasTable,
    leaders: hasLeaders,
    leadersPending: reference.isPending || unread(reference),
    format: format.isPending || unread(format) || hasFormat(format.data?.data),
  });
  const tab = chosenTab(search.tab, modules.tabs);
  // a tournament of its own that is over has no season in play (Paraguay's Clausura): the one its data is of (UX-393)
  const season = c.current_season ?? ref?.season ?? standings.data?.data?.season;
  const facts = [
    countryLabel(c.country, c.country_code) ?? t("competitions.world"),
    t(`competitions.type.${competitionKind(c.type)}`),
    season ? t("competitions.season", { season }) : null,
  ].filter((x): x is string => Boolean(x));
  return (
    <div
      className="mx-auto flex w-full max-w-6xl flex-col gap-5"
      data-testid="competition-page"
      data-tab={tab}
    >
      <EntityHeader kind="competition" name={c.name} logo={c.logo_url} facts={facts} />
      {undecided ? (
        <>
          {availabilityOn ? <SkeletonBlock className="-mt-2 h-6 w-44 rounded-full" /> : null}
          <SkeletonBlock className="h-12 w-full max-w-md rounded-full" />
          <SkeletonCards count={6} />
        </>
      ) : (
        <>
          {modules.level ? (
            <div className="-mt-2 flex flex-wrap items-center gap-2">
              <CoverageChip level={modules.level} label={modules.label ?? undefined} />
            </div>
          ) : null}
          <div className="-mx-1 overflow-x-auto px-1 py-1 [scrollbar-width:none]">
            <Segmented<CompetitionTab>
              full={false}
              className="min-w-max"
              value={tab}
              onChange={(v) =>
                void navigate({ to: ".", search: { tab: v } as never, replace: true })
              }
              label={t("competitions.tabsLabel")}
              testId="competition-tabs"
              options={modules.tabs.map((v) => ({ value: v, label: t(`competitions.tabs.${v}`) }))}
            />
          </div>
          {modules.notOffered.length > 0 ? (
            <NotOffered
              subjects={modules.notOffered.map((m) => t(`competitions.notOffered.${m}`))}
            />
          ) : null}
        </>
      )}
      {/* there from the start, so what it asks for is asked at once */}
      <div hidden={undecided}>
        {tab === "table" ? (
          <TableTab id={competitionId} season={undefined} current={c.current_season} />
        ) : tab === "leaders" && ref ? (
          <LeadersTab reference={ref} />
        ) : tab === "format" ? (
          format.data?.data ? (
            <FormatTab data={format.data.data} supercup={c.type === "supercup"} />
          ) : format.isError ? (
            <Card>
              <ErrorState error={format.error} onRetry={() => void format.refetch()} />
            </Card>
          ) : (
            <SkeletonCards count={2} />
          )
        ) : tab === "coverage" && availability ? (
          <CoverageTab availability={availability} />
        ) : (
          <CalendarTab id={c.id} name={c.name} reference={ref} />
        )}
      </div>
    </div>
  );
}

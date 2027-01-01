/**
 * A competition's page (plan PM, PM-09-04; UX-178; lámina I07): its table, its matches, its leaders and how it is played, with the star
 * that follows it under its name (UX-511). Built from routes readers already have - the competition (`/competitions/{id}`), its tables by
 * stage (`/standings`), the leaders and rounds (`/reference`), its matches (`/matches?competition_id=`), how it is played
 * (`/competitions/{id}/format`, UX-392) - and, where they are on, the season tables computed from the regulation (BE-082,
 * `FBI_COMPETITION_TABLES`) and the expected table. Each tab is shown by its own data (`model.ts`).
 *
 * Shown only while `FBI_COMPETITION_PAGE` is on. Nothing here is a forecast; «Qué se juega» waits for its signature (DM-14).
 */
import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { Link, useNavigate, useSearch } from "@tanstack/react-router";
import { ChevronRight, LineChart, ListOrdered, Trophy } from "lucide-react";
import { TeamLogo } from "@/components/football/Logos";
import { Segmented } from "@/components/ui/segmented";
import { LiveApiError } from "@/lib/api/v1/client";
import { live } from "@/lib/api/v1/queries";
import type {
  CompetitionReference,
  CompetitionTable,
  LeaderListName,
} from "@/lib/api/v1/types_center";
import type { MatchSummary } from "@/lib/api/v1/types";
import type { SeasonTables } from "@/lib/api/v1/types_season_tables";
import { usePmReaderSwitches, useUxFixSwitches } from "@/lib/auth/AuthProvider";
import { useHold } from "@/lib/useHold";
import { useNamedTab } from "@/lib/useNamedTab";
import { FullTable } from "@/product/shared/StandingsTable";
import { LeagueStar } from "@/product/favorites/LeagueStar";
import { countryLabel } from "@/product/matches/country";
import { Face } from "@/product/players/pieces";
import { EntityHeader } from "@/product/shared/intelligence/Pieces";
import { useLeagueTable } from "@/product/shared/leagueTable";
import { leaderFigure } from "@/product/shared/reference";
import {
  defaultSection,
  dockedIn,
  hasCompleteSplits,
  tableSections,
  type Split,
} from "@/product/shared/standings";
import { ofTournament, stageLabel, tableLabel } from "@/product/shared/rounds";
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
  competitionKind,
  competitionTabs,
  hasFormat,
  type CompetitionTab,
} from "./model";
import { competitionApi } from "./api";
import { Block } from "./Block";
import { ChampionBlock } from "./ChampionBlock";
import { CompetitionMatches } from "./CompetitionMatches";
import { ExpectedTableView } from "./ExpectedTableBlock";
import { expectedToShow } from "./expectedModel";
import { FormatTab } from "./FormatTab";
import { matchdayText } from "./matchday";
import { OutlookTab } from "./OutlookTab";
import { RecapTab } from "./RecapTab";
import { SeasonTablesBlock, tableViews } from "./SeasonTables";
import { WhatIf } from "./WhatIf";
import { t } from "./text";
import { genderOf } from "@/product/matches/facets";
import { OfSide, useOfWomen } from "@/product/shared/Women";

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
        <div className="relative -mx-1 overflow-x-auto px-1 py-1 [scrollbar-width:none]">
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
        // alone on the page, a table still says of which tournament it is: a finished «Apertura» read as the whole season (UX-555)
        const head =
          all.length > 1 || (sections.length === 1 && ofTournament(tb.label)) ? label : null;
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
                    opens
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
                opens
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
  const { table: standings, begun } = useLeagueTable(id, season);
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
  // the points a club won and does not have (UX-574): the table beside says fewer
  const docked = new Map(
    (standings.data?.data?.tables ?? []).flatMap((tb) =>
      dockedIn(tb.rows).map((d) => [d.row.team_id, d.points] as const),
    ),
  );
  return (
    <div className="max-lg:settles grid grid-cols-1 gap-4 lg:grid-cols-[minmax(0,1fr)_minmax(0,1fr)] lg:items-start">
      {/* the classification first: it is what a reader opens a league for (UX-511) */}
      <Block title={t("competitions.table.title")} icon={<ListOrdered className="h-4 w-4" />}>
        {standings.isPending || groupsPending ? (
          <SkeletonCards count={1} />
        ) : standings.data?.data ? (
          <>
            <LastSeasonNote
              of={standings.data.data.season}
              current={current}
              what={begun ? "table" : "tables"}
            />
            <ProviderTables table={standings.data.data} matches={stageMatches.data?.data ?? []} />
          </>
        ) : standings.isError && !missing(standings.error) ? (
          <ErrorState error={standings.error} onRetry={() => void standings.refetch()} />
        ) : (
          <p className="text-sm text-muted-foreground">{t("competitions.table.none")}</p>
        )}
      </Block>
      <div className="flex min-w-0 flex-col gap-4">
        {competitionTables && tables.isPending ? (
          // the computed tables arrive after the other: their place is kept so the page does not jump (CLS, PM-15-02)
          <Card className="p-4 sm:p-5">
            <SkeletonCards count={6} />
          </Card>
        ) : null}
        {computed ? <OwnTables data={computed} current={current} whatIf={whatIf} /> : null}
        {xt ? (
          <Block title={t("competitions.expected.title")} icon={<LineChart className="h-4 w-4" />}>
            <ExpectedTableView data={xt} docked={docked} />
          </Block>
        ) : null}
      </div>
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
  const her = useOfWomen();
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
        <div className="relative -mx-1 overflow-x-auto px-1 py-1 [scrollbar-width:none]">
          <Segmented<LeaderListName>
            full={false}
            className="min-w-max"
            value={shown.kind}
            onChange={setKind}
            label={t("competitions.leaders.choose")}
            testId="leader-kinds"
            options={kinds.map((k) => ({
              value: k,
              label: her(t(`competitions.leaders.kind.${k}`)),
            }))}
          />
        </div>
      ) : null}
      <ol className="divide-y divide-border">
        {shown.rows.slice(0, 10).map((r) => {
          const who = (
            <>
              <Face name={r.name ?? "—"} photo={r.photo_url} />
              <span className="min-w-0 flex-1">
                <span className="block break-words text-sm font-semibold leading-snug">
                  {r.name ?? "—"}
                </span>
                {r.team ? (
                  <span className="flex min-w-0 items-center gap-1.5 text-caption text-muted-foreground">
                    <TeamLogo src={r.team_logo} name={r.team} size={14} />
                    <span className="min-w-0 break-words">{r.team}</span>
                  </span>
                ) : null}
              </span>
            </>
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
                  className="tap-y relative flex min-w-0 flex-1 items-center gap-3 hover:text-primary"
                >
                  {who}
                </Link>
              ) : (
                <span className="flex min-w-0 flex-1 items-center gap-3">{who}</span>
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

// ── the page ────────────────────────────────────────────────────────────────────────────────────────────────────────────────

function missing(error: unknown): boolean {
  return error instanceof LiveApiError && error.status === 404;
}

export function CompetitionPage({ competitionId }: { competitionId: string }) {
  const { competitionPage } = usePmReaderSwitches();
  const search = useSearch({ strict: false }) as { tab?: string };
  const navigate = useNavigate();
  const detail = useQuery({ ...live.competition(competitionId), enabled: competitionPage });
  const standings = useQuery({ ...live.standings(competitionId), enabled: competitionPage });
  const reference = useQuery({
    ...live.competitionReference(competitionId),
    enabled: competitionPage,
  });
  // UX-392: how it is played, from its regulation or its sheet; only the friendlies have nothing to say
  const format = useQuery({ ...competitionApi.format(competitionId), enabled: competitionPage });
  // UX-625: what its last match day came to; none in a cup, before the first one is over or a month after the last
  const recap = useQuery({ ...competitionApi.recap(competitionId), enabled: competitionPage });
  // UX-629: who won its last final, until it is played again
  const champion = useQuery({
    ...competitionApi.champion(competitionId),
    enabled: competitionPage,
  });
  // which tabs it has is known with these five: until then the bar and what is under it keep their place, two seconds at most, so no
  // tab comes or goes under a finger (UX-488, as in a match)
  const undecided = useHold(
    competitionPage &&
      (standings.isPending ||
        reference.isPending ||
        format.isPending ||
        recap.isPending ||
        champion.isPending),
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
  const hasLeaders =
    !!ref && ref.leaders.status === "ok" && ref.leaders.data.some((l) => l.rows.length > 0);
  // the computed tables are of leagues the provider gives a table of too: a cup with none opens on its matches (IA-508)
  // a question that failed says nothing about the league: its tab stays, with what happened and a way to ask again (UX-443)
  const unread = (q: { isError: boolean; error: unknown }) => q.isError && !missing(q.error);
  const hasTable = standings.isPending || unread(standings) || !!standings.data?.data;
  const told = { day: recap.data?.data ?? null, champion: champion.data?.data ?? null };
  const tabs = competitionTabs({
    recap: !!(told.day ?? told.champion),
    table: hasTable,
    outlook: detail.data.data.outlook === true,
    leaders: hasLeaders,
    format: format.isPending || unread(format) || hasFormat(format.data?.data),
  });
  const tab = chosenTab(search.tab, tabs);
  const open = (v: CompetitionTab) =>
    void navigate({ to: ".", search: { tab: v } as never, replace: true });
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
      <div className="flex flex-col gap-5 sm:flex-row sm:items-center">
        <div className="min-w-0 flex-1">
          <EntityHeader kind="competition" name={c.name} logo={c.logo_url} facts={facts} />
        </div>
        {/* its star, as a club's (UX-511): a league was only followed from Partidos and from the profile */}
        <div className="empty:hidden sm:w-44 sm:shrink-0">
          <LeagueStar
            wide
            league={{
              id: c.id,
              name: c.name,
              country: c.country,
              logo_url: c.logo_url ?? null,
              flag_url: c.flag_url ?? null,
            }}
          />
        </div>
      </div>
      {undecided ? (
        <>
          <SkeletonBlock className="h-12 w-full max-w-md rounded-full" />
          <SkeletonCards count={6} />
        </>
      ) : tabs.length > 1 ? (
        <div className="relative -mx-1 overflow-x-auto px-1 py-1 [scrollbar-width:none]">
          <Segmented<CompetitionTab>
            full={false}
            // five of them fit on a phone of 360 points, the commonest here (UX-628)
            className="min-w-max max-[379px]:[&>button]:px-2 max-[379px]:[&>button]:tracking-normal"
            value={tab}
            onChange={open}
            label={t("competitions.tabsLabel")}
            testId="competition-tabs"
            options={tabs.map((v) => ({ value: v, label: t(`competitions.tabs.${v}`) }))}
          />
        </div>
      ) : null}
      {/* there from the start, so what it asks for is asked at once */}
      <div hidden={undecided}>
        {tab === "recap" ? (
          <div className="space-y-4 sm:space-y-5">
            {told.champion ? (
              <ChampionBlock
                told={told.champion}
                last={!told.day}
                onMatches={() => open("calendar")}
              />
            ) : null}
            {told.day ? (
              <RecapTab recap={told.day} current={c.current_season} tabs={tabs} onTab={open} />
            ) : null}
          </div>
        ) : tab === "table" ? (
          <TableTab id={competitionId} season={undefined} current={c.current_season} />
        ) : tab === "outlook" ? (
          <OutlookTab id={competitionId} />
        ) : tab === "leaders" && ref ? (
          <OfSide women={genderOf(c) === "women"}>
            <LeadersTab reference={ref} />
          </OfSide>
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
        ) : (
          <CompetitionMatches id={c.id} name={c.name} />
        )}
      </div>
    </div>
  );
}

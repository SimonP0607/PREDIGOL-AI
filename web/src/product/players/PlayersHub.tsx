/**
 * «Jugadores», the tab beside «Equipos» (módulo Jugadores, fase 3; lámina J01, approved by the owner on 18-dic-2026; UX-339, UX-373),
 * behind FBI_PLAYERS_HUB. A competition at a time, in its newest season with player statistics:
 * - a search by name (GET /players?q) and the filters: the competition in sight and, on a phone, the team, the position and the
 *   nationality in a sheet (UX-511: four lists before the first player), which hold for the leaders and for the table;
 * - «Líderes», in total or per 90 minutes, and «Destacados», the best rated of the latest round;
 * - every player of the season in one table that sorts by column, the scorers first.
 * A league without player statistics of enough of its matches has the lists of goals, assists and yellow cards of its page, and says so.
 * Since UX-342 the provider's photo (decision of the owner of 21-dic). No probability of a player.
 */
import { useMemo, useState } from "react";
import { useInfiniteQuery, useQuery } from "@tanstack/react-query";
import { ChevronRight, Search } from "lucide-react";
import { useDebounced } from "@/lib/useDebounced";
import { fieldVariants } from "@/components/ui/field";
import { LiveApiError } from "@/lib/api/v1/client";
import { live } from "@/lib/api/v1/queries";
import type { CompetitionSummary } from "@/lib/api/v1/types";
import type { PlayerSummary } from "@/lib/api/v1/types_center";
import type { SeasonSort } from "@/lib/api/v1/types_seasonplayers";
import { useAuth } from "@/lib/auth/AuthProvider";
import { cn } from "@/lib/utils";
import { t as tc } from "@/product/competitions/text";
import { countryFromEnglish, countryLabel } from "@/product/matches/country";
import { ApiText } from "@/product/shared/ApiText";
import { FilterSheet } from "@/product/shared/FilterSheet";
import { Card, ErrorState, SkeletonCards } from "@/product/shared/States";
import { t as tp } from "@/product/teams/profileText";
import type { PositionKey } from "@/product/teams/playerTabs";
import { positionKey } from "@/product/teams/playerTabs";
import { ExploreTable } from "./ExploreTable";
import { Highlights } from "./Highlights";
import { playersHubApi, type HubFilters } from "./hubApi";
import {
  countedLists,
  filterPlayers,
  hubChoices,
  hubCompetitions,
  hubLists,
  nationalityChoices,
  type HubMode,
} from "./hubModel";
import { t } from "./hubText";
import { LeadersBlock } from "./Leaders";
import { Face, PillSelect, PlayerLink } from "./pieces";
import { ofWomen, womenSide } from "@/lib/i18n/feminine";

export interface HubSearch {
  c?: number | undefined;
  team?: number | undefined;
}

const POSITIONS: readonly PositionKey[] = ["Goalkeeper", "Defender", "Midfielder", "Attacker"];
/** The order the table opens with: what everybody looks for first. */
const FIRST_SORT: SeasonSort = "goals";

function nationLabel(english: string): string {
  return countryFromEnglish(english) ?? english;
}

/** «Italia · Serie A»; a competition of many countries is its name alone. */
function competitionLabel(c: CompetitionSummary): string {
  return [countryLabel(c.country, c.country_code), c.name].filter(Boolean).join(" · ");
}

const option = (c: CompetitionSummary) => ({ value: String(c.id), label: competitionLabel(c) });

const gone = (error: unknown) => error instanceof LiveApiError && error.status === 404;

/** The players a search found. */
export function PlayerRows({ players }: { players: readonly PlayerSummary[] }) {
  return (
    <ul className="card-surface divide-y divide-border rounded-card" data-testid="hub-results">
      {players.slice(0, 30).map((p) => {
        const pos = positionKey(p.position);
        return (
          <li key={p.id}>
            <PlayerLink
              id={p.id}
              className="flex min-h-12 items-center gap-3 px-4 py-2.5 hover:bg-elevated"
            >
              <Face name={p.name} photo={p.photo_url} />
              <span className="min-w-0 flex-1">
                <span className="block break-words text-sm font-semibold leading-snug">
                  {p.name}
                </span>
                <span className="block break-words text-caption text-muted-foreground">
                  {[
                    p.team,
                    pos ? ofWomen(tp(`playerprofile.position.${pos}`), womenSide(p.team)) : null,
                    p.nationality ? nationLabel(p.nationality) : null,
                  ]
                    .filter(Boolean)
                    .join(" · ")}
                </span>
              </span>
              <ChevronRight aria-hidden className="h-4 w-4 shrink-0 text-subtle-foreground" />
            </PlayerLink>
          </li>
        );
      })}
    </ul>
  );
}

function Found({ term, filters }: { term: string; filters: HubFilters }) {
  const found = useQuery(live.players({ q: term }));
  const players = found.data?.data ?? [];
  const kept = filterPlayers(players, filters);
  return (
    <section aria-label={t("playershub.results")}>
      {found.isError ? (
        <Card>
          <ErrorState error={found.error} onRetry={() => void found.refetch()} />
        </Card>
      ) : found.isPending ? (
        <SkeletonCards count={2} />
      ) : kept.length === 0 ? (
        <p className="text-sm text-muted-foreground" data-testid="hub-none">
          {players.length ? t("playershub.noneFiltered") : t("playershub.none", { q: term })}
        </p>
      ) : (
        <PlayerRows players={kept} />
      )}
    </section>
  );
}

/** A league without player statistics of enough of its matches: the lists of its page, and what it does not give. */
function CountedOnly({ competitionId }: { competitionId: number }) {
  const reference = useQuery(live.competitionReference(String(competitionId)));
  if (reference.isPending) return <SkeletonCards count={1} />;
  if (reference.isError)
    return (
      <Card>
        <ErrorState error={reference.error} onRetry={() => void reference.refetch()} />
      </Card>
    );
  const data = reference.data?.data;
  const counted = data?.leaders.status === "ok" ? data.leaders.data : [];
  const lists = countedLists(counted);
  if (lists.length === 0)
    return (
      <Card className="p-4">
        <p className="text-sm text-muted-foreground" data-testid="hub-leaders-empty">
          {t("playershub.leaders.empty")}
        </p>
      </Card>
    );
  return (
    <LeadersBlock
      lists={lists}
      mode="total"
      minMinutes={0}
      season={data?.season ?? null}
      told={null}
      unnamed={counted.find((l) => l.kind === "topscorers")?.unnamed ?? 0}
      note={t("playershub.leaders.none")}
    />
  );
}

function Season({ competitionId, filters }: { competitionId: number; filters: HubFilters }) {
  const [mode, setMode] = useState<HubMode>("total");
  const [sort, setSort] = useState<SeasonSort>(FIRST_SORT);
  const leaders = useQuery(playersHubApi.leaders(competitionId, filters));
  const best = useQuery(playersHubApi.highlights(competitionId));
  const table = useInfiniteQuery(playersHubApi.table(competitionId, filters, sort));
  if (gone(leaders.error)) return <CountedOnly competitionId={competitionId} />;
  const out = leaders.data?.data;
  const pages = table.data?.pages ?? [];
  const head = pages[0]?.data;
  const rows = pages.flatMap((p) => p.data.rows);
  const lists = out ? hubLists(mode, out.lists) : [];
  const nobody = head !== undefined && rows.length === 0;
  const highlights = best.data?.data;
  return (
    <>
      <div
        className={cn(
          "grid grid-cols-1 gap-6",
          highlights?.entries.length &&
            "lg:grid-cols-[minmax(0,1fr)_minmax(0,22rem)] lg:items-start",
        )}
      >
        {leaders.isError ? (
          <Card>
            <ErrorState error={leaders.error} onRetry={() => void leaders.refetch()} />
          </Card>
        ) : !out ? (
          <SkeletonCards count={2} />
        ) : lists.length ? (
          <LeadersBlock
            lists={lists}
            mode={mode}
            onMode={setMode}
            minMinutes={out.min_minutes}
            season={out.season}
            told={{ matches: out.matches, played: out.played ?? out.matches }}
            unnamed={out.unnamed ?? 0}
          />
        ) : (
          <p className="text-sm text-muted-foreground" data-testid="hub-leaders-empty">
            {nobody ? t("playershub.noneFiltered") : t("playershub.leaders.empty")}
          </p>
        )}
        {highlights ? <Highlights data={highlights} /> : null}
      </div>
      {table.isError ? null : !head ? (
        <SkeletonCards count={2} />
      ) : nobody ? null : (
        <ExploreTable
          rows={rows}
          total={pages.at(-1)?.meta.total ?? rows.length}
          sort={sort}
          onSort={setSort}
          onMore={table.hasNextPage ? () => void table.fetchNextPage() : undefined}
          busy={table.isPlaceholderData || table.isFetchingNextPage}
          minMinutes={head.min_minutes}
        />
      )}
      {out ? (
        <details
          className="group text-[0.8125rem] leading-relaxed text-muted-foreground"
          data-testid="hub-note"
        >
          <summary className="inline-flex min-h-11 cursor-pointer list-none items-center gap-1 font-semibold focus-visible:outline-none focus-visible:ring-1 focus-visible:ring-ring [&::-webkit-details-marker]:hidden">
            <ChevronRight
              aria-hidden
              className="h-4 w-4 transition-transform group-open:rotate-90"
            />
            {tp("playerprofile.sheet.howCounted")}
          </summary>
          <p>
            {t("playershub.updated")}{" "}
            {out.played !== undefined && out.matches < out.played
              ? `${t("playershub.leaders.partly")} `
              : null}
            <ApiText said={out.rule} />
          </p>
        </details>
      ) : null}
    </>
  );
}

export function PlayersHub({
  search,
  onSearch,
}: {
  search: HubSearch;
  onSearch: (next: HubSearch) => void;
}) {
  const auth = useAuth();
  const [q, setQ] = useState("");
  const [position, setPosition] = useState<PositionKey | null>(null);
  const [nationality, setNationality] = useState<string | null>(null);
  const term = useDebounced(q.trim());
  const comps = useQuery(live.competitions);
  const favorites = useQuery({ ...live.favorites, enabled: auth.user?.role === "USER" });
  const options = useMemo(() => hubCompetitions(comps.data?.data ?? []), [comps.data]);
  const listed = useMemo(() => hubChoices(options, competitionLabel), [options]);
  const mine = favorites.data?.leagues.find((l) => options.some((c) => c.id === l.id));
  const chosen =
    options.find((c) => c.id === search.c) ??
    // the reader's own league first; until his favourites answer, nothing is asked for another one
    (favorites.isLoading ? undefined : (options.find((c) => c.id === mine?.id) ?? options[0]));
  const filters: HubFilters = { team: search.team ?? null, position, nationality };
  // the choices of a filter are the season's own teams and nationalities, whatever is filtered
  const choices = useInfiniteQuery({
    ...playersHubApi.table(
      chosen?.id ?? 0,
      { team: null, position: null, nationality: null },
      FIRST_SORT,
    ),
    enabled: chosen !== undefined,
  });
  const season =
    choices.isError || choices.isPlaceholderData ? undefined : choices.data?.pages[0]?.data;
  const teams = season?.teams ?? [];
  const nations = nationalityChoices(
    (season?.nationalities ?? []).map((n) => n.name),
    nationLabel,
  );
  const team = teams.find((x) => x.id === search.team);
  const searching = term.length >= 2;
  // the team, the position and the nationality: in a sheet on a phone and a tablet, in their row at the desk
  const more = (inSheet: boolean) => (
    <>
      <PillSelect
        label={t("playershub.filters.team")}
        text={team?.name ?? t("playershub.filters.team")}
        value={team ? String(team.id) : ""}
        on={team !== undefined}
        options={[
          { value: "", label: t("playershub.filters.teamAll") },
          ...teams.map((x) => ({ value: String(x.id), label: x.name })),
        ]}
        onChange={(v) => onSearch({ c: chosen?.id, team: v ? Number(v) : undefined })}
        disabled={teams.length === 0 || searching}
        testId={`hub-team${inSheet ? "-sheet" : ""}`}
        wide={inSheet}
      />
      <PillSelect
        label={t("playershub.filters.position")}
        text={
          position ? tp(`playerprofile.position.${position}`) : t("playershub.filters.position")
        }
        value={position ?? ""}
        on={position !== null}
        options={[
          { value: "", label: t("playershub.filters.positionAll") },
          ...POSITIONS.map((p) => ({ value: p, label: tp(`playerprofile.position.${p}`) })),
        ]}
        onChange={(v) => setPosition(v ? (v as PositionKey) : null)}
        disabled={season === undefined && !searching}
        testId={`hub-position${inSheet ? "-sheet" : ""}`}
        wide={inSheet}
      />
      <PillSelect
        label={t("playershub.filters.nationality")}
        text={nationality ? nationLabel(nationality) : t("playershub.filters.nationality")}
        value={nationality ?? ""}
        on={nationality !== null}
        options={[{ value: "", label: t("playershub.filters.nationalityAll") }, ...nations]}
        onChange={(v) => setNationality(v || null)}
        disabled={nations.length === 0}
        testId={`hub-nationality${inSheet ? "-sheet" : ""}`}
        wide={inSheet}
      />
    </>
  );
  return (
    <div className="flex flex-col gap-6" data-testid="players-hub">
      <div
        role="search"
        aria-label={t("playershub.filters.label")}
        className="flex flex-col gap-3 lg:flex-row lg:items-center"
        data-testid="hub-filters"
      >
        <label className="relative block lg:w-[24rem] lg:shrink-0">
          <span className="sr-only">{t("playershub.search")}</span>
          <Search
            aria-hidden
            className="pointer-events-none absolute left-3.5 top-1/2 h-5 w-5 -translate-y-1/2 text-subtle-foreground"
          />
          <input
            type="search"
            value={q}
            maxLength={60}
            autoComplete="off"
            enterKeyHint="search"
            onChange={(e) => setQ(e.target.value)}
            placeholder={t("playershub.searchHint")}
            data-testid="hub-search"
            className={cn(fieldVariants(), "pl-11")}
          />
        </label>
        <div className="flex min-w-0 items-center gap-2">
          <PillSelect
            label={t("playershub.filters.competition")}
            text={chosen ? competitionLabel(chosen) : t("playershub.filters.competition")}
            value={chosen ? String(chosen.id) : ""}
            on={chosen !== undefined}
            options={listed.first.map(option)}
            groups={listed.regions.map((g) => ({
              label: tc(`competitions.directory.region.${g.region}`),
              options: g.items.map(option),
            }))}
            onChange={(v) => {
              setNationality(null);
              onSearch({ c: Number(v) });
            }}
            disabled={options.length === 0 || searching}
            testId="hub-competition"
          />
          <FilterSheet
            testId="hub"
            active={[team, position, nationality].filter(Boolean).length}
            onReset={() => {
              setPosition(null);
              setNationality(null);
              onSearch({ c: chosen?.id });
            }}
            className="ml-auto h-11"
          >
            <div className="space-y-4">{more(true)}</div>
          </FilterSheet>
          <div className="hidden min-w-0 flex-wrap items-center gap-2 lg:flex">{more(false)}</div>
        </div>
      </div>
      {searching ? (
        <Found term={term} filters={filters} />
      ) : comps.isError ? (
        <Card>
          <ErrorState error={comps.error} onRetry={() => void comps.refetch()} />
        </Card>
      ) : chosen ? (
        <Season
          key={chosen.id}
          competitionId={chosen.id}
          filters={{ ...filters, team: team?.id ?? null }}
        />
      ) : (
        <SkeletonCards count={3} />
      )}
    </div>
  );
}

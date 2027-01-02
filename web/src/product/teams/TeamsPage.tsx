/**
 * «Equipos» (plan maestro unificado, UX-157; decision D-03): the destination the unified bar names, made only of pieces
 * that exist - a search of clubs and national teams (GET /teams?q), the teams the reader follows (favourites), the leagues most readers
 * look for, each opening onto its teams (UX-511: one tap, not three), the national sides and every league by region and country
 * (AP-E01: country → league → teams → profile; no click of this page leads to Partidos). It is the door to the profiles (maquetas
 * 11-13). Shown only while FBI_PROFILES is on.
 */
import { useDebounced } from "@/lib/useDebounced";
import { SECTION_TITLE } from "@/product/shared/pageTitle";
import { useMemo, useState, type ReactNode } from "react";
import { useQueries, useQuery } from "@tanstack/react-query";
import { Link, useNavigate, useSearch } from "@tanstack/react-router";
import { ChevronRight, Search } from "lucide-react";
import { fieldVariants } from "@/components/ui/field";
import { CountryFlag, TeamLogo, TeamName } from "@/components/football/Logos";
import { live } from "@/lib/api/v1/queries";
import type { CompetitionSummary, NationRef } from "@/lib/api/v1/types";
import { useAuth, usePmReaderSwitches, useUxFixSwitches } from "@/lib/auth/AuthProvider";
import { intlTag, t } from "@/lib/i18n";
import { useCountryAliases } from "@/lib/i18n/useCountryAliases";
import { cn } from "@/lib/utils";
import { formatKickoff } from "@/lib/time";
import {
  Card,
  EmptyState,
  ErrorState,
  LoadingBlock,
  PageTitle,
  SkeletonCards,
} from "@/product/shared/States";
import { REGIONS, regionOf, type Region } from "@/product/competitions/region";
import { t as tc } from "@/product/competitions/text";
import { plain } from "@/product/matches/country";
import { isMain, placeOf } from "@/product/matches/order";
import { LeagueRow } from "./CompetitionTeams";
import { countryName, isNation, teamLabel } from "./model";
import { parseTeamsSearch } from "./teamsSearch";
import { PlayersHub } from "@/product/players/PlayersHub";
import { t as th } from "@/product/players/hubText";

export interface CountryGroup {
  country: string;
  label: string;
  /** ISO code of the country (from its competitions), for the region. */
  code: string | null;
  competitions: CompetitionSummary[];
}

/**
 * The countries by region (AP-E02: «todo el fútbol, por región y país»), in the order
 * the directory of competitions uses (Sudamérica first, where PrediGol starts). A region with no country is left out; a country the region list does not know goes
 * to «Otras» (never guessed).
 */
export function byRegion(
  groups: readonly CountryGroup[],
): { region: Region; countries: CountryGroup[] }[] {
  const by = new Map<Region, CountryGroup[]>();
  for (const g of groups) {
    const r = regionOf(g.country, g.code);
    by.set(r, [...(by.get(r) ?? []), g]);
  }
  return REGIONS.filter((r) => by.has(r)).map((region) => ({ region, countries: by.get(region)! }));
}

/** The national sides offered as a shortcut of the search (the provider's own English names; the page writes them in the reader's language). */
export const NATION_SHORTCUTS = [
  "Colombia",
  "Brazil",
  "Spain",
  "Germany",
  "Netherlands",
  "South Africa",
  "Argentina",
  "England",
] as const;

/** «Torneos internacionales» holds no country (its one group is «World»): its row counts leagues only. */
export function countsCountries(region: Region): boolean {
  return region !== "internacional";
}

/** Sheet E01: six national sides in three columns; «Ver todas las selecciones» opens the rest of the shortcuts. */
export const NATIONS_SHOWN = 6;

/**
 * The national side a shortcut stands for among the ones that came: the team of that country (the provider's English name) named after it,
 * in the reader's language or in the provider's, never a club that merely contains the word. None when there is no answer yet or no such side.
 */
export function nationOf(results: readonly NationRef[], english: string): NationRef | null {
  const want = plain(english);
  return results.find((r) => isNation(r) && plain(r.country ?? "") === want) ?? null;
}

/**
 * The leagues whose teams most readers look for: the ones he follows, in his order, and the owner's first list (`matches/order.ts`), the same
 * that opens Partidos. The rest are under their region.
 */
export function firstLeagues(
  list: readonly CompetitionSummary[],
  mine: readonly number[],
): CompetitionSummary[] {
  const leagues = list.filter((c) => c.is_tracked && c.type === "league");
  const own = mine
    .map((id) => leagues.find((c) => c.id === id))
    .filter((c): c is CompetitionSummary => c !== undefined);
  const main = leagues
    .filter((c) => isMain(c) && !mine.includes(c.id))
    .sort((a, b) => placeOf(a) - placeOf(b));
  return [...own, ...main];
}

/**
 * The leagues by country, the reader's own country (Colombia) first, then alphabetical. A country's cups are left out while it has a
 * league: their teams are the league's, and «12 ligas» counted them (UX-511).
 */
export function byCountry(list: readonly CompetitionSummary[]): CountryGroup[] {
  const by = new Map<string, CompetitionSummary[]>();
  for (const c of list) {
    if (!c.is_tracked) continue;
    const k = c.country ?? "World";
    by.set(k, [...(by.get(k) ?? []), c]);
  }
  for (const [country, found] of by) {
    const leagues = found.filter((c) => c.type === "league");
    if (leagues.length > 0) by.set(country, leagues);
  }
  return [...by.entries()]
    .map(([country, competitions]) => ({
      country,
      label: countryName(country) ?? country,
      competitions,
    }))
    .sort((a, b) =>
      a.country === "Colombia"
        ? -1
        : b.country === "Colombia"
          ? 1
          : a.label.localeCompare(b.label, intlTag()),
    )
    .map(({ country, label, competitions }) => ({
      country,
      label,
      code: competitions.find((c) => c.country_code)?.country_code ?? null,
      competitions: competitions.sort(
        (a, b) => (a.tier ?? 9) - (b.tier ?? 9) || a.name.localeCompare(b.name),
      ),
    }));
}

const ROW = "flex min-h-12 items-center gap-3 px-4 py-2.5 hover:bg-elevated";
/** What «Tus equipos» takes, with its strip of cards, without any and while nobody knows: nothing under it moves when the answer comes (UX-656). */
const MINE_TALL = "h-39";
/** The seven leagues of the owner's first list, each with its country: what the list takes for whoever follows none of another. */
const LEAGUES_TALL = "h-[22.8rem]";

/**
 * «Equipos» and, with FBI_PLAYERS_HUB on, «Jugadores» beside it (lámina J01; decision of the owner of 18-dic: a tab in the same
 * section, the bar does not grow). Off, the page is exactly the one it was.
 */
export function TeamsPage() {
  const { playersHub } = useUxFixSwitches();
  const open = useAuth().user?.profiles === true;
  // read here, not in the route: the route tree sits in the first visit's JS (UX-139)
  const search = parseTeamsSearch(useSearch({ strict: false }) as Record<string, unknown>);
  const navigate = useNavigate();
  if (!playersHub || !open) return <TeamsDirectory />;
  const tab = search.tab === "players" ? "players" : "teams";
  const header = (
    <>
      <PageTitle title={th("playershub.title")} />
      <HubTabs
        value={tab}
        onChange={(v) =>
          void navigate({
            to: ".",
            search: (v === "players" ? { tab: "players" } : {}) as never,
            replace: true,
          })
        }
      />
    </>
  );
  if (tab === "teams") return <TeamsDirectory header={header} />;
  return (
    <div className="mx-auto flex w-full max-w-6xl flex-col gap-5" data-testid="teams-page">
      {header}
      <PlayersHub
        search={search}
        onSearch={(next) =>
          void navigate({ to: ".", search: { tab: "players", ...next } as never, replace: true })
        }
      />
    </div>
  );
}

const TABS = ["teams", "players"] as const;

/** «Equipos | Jugadores», as underlined text across the page (láminas E01 and J01), like the tabs of a club and of a player. */
function HubTabs({
  value,
  onChange,
}: {
  value: (typeof TABS)[number];
  onChange: (v: (typeof TABS)[number]) => void;
}) {
  return (
    <div
      role="tablist"
      aria-label={th("playershub.tabs.label")}
      data-testid="teams-tabs"
      className="-mx-4 flex border-b border-border px-4 sm:mx-0 sm:gap-1 sm:px-0"
    >
      {TABS.map((v) => {
        const selected = v === value;
        return (
          <button
            key={v}
            type="button"
            role="tab"
            aria-selected={selected}
            tabIndex={selected ? 0 : -1}
            data-testid={`teams-tabs-${v}`}
            onClick={() => onChange(v)}
            onKeyDown={(e) => {
              if (e.key !== "ArrowRight" && e.key !== "ArrowLeft") return;
              e.preventDefault();
              onChange(v === "teams" ? "players" : "teams");
            }}
            className={cn(
              "relative flex min-h-11 shrink-0 cursor-pointer items-center whitespace-nowrap px-3 text-sm font-medium transition-colors focus-visible:outline-none focus-visible:ring-1 focus-visible:ring-inset focus-visible:ring-ring",
              selected ? "text-foreground" : "text-muted-foreground hover:text-foreground",
            )}
          >
            {th(`playershub.tabs.${v}`)}
            {selected ? (
              <span
                aria-hidden
                className="absolute inset-x-2 bottom-0 h-0.5 rounded-full bg-primary"
              />
            ) : null}
          </button>
        );
      })}
    </div>
  );
}

function TeamsDirectory({ header }: { header?: ReactNode }) {
  const auth = useAuth();
  const open = auth.user?.profiles === true;
  const reader = auth.user?.role === "USER";
  // plan PM, PM-09-04: with the competition's page on, a competition leads to it; off, to its matches as before
  const { competitionPage } = usePmReaderSwitches();
  const [q, setQ] = useState("");
  const [allNations, setAllNations] = useState(false);
  const term = useDebounced(q.trim());
  const favorites = useQuery({ ...live.favorites, enabled: open && reader });
  const found = useQuery({ ...live.teamSearch(term), enabled: open && term.length >= 2 });
  // AP-B02: «España» also asks for «Spain»; one list, the national team first
  const { aliases, merge } = useCountryAliases(term, open && term.length >= 2);
  const aliased = useQueries({
    queries: aliases.map((a) => ({ ...live.teamSearch(a), enabled: open })),
  });
  const teamsFound = merge(
    found.data?.data ?? [],
    aliased.map((a) => a.data?.data ?? []),
    aliases,
  );
  // «Selecciones»: the shield and the profile of all of them in one answer, not in eight searches (UX-630)
  const nations = useQuery({ ...live.nations(NATION_SHORTCUTS), enabled: open });
  const comps = useQuery({ ...live.competitions, enabled: open });
  const groups = useMemo(() => byCountry(comps.data?.data ?? []), [comps.data]);
  const regions = useMemo(() => byRegion(groups), [groups]);
  // «Tus equipos» say when each plays next: Inicio's own answer (GET /today), nothing new is asked.
  const today = useQuery({ ...live.today, enabled: open && reader });
  const nextOf = (teamId: number) =>
    today.data?.data?.following?.next?.find((n) => n.home.id === teamId || n.away.id === teamId) ??
    null;
  if (!open)
    return (
      <Card className="p-4">
        <EmptyState page title={t("profiles.closed")} />
      </Card>
    );
  const own = favorites.data && !favorites.data.suggested ? favorites.data : null;
  const mine = own?.teams ?? [];
  const first = firstLeagues(comps.data?.data ?? [], own?.leagues.map((l) => l.id) ?? []);
  return (
    <div className="mx-auto flex w-full max-w-3xl flex-col gap-5" data-testid="teams-page">
      {header ?? (
        <PageTitle title={t("profiles.teams.title")} subtitle={t("profiles.teams.subtitle")} />
      )}
      <label className="relative block">
        <span className="sr-only">{t("profiles.teams.search")}</span>
        <Search
          aria-hidden
          className="pointer-events-none absolute left-3.5 top-1/2 h-5 w-5 -translate-y-1/2 text-subtle-foreground"
        />
        <input
          type="search"
          value={q}
          onChange={(e) => setQ(e.target.value)}
          placeholder={t("profiles.teams.searchHint")}
          data-testid="teams-search"
          className={cn(fieldVariants(), "pl-11")}
        />
      </label>
      {term.length >= 2 ? (
        <section aria-label={t("profiles.teams.results")}>
          {found.isPending || (teamsFound.length === 0 && aliased.some((a) => a.isPending)) ? (
            <SkeletonCards count={1} />
          ) : found.isError && teamsFound.length === 0 ? (
            <Card>
              <ErrorState error={found.error} onRetry={() => void found.refetch()} />
            </Card>
          ) : teamsFound.length === 0 ? (
            <p className="text-sm text-muted-foreground" data-testid="teams-none">
              {t("profiles.teams.none", { q: term })}
            </p>
          ) : (
            <ul
              className="card-surface divide-y divide-border rounded-card"
              data-testid="teams-results"
            >
              {teamsFound.slice(0, 20).map((team) => (
                <li key={team.id}>
                  <Link
                    to={isNation(team) ? "/nations/$teamId" : "/teams/$teamId"}
                    params={{ teamId: String(team.id) }}
                    className={ROW}
                  >
                    <TeamName
                      name={teamLabel(team)}
                      logo={team.logo_url}
                      size={22}
                      className="min-w-0 flex-1 font-semibold"
                    />
                    <span className="shrink-0 text-caption text-muted-foreground">
                      {countryName(team.country)}
                    </span>
                    <ChevronRight aria-hidden className="h-4 w-4 shrink-0 text-subtle-foreground" />
                  </Link>
                </li>
              ))}
            </ul>
          )}
        </section>
      ) : null}
      <section aria-labelledby="teams-mine" className="space-y-2">
        {/* as tall with «Editar favoritos» as without it: it comes with the teams, and pushed the page down (UX-656) */}
        <div className="flex min-h-11 items-center justify-between gap-3">
          {/* lámina E01: «Tus equipos» a quiet line like every section's title, no star */}
          <h2 id="teams-mine" className={SECTION_TITLE}>
            {t("profiles.teams.mine")}
          </h2>
          {mine.length > 0 ? (
            <Link
              to="/profile/$section"
              params={{ section: "football" }}
              data-testid="teams-edit-favorites"
              className="inline-flex min-h-11 items-center text-sm font-medium text-primary hover:underline focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
            >
              {t("profiles.teams.editFavorites")}
            </Link>
          ) : null}
        </div>
        {reader && favorites.isPending ? (
          <LoadingBlock className={cn(MINE_TALL, "rounded-card")} />
        ) : reader && favorites.isError ? (
          <Card>
            <ErrorState error={favorites.error} onRetry={() => void favorites.refetch()} />
          </Card>
        ) : mine.length === 0 ? (
          <Card className={cn(MINE_TALL, "flex flex-col items-start justify-center px-4")}>
            <p className="text-sm text-muted-foreground">{t("profiles.teams.mineNone")}</p>
            <Link
              to="/profile/$section"
              params={{ section: "football" }}
              className="tap-y relative mt-2 inline-block text-sm font-semibold text-primary hover:underline"
            >
              {t("profiles.teams.choose")}
            </Link>
          </Card>
        ) : (
          // Sheet E01: a strip of cards of one width, to scroll sideways, never a wall of them.
          <ul
            className="relative scroll-strip flex snap-x gap-2 overflow-x-auto pb-1"
            data-testid="teams-mine-list"
          >
            {mine.map((team) => {
              const next = nextOf(team.id);
              const rival = next ? (next.home.id === team.id ? next.away : next.home) : null;
              return (
                <li key={team.id} className="w-37 shrink-0 snap-start">
                  <Link
                    to="/teams/$teamId"
                    params={{ teamId: String(team.id) }}
                    data-testid="teams-mine-card"
                    className="card-surface flex h-38 flex-col items-start gap-2 rounded-card p-3 text-left hover:bg-elevated"
                  >
                    <TeamLogo src={team.logo_url} name={team.name} size={44} />
                    <span className="line-clamp-2 max-w-full break-words text-sm font-semibold leading-tight max-[339px]:text-xs">
                      {team.name}
                    </span>
                    <span
                      className="line-clamp-2 text-caption text-muted-foreground"
                      data-testid="teams-next"
                    >
                      {next && rival
                        ? t("profiles.teams.next", {
                            when: formatKickoff(next.kickoff_at),
                            rival: rival.name,
                          })
                        : t("profiles.teams.nextNone")}
                    </span>
                  </Link>
                </li>
              );
            })}
          </ul>
        )}
      </section>
      {comps.isError ? null : (
        <section aria-labelledby="teams-leagues" className="space-y-2">
          <h2 id="teams-leagues" className={SECTION_TITLE}>
            {t("profiles.teams.byLeague")}
          </h2>
          {/* and not before it is known which he follows: his go first, and the list was drawn twice */}
          {comps.isPending || (reader && favorites.isPending) ? (
            <LoadingBlock className={cn(LEAGUES_TALL, "rounded-card")} />
          ) : (
            <ul
              className="card-surface divide-y divide-border overflow-hidden rounded-card"
              data-testid="teams-first-leagues"
            >
              {first.map((c) => (
                <LeagueRow
                  key={c.id}
                  competition={c}
                  competitionPage={competitionPage}
                  country={countryName(c.country) ?? c.country}
                />
              ))}
            </ul>
          )}
        </section>
      )}
      <section aria-labelledby="teams-nations" className="space-y-2" data-testid="teams-nations">
        <h2 id="teams-nations" className={SECTION_TITLE}>
          {t("profiles.teams.nations")}
        </h2>
        <ul
          className="grid grid-cols-3 gap-2 max-[319px]:grid-cols-2"
          data-testid="teams-nations-grid"
        >
          {NATION_SHORTCUTS.map((en, i) => {
            if (!allNations && i >= NATIONS_SHOWN) return null;
            const label = countryName(en) ?? en;
            const team = nationOf(nations.data?.data ?? [], en);
            // «Netherlands» is whole in a third of a 360 px phone (UX-427)
            const card =
              "card-surface flex h-full min-h-[5.5rem] flex-col items-center justify-center gap-1.5 rounded-card px-2 py-3 text-center hover:bg-elevated";
            return (
              <li key={en} className="min-w-0">
                {team ? (
                  <Link
                    to="/nations/$teamId"
                    params={{ teamId: String(team.id) }}
                    data-testid="teams-nation"
                    className={card}
                  >
                    <TeamLogo src={team.logo_url} name={label} size={44} />
                    <span className="line-clamp-2 max-w-full break-words text-sm font-semibold leading-tight max-[339px]:text-xs">
                      {label}
                    </span>
                  </Link>
                ) : (
                  <button
                    type="button"
                    onClick={() => setQ(label)}
                    data-testid="teams-nation"
                    className={cn(card, "w-full")}
                  >
                    <TeamLogo src={null} name={label} size={44} />
                    <span className="line-clamp-2 max-w-full break-words text-sm font-semibold leading-tight max-[339px]:text-xs">
                      {label}
                    </span>
                  </button>
                )}
              </li>
            );
          })}
        </ul>
        <button
          type="button"
          onClick={() => setAllNations((v) => !v)}
          aria-expanded={allNations}
          data-testid="teams-nations-toggle"
          className="inline-flex min-h-9 items-center gap-1 rounded-md text-sm font-medium text-primary hover:underline focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring pointer-coarse:min-h-11"
        >
          {allNations ? t("profiles.teams.nationsFewer") : t("profiles.teams.nationsAll")}
          <ChevronRight
            aria-hidden
            className={cn("h-3.5 w-3.5 transition-transform", allNations && "-rotate-90")}
          />
        </button>
      </section>
      <section aria-labelledby="teams-comps" className="space-y-2">
        <h2 id="teams-comps" className={SECTION_TITLE}>
          {t("profiles.teams.competitions")}
        </h2>
        {comps.isPending ? (
          <SkeletonCards count={2} />
        ) : comps.isError ? (
          <Card>
            <ErrorState error={comps.error} onRetry={() => void comps.refetch()} />
          </Card>
        ) : (
          <div className="space-y-2" data-testid="teams-competitions">
            {regions.map(({ region, countries }) => (
              <details
                key={region}
                className="group/r card-surface rounded-card"
                data-testid="teams-region"
                data-region={region}
              >
                <summary className="flex min-h-12 cursor-pointer list-none items-center gap-3 px-4 py-2.5 [&::-webkit-details-marker]:hidden">
                  <span className="min-w-0 flex-1">
                    <span className="block text-sm font-semibold">
                      {tc(`competitions.directory.region.${region}`)}
                    </span>
                    <span className="numeric block text-caption text-subtle-foreground">
                      {!countsCountries(region) ? null : (
                        <>
                          {t("profiles.teams.countriesCount", { count: countries.length })}
                          {" · "}
                        </>
                      )}
                      {t("profiles.teams.leaguesCount", {
                        count: countries.reduce((n, g) => n + g.competitions.length, 0),
                      })}
                    </span>
                  </span>
                  <ChevronRight
                    aria-hidden
                    className="h-4 w-4 shrink-0 text-subtle-foreground transition-transform group-open/r:rotate-90"
                  />
                </summary>
                <div className="divide-y divide-border border-t border-border">
                  {countries.map((g) => (
                    <details key={g.country} className="group/c">
                      <summary className="flex min-h-12 cursor-pointer list-none items-center gap-3 px-4 py-2.5 [&::-webkit-details-marker]:hidden">
                        <CountryFlag
                          src={g.competitions.find((c) => c.flag_url)?.flag_url}
                          name={g.country}
                          height={13}
                        />
                        <span className="min-w-0 flex-1 text-sm font-semibold">{g.label}</span>
                        <span className="numeric text-caption text-subtle-foreground">
                          {t("profiles.teams.leaguesCount", { count: g.competitions.length })}
                        </span>
                        <ChevronRight
                          aria-hidden
                          className="h-4 w-4 shrink-0 text-subtle-foreground transition-transform group-open/c:rotate-90"
                        />
                      </summary>
                      <ul className="pb-2">
                        {g.competitions.map((c) => (
                          <LeagueRow key={c.id} competition={c} competitionPage={competitionPage} />
                        ))}
                      </ul>
                    </details>
                  ))}
                </div>
              </details>
            ))}
          </div>
        )}
      </section>
    </div>
  );
}

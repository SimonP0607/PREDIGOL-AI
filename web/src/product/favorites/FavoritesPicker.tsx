/**
 * Choosing the leagues, teams, players and markets a reader follows (plan UX, A13 and 3.1; section 20): the welcome's
 * «Tu fútbol» and the profile's own card. A phone first, for 133 followed leagues and thousands of teams (production,
 * 26-oct-2026):
 *
 *   - the reader's choice on top, as chips that remove with a tap, with the counts against the limits;
 *   - one search for a league, a team or a player (two letters or more for the first two, three for a player; without
 *     accents or case - the API's own folding): the leagues are matched here by name or country, the teams and the players
 *     by the API;
 *   - the markets they read most, five toggles (the API's list), never what they stake on them;
 *   - without a search, the leagues by country, each country folded under a 44 px row that says how many it has and how
 *     many are chosen (Colombia open first; the international ones last).
 *
 * Every target 44 px; the limits show before the reader reaches them and, at a limit, nothing more is added. A keyboard
 * reaches everything: the toggles are buttons (Space or Enter) that say their state (aria-pressed), a country opens with
 * Enter, and the search says what it found.
 */
import { createContext, useContext, useEffect, useId, useState, type ReactNode } from "react";
import { useQueries, useQuery } from "@tanstack/react-query";
import { Check, ChevronDown, Loader2, Plus, Search, X } from "lucide-react";
import { CompetitionLogo, CountryFlag, TeamLogo } from "@/components/football/Logos";
import { live } from "@/lib/api/v1/queries";
import type { BookmakerBadge, PlayerBadge } from "@/lib/api/v1/types_favorites";
import type { CompetitionBadge, TeamBadge } from "@/lib/api/v1/types_product";
import { useNoPrices } from "@/lib/auth/AuthProvider";
import { t } from "@/lib/i18n";
import { useCountryAliases } from "@/lib/i18n/useCountryAliases";
import { buttonVariants } from "@/components/ui/button";
import { fieldVariants } from "@/components/ui/field";
import { cn } from "@/lib/utils";
import { countryLabel } from "@/product/matches/country";
import { marketName } from "@/product/shared/markets";
import { ErrorState } from "@/product/shared/States";
import {
  MARKETS,
  byCountry,
  chosenIn,
  full,
  hasLeague,
  hasMarket,
  hasPlayer,
  hasTeam,
  leaguesLike,
  playerDetail,
  playerSearchable,
  searchable,
  MAX_BOOKS,
  toggleBook,
  toggleCatalog,
  toggleLeague,
  toggleMarket,
  togglePlayer,
  toggleTeam,
  type Choice,
  type Limits,
} from "./model";
import { catalogKeyName } from "./catalogName";
import { t as tb } from "./myBooksText";

/**
 * The level of the picker's sections: under a page's title (the welcome, the profile) they are its h2; in a dialog, whose title is
 * an h2, its h3. A screen reader's list of headings never skips one.
 */
const Level = createContext<"h2" | "h3">("h2");

function SectionTitle({
  id,
  className,
  children,
}: {
  id?: string;
  className?: string;
  children: ReactNode;
}) {
  const Heading = useContext(Level);
  return (
    <Heading id={id} className={cn("text-title", className)}>
      {children}
    </Heading>
  );
}

function useDebounced<T>(value: T, ms: number): T {
  const [settled, setSettled] = useState(value);
  useEffect(() => {
    const id = setTimeout(() => setSettled(value), ms);
    return () => clearTimeout(id);
  }, [value, ms]);
  return settled;
}

/** The leagues a search lists at most (a country's name matches all of its leagues). */
const LEAGUE_RESULTS = 30;

/** The system's chip («Noche de partido», sheet 3) at the height a finger needs: a pill on surface 2, green when it is on. */
const TOGGLE =
  "inline-flex min-h-11 max-w-full items-center gap-2 rounded-full border px-3.5 py-1.5 text-sm font-semibold transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring disabled:cursor-not-allowed disabled:opacity-45";
const CHOSEN = "border-primary/40 bg-primary-soft text-foreground";

function Toggle({
  on,
  disabled,
  onClick,
  testId,
  describedBy,
  children,
}: {
  on: boolean;
  disabled: boolean;
  onClick: () => void;
  testId: string;
  describedBy?: string | undefined;
  children: ReactNode;
}) {
  return (
    <button
      type="button"
      aria-pressed={on}
      aria-describedby={describedBy}
      disabled={disabled}
      onClick={onClick}
      data-testid={testId}
      className={cn(
        TOGGLE,
        on
          ? "border-primary/40 bg-primary-soft text-primary"
          : "border-transparent bg-elevated text-foreground-soft hover:text-foreground",
      )}
    >
      {on ? (
        <Check aria-hidden className="h-4 w-4 shrink-0" />
      ) : (
        <Plus aria-hidden className="h-4 w-4 shrink-0 text-muted-foreground" />
      )}
      {children}
    </button>
  );
}

/** `withCountry`: in a search, where the four «Premier League» would be one and the same; under the name, as a player's club is. */
function LeagueName({
  league,
  withCountry = false,
}: {
  league: CompetitionBadge;
  withCountry?: boolean;
}) {
  const country = withCountry ? countryLabel(league.country, null) : null;
  return (
    <>
      <span aria-hidden className="contents">
        <CompetitionLogo src={league.logo_url} name={league.name} size={18} />
      </span>
      <NameAndDetail name={league.name} detail={country} />
    </>
  );
}

function TeamName({ team }: { team: TeamBadge }) {
  return (
    <>
      <span aria-hidden className="contents">
        <TeamLogo src={team.logo_url} name={team.name} size={18} />
      </span>
      <span className="min-w-0 truncate">{team.name}</span>
    </>
  );
}

function PlayerName({ player }: { player: PlayerBadge }) {
  return <NameAndDetail name={player.name} detail={playerDetail(player)} />;
}

/** A name, and under it what tells it from another of the same name. */
function NameAndDetail({ name, detail }: { name: string; detail: string | null }) {
  return (
    <span className="flex min-w-0 flex-col items-start text-left leading-tight">
      <span className="max-w-full truncate">{name}</span>
      {detail ? (
        <span className="max-w-full truncate text-caption font-normal text-muted-foreground">
          {detail}
        </span>
      ) : null}
    </span>
  );
}

interface Props {
  choice: Choice;
  limits: Limits;
  onChange: (next: Choice) => void;
}

/** Within two of a limit: the point where the counts are worth saying (AP-B04). */
export function nearLimit(choice: Choice, limits: Limits): boolean {
  const near = (count: number, max: number) => max > 0 && count >= max - 2;
  return (
    near(choice.leagues.length, limits.leagues) ||
    near(choice.teams.length, limits.teams) ||
    near(choice.players.length, limits.players) ||
    near(choice.markets.length, limits.markets)
  );
}

/** The reader's choice: chips that remove with a tap, the counts against the limits. */
function Chosen({ choice, limits, onChange }: Props) {
  const noPrices = useNoPrices();
  const noneYet = choice.leagues.length + choice.teams.length === 0;
  const any =
    choice.leagues.length + choice.players.length + choice.markets.length + choice.catalog.length >
    0;
  const at = full(choice, limits);
  return (
    <section aria-labelledby="fav-chosen" data-testid="fav-chosen">
      <div className="flex flex-wrap items-baseline justify-between gap-x-3 gap-y-1">
        <SectionTitle id="fav-chosen">{t("onboarding.picker.chosen")}</SectionTitle>
        {/* The counts say so only when a limit is near (AP-B04): 2 of 10 is noise, 8 of 10 is a warning. */}
        {nearLimit(choice, limits) ? (
          <p className="numeric text-caption text-muted-foreground" data-testid="fav-counts">
            {t("onboarding.picker.countLeagues", {
              count: choice.leagues.length,
              max: limits.leagues,
            })}
            {" · "}
            {t("onboarding.picker.countTeams", { count: choice.teams.length, max: limits.teams })}
            {" · "}
            {t("onboarding.picker.countPlayers", {
              count: choice.players.length,
              max: limits.players,
            })}
            {" · "}
            {t("onboarding.picker.countMarkets", {
              count: choice.markets.length,
              max: limits.markets,
            })}
          </p>
        ) : null}
      </div>
      {noneYet ? (
        <p className="mt-2 text-sm text-muted-foreground">{t("onboarding.picker.noneChosen")}</p>
      ) : null}
      {any ? (
        <ul className="mt-2 flex flex-wrap gap-2">
          {choice.leagues.map((l) => (
            <li key={`l${l.id}`} className="max-w-full">
              <button
                type="button"
                aria-label={t("onboarding.picker.remove", { name: l.name })}
                onClick={() => onChange(toggleLeague(choice, l, limits))}
                data-testid="fav-chip"
                data-kind="league"
                data-id={l.id}
                className={cn(TOGGLE, CHOSEN)}
              >
                <LeagueName league={l} />
                <X aria-hidden className="h-4 w-4 shrink-0 text-muted-foreground" />
              </button>
            </li>
          ))}
          {choice.players.map((p) => (
            <li key={`p${p.id}`} className="max-w-full">
              <button
                type="button"
                aria-label={t("onboarding.picker.remove", { name: p.name })}
                onClick={() => onChange(togglePlayer(choice, p, limits))}
                data-testid="fav-chip"
                data-kind="player"
                data-id={p.id}
                className={cn(TOGGLE, CHOSEN)}
              >
                <span className="min-w-0 truncate">{p.name}</span>
                <X aria-hidden className="h-4 w-4 shrink-0 text-muted-foreground" />
              </button>
            </li>
          ))}
          {choice.catalog.map((k) => (
            <li key={`c${k}`} className="max-w-full">
              <button
                type="button"
                aria-label={t("onboarding.picker.remove", { name: catalogKeyName(k) })}
                onClick={() => onChange(toggleCatalog(choice, k, limits))}
                data-testid="fav-chip"
                data-kind="catalog"
                data-id={k}
                className={cn(TOGGLE, CHOSEN)}
              >
                <span className="min-w-0 truncate">{catalogKeyName(k)}</span>
                <X aria-hidden className="h-4 w-4 shrink-0 text-muted-foreground" />
              </button>
            </li>
          ))}
          {(noPrices ? [] : choice.markets).map((m) => (
            <li key={`m${m}`} className="max-w-full">
              <button
                type="button"
                aria-label={t("onboarding.picker.remove", { name: marketName(m) })}
                onClick={() => onChange(toggleMarket(choice, m, limits))}
                data-testid="fav-chip"
                data-kind="market"
                data-id={m}
                className={cn(TOGGLE, CHOSEN)}
              >
                <span className="min-w-0 truncate">{marketName(m)}</span>
                <X aria-hidden className="h-4 w-4 shrink-0 text-muted-foreground" />
              </button>
            </li>
          ))}
        </ul>
      ) : null}
      {choice.teams.length > 0 ? (
        // the teams as the sheet draws them (A09): a tile with the crest, its name and the tick; a tap takes it away
        <ul
          className="mt-2 grid grid-cols-3 gap-2 sm:grid-cols-4 lg:grid-cols-6"
          data-testid="fav-teams"
        >
          {choice.teams.map((tm) => (
            <li key={`t${tm.id}`} className="min-w-0">
              <button
                type="button"
                aria-label={t("onboarding.picker.remove", { name: tm.name })}
                onClick={() => onChange(toggleTeam(choice, tm, limits))}
                data-testid="fav-chip"
                data-kind="team"
                data-id={tm.id}
                className="welcome-pop relative flex h-full min-h-[5.5rem] w-full flex-col items-center gap-2 rounded-control border border-primary bg-primary/[0.06] px-1.5 pb-3 pt-3.5 text-center text-xs font-semibold leading-tight transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
              >
                <span
                  aria-hidden
                  className="absolute right-2 top-2 flex h-5 w-5 items-center justify-center rounded-full bg-primary text-primary-foreground"
                >
                  <Check className="h-3.5 w-3.5" />
                </span>
                <span aria-hidden className="contents">
                  <TeamLogo src={tm.logo_url} name={tm.name} size={36} />
                </span>
                <span className="line-clamp-2 max-w-full break-words">{tm.name}</span>
              </button>
            </li>
          ))}
        </ul>
      ) : null}
      {at.leagues ? (
        <p className="mt-2 text-caption text-warning" data-testid="fav-full-leagues">
          {t("onboarding.picker.fullLeagues", { max: limits.leagues })}
        </p>
      ) : null}
      {at.teams ? (
        <p className="mt-1 text-caption text-warning" data-testid="fav-full-teams">
          {t("onboarding.picker.fullTeams", { max: limits.teams })}
        </p>
      ) : null}
      {at.players ? (
        <p className="mt-1 text-caption text-warning" data-testid="fav-full-players">
          {t("onboarding.picker.fullPlayers", { max: limits.players })}
        </p>
      ) : null}
    </section>
  );
}

/** The markets the reader reads most: five toggles. A market is followed for what it is, never for what is staked on it. */
function MarketToggles({ choice, limits, onChange }: Props) {
  const atLimit = full(choice, limits).markets;
  return (
    <section aria-labelledby="fav-markets" data-testid="fav-markets">
      <SectionTitle id="fav-markets">{t("onboarding.picker.markets")}</SectionTitle>
      <p className="mt-0.5 text-caption text-muted-foreground">
        {t("onboarding.picker.marketsHelp")}
      </p>
      <ul className="mt-2 flex flex-wrap gap-2">
        {MARKETS.map((m) => {
          const on = hasMarket(choice, m);
          return (
            <li key={m} className="max-w-full">
              <Toggle
                on={on}
                disabled={!on && atLimit}
                onClick={() => onChange(toggleMarket(choice, m, limits))}
                testId="fav-market"
              >
                <span className="min-w-0 truncate">{marketName(m)}</span>
              </Toggle>
            </li>
          );
        })}
      </ul>
    </section>
  );
}

/**
 * «Mis casas» (BE-132, lámina U09): the houses with a price in the last 30 days, by name, as toggles, and the kept ones that no
 * longer price, marked «sin cuotas» (they stay until the reader takes them away). Up to 10. What the reader stakes is never
 * asked or kept; a price is never hidden.
 */
function BookToggles({
  choice,
  limits,
  onChange,
  options,
}: Props & { options: readonly BookmakerBadge[] }) {
  const books = choice.books ?? [];
  const max = limits.books ?? MAX_BOOKS;
  const kept = new Set(books.map((b) => b.id));
  // As lámina U09 draws them: the reader's houses first, the others after them (both by name, as the API sends them),
  // and the ones without prices in 30 days last. «First» is the choice the picker opened with, so a chip never jumps
  // while the reader toggles it.
  const [opened] = useState(() => new Set(books.map((b) => b.id)));
  const rank = (b: BookmakerBadge) => (!b.recent ? 2 : opened.has(b.id) ? 0 : 1);
  // the options, and any kept house the options do not bring (an older answer): never lost from the list
  const all = [...options, ...books.filter((b) => !options.some((o) => o.id === b.id))]
    .map((b, i) => ({ b, i }))
    .sort((x, y) => rank(x.b) - rank(y.b) || x.i - y.i)
    .map((x) => x.b);
  const stale = all.some((b) => !b.recent);
  return (
    <section aria-labelledby="fav-books" data-testid="fav-books">
      <div className="flex flex-wrap items-baseline justify-between gap-x-3 gap-y-1">
        <SectionTitle id="fav-books">{tb("mybooks.title")}</SectionTitle>
        <span className="numeric text-caption text-muted-foreground" data-testid="fav-books-count">
          {tb("mybooks.count", { n: books.length, max })}
        </span>
      </div>
      <p className="mt-0.5 text-caption text-muted-foreground">{tb("mybooks.help")}</p>
      {all.length === 0 ? (
        <p className="mt-2 text-sm text-muted-foreground">{tb("mybooks.none")}</p>
      ) : (
        <ul className="mt-2 flex flex-wrap gap-2">
          {all.map((b) => {
            const on = kept.has(b.id);
            return (
              <li key={b.id} className="max-w-full">
                <Toggle
                  on={on}
                  disabled={!on && books.length >= max}
                  onClick={() => onChange(toggleBook(choice, b, limits))}
                  testId="fav-book"
                >
                  <span className="min-w-0 truncate">
                    {b.name}
                    {b.recent ? null : (
                      <span className="text-muted-foreground"> · {tb("mybooks.stale")}</span>
                    )}
                  </span>
                </Toggle>
              </li>
            );
          })}
        </ul>
      )}
      {stale ? (
        <p className="mt-2 text-caption text-muted-foreground">{tb("mybooks.staleNote")}</p>
      ) : null}
      <p className="mt-2 text-caption text-muted-foreground">{tb("mybooks.never")}</p>
    </section>
  );
}

function LeagueToggles({
  leagues,
  choice,
  limits,
  onChange,
  withCountry = false,
}: Props & { leagues: readonly CompetitionBadge[]; withCountry?: boolean }) {
  const atLimit = full(choice, limits).leagues;
  return (
    <ul className="flex flex-wrap gap-2">
      {leagues.map((l) => {
        const on = hasLeague(choice, l.id);
        return (
          <li key={l.id} className="max-w-full">
            <Toggle
              on={on}
              disabled={!on && atLimit}
              onClick={() => onChange(toggleLeague(choice, l, limits))}
              testId="fav-league"
            >
              <LeagueName league={l} withCountry={withCountry} />
            </Toggle>
          </li>
        );
      })}
    </ul>
  );
}

/** What a search found, read once for the label's count and for the results under the field (AP-B01). */
function useFavoriteSearch(leagues: readonly CompetitionBadge[], q: string, settled: string) {
  const ready = searchable(settled);
  const found = useQuery({ ...live.favoriteOptions(settled), enabled: ready });
  // AP-B02: «España» also asks the provider for «Spain»; the answers are one list, the national team first
  const { aliases, merge } = useCountryAliases(settled, ready);
  const aliased = useQueries({
    queries: aliases.map((a) => ({ ...live.favoriteOptions(a), enabled: ready })),
  });
  const matching = searchable(q) ? leaguesLike(leagues, q, LEAGUE_RESULTS) : [];
  const teams = ready
    ? merge(
        found.data?.teams ?? [],
        aliased.map((a) => a.data?.teams ?? []),
        aliases,
      )
    : [];
  const players = ready ? (found.data?.players ?? []) : [];
  // AP-B06: a team with no match of a league we follow is found all the same, after the rest, with its note
  const idle = new Set<number>([
    ...(found.data?.idle_teams ?? []),
    ...aliased.flatMap((a) => a.data?.idle_teams ?? []),
  ]);
  const pending = !ready || found.isFetching || aliased.some((a) => a.isFetching);
  let status = "";
  if (!searchable(q)) status = "";
  else if (pending && matching.length === 0) status = t("onboarding.picker.searching");
  else if (matching.length + teams.length + players.length === 0)
    status = t("onboarding.picker.noneFound");
  else
    status = [
      t("onboarding.picker.foundLeagues", { count: matching.length }),
      pending
        ? t("onboarding.picker.searching")
        : t("onboarding.picker.found", { count: teams.length }),
      ...(playerSearchable(settled) && !pending
        ? [t("onboarding.picker.foundPlayers", { count: players.length })]
        : []),
    ].join(" · ");
  return { ready, found, matching, teams, players, idle, pending, status };
}

type Search = ReturnType<typeof useFavoriteSearch>;

/** What a search found: the leagues (here, by name or country) and the teams (the API's), right under the field. */
function Results({ search, choice, limits, onChange }: Props & { search: Search }) {
  const { ready, found, matching, teams, players, idle } = search;
  const at = full(choice, limits);
  return (
    <div className="space-y-4" data-testid="fav-results">
      {matching.length > 0 ? (
        <section aria-label={t("onboarding.picker.leagues")} data-testid="fav-league-results">
          <SectionTitle className="mb-1.5">{t("onboarding.picker.leagues")}</SectionTitle>
          <LeagueToggles
            withCountry
            leagues={matching}
            choice={choice}
            limits={limits}
            onChange={onChange}
          />
        </section>
      ) : null}
      {ready && found.isError ? (
        <ErrorState error={found.error} onRetry={() => void found.refetch()} />
      ) : null}
      {teams.length > 0 ? (
        <section aria-label={t("onboarding.picker.teams")} data-testid="fav-team-results">
          <SectionTitle className="mb-1.5">{t("onboarding.picker.teams")}</SectionTitle>
          <ul className="flex flex-wrap gap-2">
            {teams.map((tm) => {
              const on = hasTeam(choice, tm.id);
              const noteId = `fav-team-note-${tm.id}`;
              const quiet = idle.has(tm.id);
              return (
                <li key={tm.id} className="max-w-full">
                  <Toggle
                    on={on}
                    disabled={!on && at.teams}
                    onClick={() => onChange(toggleTeam(choice, tm, limits))}
                    testId="fav-team"
                    describedBy={quiet ? noteId : undefined}
                  >
                    <TeamName team={tm} />
                  </Toggle>
                  {quiet ? (
                    <p
                      id={noteId}
                      className="mt-0.5 px-3 text-caption text-muted-foreground"
                      data-testid="fav-team-idle"
                    >
                      {t("onboarding.picker.idleTeam")}
                    </p>
                  ) : null}
                </li>
              );
            })}
          </ul>
        </section>
      ) : null}
      {players.length > 0 ? (
        <section aria-label={t("onboarding.picker.players")} data-testid="fav-player-results">
          <SectionTitle className="mb-1.5">{t("onboarding.picker.players")}</SectionTitle>
          <ul className="flex flex-wrap gap-2">
            {players.map((p) => {
              const on = hasPlayer(choice, p.id);
              return (
                <li key={p.id} className="max-w-full">
                  <Toggle
                    on={on}
                    disabled={!on && at.players}
                    onClick={() => onChange(togglePlayer(choice, p, limits))}
                    testId="fav-player"
                  >
                    <PlayerName player={p} />
                  </Toggle>
                </li>
              );
            })}
          </ul>
        </section>
      ) : null}
    </div>
  );
}

/**
 * Without a search: the leagues by country, each folded under its row (Colombia open), and how to find a team. At first only
 * Colombia and the countries the reader already follows; the rest, on request - fifty rows made the welcome a page nobody ended
 * (UX-515). A country that is listed stays, whatever is chosen in it.
 */
function Browse({
  leagues,
  choice,
  limits,
  onChange,
}: Props & { leagues: readonly CompetitionBadge[] }) {
  const groups = byCountry(leagues);
  const [all, setAll] = useState(false);
  const [first] = useState(
    () =>
      new Set(
        groups
          .filter((g) => g.country === "Colombia" || chosenIn(choice, g.leagues) > 0)
          .map((g) => g.country),
      ),
  );
  // two or three more are shown with the rest: a button for them would take as much room
  const few = groups.length - first.size <= 3;
  const shown = all || few ? groups : groups.filter((g) => first.has(g.country));
  const rest = groups.length - shown.length;
  return (
    <section aria-labelledby="fav-browse" data-testid="fav-leagues">
      <SectionTitle id="fav-browse">{t("onboarding.picker.byCountry")}</SectionTitle>
      <div className="card-surface mt-2 divide-y divide-border overflow-hidden rounded-card">
        {shown.map((group) => {
          const name = group.label ?? t("onboarding.picker.international");
          const picked = chosenIn(choice, group.leagues);
          return (
            <details
              key={group.country ?? "-"}
              open={group.country === "Colombia"}
              className="group"
              data-testid="fav-country"
              data-country={group.country ?? ""}
            >
              <summary className="flex min-h-11 cursor-pointer list-none items-center gap-2 px-3 py-2 text-sm focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-inset focus-visible:ring-ring [&::-webkit-details-marker]:hidden">
                {group.country ? (
                  <span aria-hidden className="contents">
                    <CountryFlag
                      src={group.leagues[0]?.flag_url}
                      name={group.country}
                      height={12}
                    />
                  </span>
                ) : null}
                <span className="min-w-0 flex-1 truncate font-medium">{name}</span>
                <span className="shrink-0 text-caption text-muted-foreground">
                  {t("onboarding.picker.groupCount", { count: group.leagues.length })}
                  {picked > 0 ? ` · ${t("onboarding.picker.groupChosen", { count: picked })}` : ""}
                </span>
                <ChevronDown
                  aria-hidden
                  className="h-4 w-4 shrink-0 text-muted-foreground transition-transform group-open:rotate-180"
                />
              </summary>
              <div className="px-3 pb-3 pt-1">
                <LeagueToggles
                  leagues={group.leagues}
                  choice={choice}
                  limits={limits}
                  onChange={onChange}
                />
              </div>
            </details>
          );
        })}
      </div>
      {rest > 0 ? (
        <button
          type="button"
          onClick={() => setAll(true)}
          data-testid="fav-countries-more"
          className={cn(buttonVariants({ variant: "secondary", block: true }), "mt-2")}
        >
          {t("onboarding.picker.moreCountries", { count: rest })}
        </button>
      ) : null}
      <p className="mt-2 text-xs text-muted-foreground">{t("onboarding.picker.teamsHint")}</p>
    </section>
  );
}

/** `inDialog`: under a dialog's title instead of a page's (see `Level`). */
export function FavoritesPicker({ inDialog = false, ...props }: Props & { inDialog?: boolean }) {
  return (
    <Level.Provider value={inDialog ? "h3" : "h2"}>
      <Picker {...props} />
    </Level.Provider>
  );
}

function Picker({ choice, limits, onChange }: Props) {
  const id = useId();
  const [text, setText] = useState("");
  const q = text.trim();
  const settled = useDebounced(q, 300);
  const noPrices = useNoPrices();
  const options = useQuery(live.favoriteOptions(""));
  const search = useFavoriteSearch(options.data?.leagues ?? [], q, settled);
  const searching = searchable(q) && options.data !== undefined;
  return (
    <div className="space-y-5" data-testid="favorites-picker">
      <Chosen choice={choice} limits={limits} onChange={onChange} />
      {/* The field and what it finds are one block (AP-B01): the first result is 12 px under the field. */}
      <div className="space-y-3">
        <div>
          <div className="flex flex-wrap items-baseline justify-between gap-x-3 gap-y-0.5">
            <label htmlFor={`${id}-q`} className="block text-title">
              {t("onboarding.picker.searchLabel")}
            </label>
            {/* the live count lives in the label's row: «Buscando…», «3 ligas · 5 equipos» */}
            <p
              role="status"
              aria-live="polite"
              className="flex min-h-5 items-center gap-1 text-caption text-muted-foreground"
              data-testid="fav-status"
            >
              {searching && search.pending ? (
                <Loader2 aria-hidden className="h-3.5 w-3.5 animate-spin" />
              ) : null}
              {searching ? search.status : ""}
            </p>
          </div>
          <div className="relative mt-1.5">
            <Search
              aria-hidden
              className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-muted-foreground"
            />
            <input
              id={`${id}-q`}
              type="search"
              inputMode="search"
              autoComplete="off"
              enterKeyHint="search"
              value={text}
              maxLength={40}
              onChange={(e) => setText(e.currentTarget.value)}
              placeholder={t("onboarding.picker.searchPlaceholder")}
              data-testid="fav-search"
              className={cn(fieldVariants(), "pl-9")}
            />
          </div>
        </div>
        {options.isPending ? (
          <p aria-busy="true" className="flex items-center gap-2 text-sm text-muted-foreground">
            <Loader2 aria-hidden className="h-4 w-4 animate-spin" />
            {t("onboarding.picker.loading")}
          </p>
        ) : options.isError ? (
          <ErrorState error={options.error} onRetry={() => void options.refetch()} />
        ) : searchable(q) ? (
          <Results search={search} choice={choice} limits={limits} onChange={onChange} />
        ) : (
          <Browse
            leagues={options.data.leagues}
            choice={choice}
            limits={limits}
            onChange={onChange}
          />
        )}
      </div>
      {/* «Mercados que lees» is a block of its own, after what the search found. In «solo fútbol» or a pause (PM-14-07) the markets
          and the houses are not offered; the ones already chosen stay in the choice and are saved with it. */}
      {noPrices ? null : <MarketToggles choice={choice} limits={limits} onChange={onChange} />}
      {choice.books !== undefined && !noPrices ? (
        <BookToggles
          choice={choice}
          limits={limits}
          onChange={onChange}
          options={options.data?.bookmakers ?? []}
        />
      ) : null}
    </div>
  );
}

/**
 * A reader's favourites on the page (plan UX, A13 and 3.1; sections 20 and 38): what the picker holds while the reader
 * chooses, pure so a test fixes it. Up to `max` leagues, teams, players and markets (the API's limits: 10, 20, 20 and 7),
 * in the order the reader chose them; at the limit nothing more is added - the picker says so before the reader reaches
 * it, and the API refuses rather than trims. Never a betting profile: only what the reader follows (the markets they read,
 * not what they stake on them).
 */
import type { CompetitionBadge, TeamBadge } from "@/lib/api/v1/types_product";
import type { BookmakerBadge, FavoritesView, PlayerBadge } from "@/lib/api/v1/types_favorites";
import type { Suggestion } from "@/lib/api/v1/types_personal";
import type { FollowedMarketKey } from "@/lib/api/v1/types_records";
import { fold, holds } from "@/lib/fold";
import { intlTag } from "@/lib/i18n";
import { countryLabel } from "@/product/matches/country";
import { positionLabel } from "@/product/shared/position";
import { ofWomen, womenSide } from "@/lib/i18n/feminine";

export { fold };

export interface Choice {
  leagues: CompetitionBadge[];
  teams: TeamBadge[];
  players: PlayerBadge[];
  markets: FollowedMarketKey[];
  /** Markets of a match's catalogue, by the catalogue's own key (CUOTAS, BE-025): apart from the five classic `markets`. */
  catalog: string[];
  /** «Mis casas» (BE-132): only while FBI_MY_BOOKS is on and the profile edits them (`withBooks`); left out of every other save. */
  books?: BookmakerBadge[];
}

export interface Limits {
  leagues: number;
  teams: number;
  players: number;
  markets: number;
  catalog: number;
  /** «Mis casas»: 10 (`max_bookmakers`). */
  books?: number;
}

/** The API's own limits (fbi/customer/favorites.py) while its answer is not here yet. */
export const DEFAULT_LIMITS: Limits = {
  leagues: 10,
  teams: 20,
  players: 20,
  markets: 7,
  catalog: 10,
};

/**
 * The markets a reader can follow, in the order the product lists them (fbi.customer.favorites.FOLLOWABLE_ALL): the five
 * classic ones and the two families, any corners line and any cards line (AP-B05).
 */
export const MARKETS: readonly FollowedMarketKey[] = [
  "1X2",
  "OU",
  "BTTS",
  "AH",
  "DC",
  "CORNERS",
  "CARDS",
];

/** A market key the reader can follow, or null (a market PrediGol lists but the API does not offer to follow). */
export function followableMarket(key: string): FollowedMarketKey | null {
  return (MARKETS as readonly string[]).includes(key) ? (key as FollowedMarketKey) : null;
}

export function choiceOf(view: FavoritesView): Choice {
  return {
    leagues: [...view.leagues],
    teams: [...view.teams],
    players: [...(view.players ?? [])],
    markets: [...(view.markets ?? [])],
    catalog: [...(view.catalog_markets ?? [])],
  };
}

/**
 * What the reader had chosen, for `changes`: the suggested leagues and teams were never theirs (saving them counts as
 * adding them), their players and markets always were.
 */
export function beforeOf(view: FavoritesView): Choice {
  const choice = choiceOf(view);
  return view.suggested ? { ...choice, leagues: [], teams: [] } : choice;
}

export function limitsOf(view: FavoritesView | undefined): Limits {
  return view
    ? {
        leagues: view.max_leagues,
        teams: view.max_teams,
        players: view.max_players ?? DEFAULT_LIMITS.players,
        markets: view.max_markets ?? DEFAULT_LIMITS.markets,
        catalog: view.max_catalog_markets ?? DEFAULT_LIMITS.catalog,
        ...(view.max_bookmakers !== undefined ? { books: view.max_bookmakers } : {}),
      }
    : DEFAULT_LIMITS;
}

/** The API's limit of «Mis casas» while its answer is not here yet. */
export const MAX_BOOKS = 10;

/** The profile edits the reader's houses too (FBI_MY_BOOKS on): the choice carries them, in the order kept. */
export function withBooks(choice: Choice, view: FavoritesView): Choice {
  return { ...choice, books: [...(view.bookmakers ?? [])] };
}

/** Adds the house (at the end) or takes it away; at the limit nothing is added. */
export function toggleBook(choice: Choice, book: BookmakerBadge, limits: Limits): Choice {
  const books = choice.books ?? [];
  const max = limits.books ?? MAX_BOOKS;
  if (books.some((b) => b.id === book.id))
    return { ...choice, books: books.filter((b) => b.id !== book.id) };
  return { ...choice, books: books.length >= max ? [...books] : [...books, book] };
}

function toggle<T extends { id: number }>(list: readonly T[], item: T, max: number): T[] {
  if (list.some((x) => x.id === item.id)) return list.filter((x) => x.id !== item.id);
  if (list.length >= max) return [...list];
  return [...list, item];
}

/** Adds the league (at the end: the reader's order) or takes it away; at the limit nothing is added. */
export function toggleLeague(choice: Choice, league: CompetitionBadge, limits: Limits): Choice {
  return { ...choice, leagues: toggle(choice.leagues, league, limits.leagues) };
}

export function toggleTeam(choice: Choice, team: TeamBadge, limits: Limits): Choice {
  return { ...choice, teams: toggle(choice.teams, team, limits.teams) };
}

export function hasLeague(choice: Choice, id: number): boolean {
  return choice.leagues.some((l) => l.id === id);
}

export function hasTeam(choice: Choice, id: number): boolean {
  return choice.teams.some((tm) => tm.id === id);
}

export function togglePlayer(choice: Choice, player: PlayerBadge, limits: Limits): Choice {
  return { ...choice, players: toggle(choice.players, player, limits.players) };
}

export function hasPlayer(choice: Choice, id: number): boolean {
  return choice.players.some((p) => p.id === id);
}

/** «Centrocampista · Millonarios», to tell two players of one name apart: the provider writes the position «M» or «Midfielder». */
export function playerDetail(player: PlayerBadge): string {
  return [
    player.position ? ofWomen(positionLabel(player.position), womenSide(player.team)) : null,
    player.team,
  ]
    .filter(Boolean)
    .join(" · ");
}

/** Adds the market (at the end: the reader's order) or takes it away; at the limit nothing is added. */
export function toggleMarket(choice: Choice, market: FollowedMarketKey, limits: Limits): Choice {
  if (choice.markets.includes(market))
    return { ...choice, markets: choice.markets.filter((m) => m !== market) };
  if (choice.markets.length >= limits.markets) return { ...choice, markets: [...choice.markets] };
  return { ...choice, markets: [...choice.markets, market] };
}

export function hasMarket(choice: Choice, market: FollowedMarketKey): boolean {
  return choice.markets.includes(market);
}

/** Adds the catalogue market (at the end: the reader's order) or takes it away; at the limit nothing is added. */
export function toggleCatalog(choice: Choice, key: string, limits: Limits): Choice {
  if (choice.catalog.includes(key))
    return { ...choice, catalog: choice.catalog.filter((k) => k !== key) };
  if (choice.catalog.length >= limits.catalog) return { ...choice, catalog: [...choice.catalog] };
  return { ...choice, catalog: [...choice.catalog, key] };
}

export function hasCatalog(choice: Choice, key: string): boolean {
  return choice.catalog.includes(key);
}

/** The reader's followed catalogue markets first, in their order; the rest as they came. Stable; only the order changes. */
export function followedFirst<V extends { key: string }>(
  views: readonly V[],
  followed: readonly string[],
): V[] {
  if (followed.length === 0) return [...views];
  const rank = new Map(followed.map((k, i) => [k, i]));
  return [...views].sort(
    (a, b) => (rank.get(a.key) ?? followed.length) - (rank.get(b.key) ?? followed.length),
  );
}

export function full(
  choice: Choice,
  limits: Limits,
): { leagues: boolean; teams: boolean; players: boolean; markets: boolean; catalog: boolean } {
  return {
    leagues: choice.leagues.length >= limits.leagues,
    teams: choice.teams.length >= limits.teams,
    players: choice.players.length >= limits.players,
    markets: choice.markets.length >= limits.markets,
    catalog: choice.catalog.length >= limits.catalog,
  };
}

/**
 * The reader's favourites with a suggestion accepted (plan UX, B2): what they see now - the suggested ones while they chose
 * none, so nothing disappears - and it at the end. At the limit nothing is added (the API offers none then).
 */
export function withSuggestion(view: FavoritesView, s: Suggestion): Choice {
  const choice = choiceOf(view);
  const limits = limitsOf(view);
  return s.kind === "league"
    ? toggleLeague(
        choice,
        { id: s.id, name: s.name, country: null, logo_url: null, flag_url: null },
        limits,
      )
    : toggleTeam(choice, { id: s.id, name: s.name, logo_url: null }, limits);
}

/** What the API is sent: ids in the reader's order (the players and the markets too: nothing the reader follows is left out). */
export function bodyOf(choice: Choice): {
  leagues: number[];
  teams: number[];
  players: number[];
  markets: FollowedMarketKey[];
  catalog_markets: string[];
  bookmakers?: number[];
} {
  return {
    leagues: choice.leagues.map((l) => l.id),
    teams: choice.teams.map((tm) => tm.id),
    players: choice.players.map((p) => p.id),
    markets: [...choice.markets],
    catalog_markets: [...choice.catalog],
    // left out unless the profile edited them: every other save keeps the reader's houses as they are (BE-132)
    ...(choice.books ? { bookmakers: choice.books.map((b) => b.id) } : {}),
  };
}

/**
 * What is sent when only a player or a market changes (the star in a line-up, the follow of a market): the reader's
 * leagues and teams as they are - and none while the ones they see are the suggested (they were never theirs: saving
 * them would make them the reader's by a tap on a player).
 */
export function extrasBody(view: FavoritesView, next: Choice): ReturnType<typeof bodyOf> {
  const body = bodyOf(next);
  return view.suggested ? { ...body, leagues: [], teams: [] } : body;
}

export type Change =
  | { kind: "team" | "competition" | "player"; id: number }
  | { kind: "market"; market: FollowedMarketKey };

/**
 * What a save added and removed, for the product's analytics (favorite_added / favorite_removed - the catalog calls a
 * league a «competition»; a market is named by its key, it has no id). `before` is what the reader had chosen; the
 * suggested ones were never theirs, so saving them counts as adding them.
 */
export function changes(
  before: Choice | null,
  after: Choice,
): { added: Change[]; removed: Change[] } {
  const was: Choice = before ?? {
    leagues: [],
    teams: [],
    players: [],
    markets: [],
    catalog: [],
  };
  const ids = (xs: readonly { id: number }[]) => new Set(xs.map((x) => x.id));
  /** What `to` holds that `from` does not. */
  const newer = (from: Choice, to: Choice): Change[] => {
    const [leagues, teams, players] = [ids(from.leagues), ids(from.teams), ids(from.players)];
    return [
      ...to.leagues
        .filter((l) => !leagues.has(l.id))
        .map((l) => ({ kind: "competition" as const, id: l.id })),
      ...to.teams
        .filter((tm) => !teams.has(tm.id))
        .map((tm) => ({ kind: "team" as const, id: tm.id })),
      ...to.players
        .filter((p) => !players.has(p.id))
        .map((p) => ({ kind: "player" as const, id: p.id })),
      ...to.markets
        .filter((m) => !from.markets.includes(m))
        .map((market) => ({ kind: "market" as const, market })),
    ];
  };
  return { added: newer(was, after), removed: newer(after, was) };
}

export interface CountryGroup {
  /** As the league carries it («Saudi-Arabia»): what tells one group from another. */
  country: string | null;
  /** As the reader calls it («Arabia Saudí»); null for the international ones. */
  label: string | null;
  leagues: CompetitionBadge[];
}

/**
 * The leagues PrediGol follows, by country - the reader's own country first (Colombia, the suggestions' country), then
 * the rest by name in the reader's language, international competitions (no country, or «World») last; inside a group, by name.
 */
export function byCountry(
  leagues: readonly CompetitionBadge[],
  first = "Colombia",
): CountryGroup[] {
  const groups = new Map<string | null, CompetitionBadge[]>();
  for (const l of leagues) {
    const key = l.country && l.country !== "World" ? l.country : null;
    groups.set(key, [...(groups.get(key) ?? []), l]);
  }
  const rank = (c: string | null) => (c === first ? 0 : c === null ? 2 : 1);
  return [...groups.entries()]
    .map(([country, ls]) => ({
      country,
      label: countryLabel(country, null),
      leagues: [...ls].sort((x, y) => x.name.localeCompare(y.name)),
    }))
    .sort(
      (a, b) =>
        rank(a.country) - rank(b.country) ||
        (a.label ?? "").localeCompare(b.label ?? "", intlTag()),
    );
}

/** Two letters or more (after trimming): the API searches teams only then. */
export function searchable(q: string): boolean {
  return fold(q.trim()).length >= 2;
}

/** Three letters or more (after trimming): the API searches players only then. */
export function playerSearchable(q: string): boolean {
  return fold(q.trim()).length >= 3;
}

/** A league the search names: its name or its country - as the reader calls it («España») or as it is stored («Spain») -, without accents or case. */
export function leagueMatches(league: CompetitionBadge, q: string): boolean {
  if (!q.trim()) return false;
  return holds(
    `${league.name} ${league.country ?? ""} ${countryLabel(league.country, null) ?? ""}`,
    q,
  );
}

/**
 * What a search finds among the leagues, up to `most`: the ones called just so, then the ones whose name starts so, the ones that
 * hold it, and last the ones of a country called so. «copa del rey» starts with Spain's, not with Saudi Arabia's.
 */
export function leaguesLike(
  leagues: readonly CompetitionBadge[],
  q: string,
  most: number,
): CompetitionBadge[] {
  const typed = fold(q.trim());
  const far = (l: CompetitionBadge) => {
    const name = fold(l.name);
    return name === typed ? 0 : name.startsWith(typed) ? 1 : holds(name, typed) ? 2 : 3;
  };
  return leagues
    .filter((l) => leagueMatches(l, q))
    .map((l) => ({ l, far: far(l) }))
    .sort((a, b) => a.far - b.far)
    .slice(0, most)
    .map((x) => x.l);
}

/** How many of a group's leagues the reader chose. */
export function chosenIn(choice: Choice, leagues: readonly CompetitionBadge[]): number {
  return leagues.filter((l) => hasLeague(choice, l.id)).length;
}

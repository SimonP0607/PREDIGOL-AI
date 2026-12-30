/**
 * The readers' global search (plan maestro unificado, UX-153; maqueta 14), pure: what a hit is called, where it leads, how
 * the hits are grouped, and the recent searches kept on this device only (never sent anywhere).
 *
 * AP-B07: the readers' search reads `GET /search/v2` (C-10: teams, national teams, players, competitions and matches, with
 * accents, words and typos understood) and falls back to `GET /search` (the same three groups as before) if v2 does not
 * answer. Coaches, referees and stadiums are in the contract, but no page of the reader's opens one: they are not drawn.
 */
import { t } from "@/lib/i18n";
import type { SearchHit } from "@/lib/api/v1/types";
import type { SearchV2 } from "@/lib/api/v1/types_search";
import { carries } from "@/lib/sideMarks";
import {
  clubSide,
  countryFromEnglish,
  domesticName,
  nationName,
  tournamentName,
} from "@/product/matches/country";

export type SearchGroup = SearchHit["type"] | "national_team" | "player";

/** An entry of the answer, whichever search it came from. */
export interface Entry {
  type: SearchGroup;
  id: number;
  label: string;
  sublabel: string;
}

/** The maqueta's order: who first (clubs, then national teams, then players), then where they play, then the matches. */
export const GROUP_ORDER: readonly SearchGroup[] = [
  "team",
  "national_team",
  "player",
  "competition",
  "fixture",
];

/** At least two characters, as the API asks; at most 60. */
export const MIN_QUERY = 2;
export const MAX_QUERY = 60;

export function cleanQuery(raw: string): string {
  return raw.replace(/\s+/g, " ").trim().slice(0, MAX_QUERY);
}

export function groupHits<H extends { type: SearchGroup }>(
  hits: readonly H[],
  /** The group that leads when what was typed is exactly its name («España» is the national team, not a club). */
  lead?: SearchGroup,
): { group: SearchGroup; hits: H[] }[] {
  const order = lead ? [lead, ...GROUP_ORDER.filter((g) => g !== lead)] : GROUP_ORDER;
  return order
    .map((group) => ({ group, hits: hits.filter((h) => h.type === group) }))
    .filter((g) => g.hits.length > 0);
}

/** What a reader follows. */
export interface Followed {
  teams: readonly { id: number }[];
  leagues: readonly { id: number; name: string; country: string | null }[];
  players: readonly { id: number; name: string; team: string | null }[];
}

/** Whether every word typed begins a word of a name, as the search itself asks. */
function begins(name: string, typed: string): boolean {
  const words = (text: string) =>
    plainName(text)
      .split(/[^a-z0-9]+/)
      .filter(Boolean);
  const [has, asked] = [words(name), words(typed)];
  return asked.length > 0 && asked.every((w) => has.some((x) => x.startsWith(w)));
}

/** Whether a row still answers what is typed now: every word of it begins a word of its name. */
export function saysTyped(hit: Entry, typed: string): boolean {
  return begins(hitTitle(hit), typed);
}

/**
 * The hits with the competitions and players the reader follows that answer to it and did not come (UX-571): eight fit in a group, and
 * «liga» begins the name of more than that, so La Liga was not among them. A team is not added: what is followed does not say whether it
 * is a club's or a country's.
 */
export function withMine(
  hits: readonly Entry[],
  mine: Followed | undefined,
  typed: string,
): Entry[] {
  if (!mine) return [...hits];
  const own: Entry[] = [
    ...mine.leagues.map((l): Entry => ({
      type: "competition",
      id: l.id,
      label: l.name,
      sublabel: l.country ?? "",
    })),
    ...mine.players.map((p): Entry => ({
      type: "player",
      id: p.id,
      label: p.name,
      sublabel: p.team ?? "",
    })),
  ];
  const came = (o: Entry) => hits.some((h) => h.type === o.type && h.id === o.id);
  return [...hits, ...own.filter((o) => !came(o) && begins(hitTitle(o), typed))];
}

/** What they follow goes first in its group (UX-571): «nacional» is five clubs, and for who follows Atlético Nacional it is that one. */
export function mineFirst<H extends { type: SearchGroup; id: number }>(
  groups: readonly { group: SearchGroup; hits: H[] }[],
  mine: Followed | undefined,
): { group: SearchGroup; hits: H[] }[] {
  if (!mine) return [...groups];
  const of: Partial<Record<SearchGroup, ReadonlySet<number>>> = {
    team: new Set(mine.teams.map((x) => x.id)),
    national_team: new Set(mine.teams.map((x) => x.id)),
    competition: new Set(mine.leagues.map((x) => x.id)),
    player: new Set(mine.players.map((x) => x.id)),
  };
  return groups.map(({ group, hits }) => {
    const own = (h: H) => of[group]?.has(h.id) ?? false;
    return { group, hits: [...hits.filter(own), ...hits.filter((h) => !own(h))] };
  });
}

/** Whether the national teams lead: the first entry is the country itself (see `entriesOfV2`). */
export function leadOf(hits: readonly { type: SearchGroup }[]): SearchGroup | undefined {
  return hits[0]?.type === "national_team" ? "national_team" : undefined;
}

/** A name without accents, case or extra spaces, to compare what was typed with what matched. */
function plainName(text: string): string {
  return text
    .normalize("NFD")
    .replace(/[\u0300-\u036f]/g, "")
    .toLowerCase()
    .replace(/\s+/g, " ")
    .trim();
}

/** What of the profiles the reader has open: a club's, a national team's and a player's (FBI_PROFILES), a competition's page. */
export interface Opened {
  profiles: boolean;
  competitionPage?: boolean;
}

/**
 * Of the competitions found by a word inside one of their names, first the ones the reader sees it in: «betplay» is in the full names of
 * five of Colombia's, and only one is called so here (UX-571). The ones whose name begins with what was typed stay where they came.
 */
function seenFirst(
  hits: SearchV2["groups"]["competitions"]["items"],
  typed: string,
): SearchV2["groups"]["competitions"]["items"] {
  const inside = hits.findIndex((h) => h.match === "palabras" || h.match === "trigramas");
  if (inside < 0 || !typed) return hits;
  const seen = (h: (typeof hits)[number]) =>
    plainName(hitTitle({ type: "competition", label: h.label, sublabel: h.sublabel })).includes(
      typed,
    );
  const rest = hits.slice(inside);
  return [...hits.slice(0, inside), ...rest.filter(seen), ...rest.filter((h) => !seen(h))];
}

/**
 * The entries of a v2 answer, in the maqueta's order. A player is listed only with the profiles open (it has no other page to
 * lead to); coaches, referees, stadiums and news are not listed. A match carries its kick-off in the form the list always read.
 */
export function entriesOfV2(answer: SearchV2, opened: Opened): Entry[] {
  const g = answer.groups;
  const of = (type: SearchGroup, hits: SearchV2["groups"]["teams"]["items"]): Entry[] =>
    hits.map((h) => ({ type, id: h.id, label: h.label, sublabel: h.sublabel }));
  // C-10 1.1: a national team whose Spanish (or English) name is exactly what was typed is the country itself («España» is
  // Spain, not «Real Espana»), and leads the list; the rest keep the maqueta's order
  const typed = plainName(answer.normalized || answer.query);
  const itself = g.national_teams.items.filter(
    (h) => h.alias_type === "localized" && typed.length > 0 && plainName(h.matched ?? "") === typed,
  );
  const others = g.national_teams.items.filter((h) => !itself.includes(h));
  return [
    ...of("national_team", itself),
    ...of("team", g.teams.items),
    ...of("national_team", others),
    ...(opened.profiles ? of("player", g.players.items) : []),
    ...of("competition", seenFirst(g.competitions.items, typed)),
    ...g.fixtures.items.map((f): Entry => ({
      type: "fixture",
      id: f.id,
      label: f.label,
      sublabel: f.kickoff_at.replace("T", " ").slice(0, 16) + " UTC",
    })),
  ];
}

/**
 * An answer with the sides of a second one, asked for as they are stored: who writes «arsenal femenino» asks for «arsenal w» too (UX-549).
 * Only the ones that carry the mark, and the matches they play: that second answer brings the men's side as well. The answer to what was
 * typed goes after them.
 */
export function withSides(own: SearchV2, marked: SearchV2 | undefined, side: string): SearchV2 {
  const sides = (marked?.groups.teams.items ?? []).filter((h) =>
    carries(h.matched ?? h.label, side),
  );
  if (!marked || sides.length === 0) return own;
  const ids = new Set(sides.map((h) => h.id));
  const played = marked.groups.fixtures.items.filter(
    (f) => ids.has(f.home_team_id ?? 0) || ids.has(f.away_team_id ?? 0),
  );
  const first = <T extends { id: number }>(mine: readonly T[], rest: readonly T[]): T[] => {
    const seen = new Set(mine.map((x) => x.id));
    return [...mine, ...rest.filter((x) => !seen.has(x.id))];
  };
  const { teams, fixtures } = own.groups;
  return {
    ...own,
    groups: {
      ...own.groups,
      teams: { ...teams, items: first(sides, teams.items) },
      fixtures: { ...fixtures, items: first(played, fixtures.items) },
    },
  };
}

/** «¿Quisiste decir…?»: the close names of an answer with no hits, at most three. */
export function suggestionsOfV2(answer: SearchV2 | undefined): string[] {
  return (answer?.did_you_mean.items ?? []).map((s) => s.text).slice(0, 3);
}

/**
 * The kick-off of a match hit: the API writes it as "YYYY-MM-DD HH:MM UTC"; read as an instant, so the reader sees it in
 * their own zone and language. Anything else: null (the row then shows no time rather than a wrong one).
 */
export function hitKickoff(sublabel: string): string | null {
  const m = /^(\d{4}-\d{2}-\d{2}) (\d{2}:\d{2}) UTC$/.exec(sublabel.trim());
  return m ? `${m[1]}T${m[2]}:00Z` : null;
}

/**
 * A hit's name as the row says it (UX-354): a match with the dash of the whole web («Arsenal – Chelsea»), a national side and a
 * tournament in the reader's language, also in the recent searches the device keeps from before.
 */
export function hitTitle(hit: Pick<Entry, "type" | "label"> & { sublabel?: string }): string {
  if (hit.type === "fixture") return hit.label.replace(" v ", " – ");
  if (hit.type === "national_team") return nationName(hit.label) ?? hit.label;
  if (hit.type === "team") return clubSide(hit.label) ?? hit.label;
  if (hit.type !== "competition") return hit.label;
  return domesticName(hit.label, hit.sublabel) ?? tournamentName(hit.label) ?? hit.label;
}

/**
 * What goes under it: a player's team, and the country of a club or a competition in the reader's language, «Internacional» for the
 * world's. Nothing when it repeats the name («Noruega»).
 */
export function hitPlace(hit: Pick<Entry, "type" | "label" | "sublabel">): string {
  if (hit.type === "player") return hit.sublabel;
  const place =
    hit.sublabel === "World"
      ? t("live.filters.world")
      : (countryFromEnglish(hit.sublabel) ?? hit.sublabel);
  return place === hitTitle(hit) ? "" : place;
}

/**
 * Where a hit leads a reader. With the profiles open (FBI_PROFILES, UX-154) a team opens its profile; without them, its
 * matches. A competition opens its day.
 */
export type HitLink =
  | { to: "/matches/$fixtureId"; params: { fixtureId: string } }
  | { to: "/teams/$teamId"; params: { teamId: string } }
  | { to: "/nations/$teamId"; params: { teamId: string } }
  | { to: "/players/$playerId"; params: { playerId: string } }
  | { to: "/competitions/$competitionId"; params: { competitionId: string } }
  | { to: "/matches"; search: { q?: string; competition?: number } };

export function hitLink(
  hit: Pick<Entry, "type" | "id" | "label">,
  profiles = false,
  competitionPage = false,
): HitLink {
  const id = String(hit.id);
  if (hit.type === "fixture") return { to: "/matches/$fixtureId", params: { fixtureId: id } };
  if (hit.type === "team" && profiles) return { to: "/teams/$teamId", params: { teamId: id } };
  if (hit.type === "national_team" && profiles)
    return { to: "/nations/$teamId", params: { teamId: id } };
  if (hit.type === "player" && profiles)
    return { to: "/players/$playerId", params: { playerId: id } };
  if (hit.type === "competition")
    return competitionPage
      ? { to: "/competitions/$competitionId", params: { competitionId: id } }
      : { to: "/matches", search: { competition: hit.id } };
  return { to: "/matches", search: { q: hit.label.slice(0, MAX_QUERY) } };
}

// ---- recent searches: on this device only -----------------------------------------------------------------------

export const RECENT_KEY = "predigol.search.recent";
export const MAX_RECENT = 6;

export type RecentHit = Entry;

type Store = Pick<Storage, "getItem" | "setItem" | "removeItem">;

function isRecent(v: unknown): v is RecentHit {
  if (!v || typeof v !== "object") return false;
  const r = v as Record<string, unknown>;
  return (
    typeof r["type"] === "string" &&
    (GROUP_ORDER as readonly string[]).includes(r["type"]) &&
    typeof r["id"] === "number" &&
    Number.isInteger(r["id"]) &&
    typeof r["label"] === "string" &&
    typeof r["sublabel"] === "string"
  );
}

/** What this device remembers; a missing, blocked or damaged store is an empty list, never an error. */
export function readRecent(store: Store | null | undefined): RecentHit[] {
  try {
    const raw = store?.getItem(RECENT_KEY);
    if (!raw) return [];
    const list: unknown = JSON.parse(raw);
    return Array.isArray(list) ? list.filter(isRecent).slice(0, MAX_RECENT) : [];
  } catch {
    return [];
  }
}

/** The hit first, without repeating it, at most six. */
export function pushRecent(list: readonly RecentHit[], hit: RecentHit): RecentHit[] {
  const one: RecentHit = { type: hit.type, id: hit.id, label: hit.label, sublabel: hit.sublabel };
  return [one, ...list.filter((r) => !(r.type === hit.type && r.id === hit.id))].slice(
    0,
    MAX_RECENT,
  );
}

export function writeRecent(store: Store | null | undefined, list: readonly RecentHit[]): void {
  try {
    if (list.length) store?.setItem(RECENT_KEY, JSON.stringify(list));
    else store?.removeItem(RECENT_KEY);
  } catch {
    // a private window or a full store: the search still works, it just forgets
  }
}

export function deviceStore(): Store | null {
  try {
    return typeof window === "undefined" ? null : window.localStorage;
  } catch {
    return null;
  }
}

/** The keys that open the search: «/» outside a field, and Ctrl/⌘ K anywhere. */
export function opensSearch(
  e: Pick<KeyboardEvent, "key" | "metaKey" | "ctrlKey" | "altKey">,
  typing: boolean,
): boolean {
  if (e.altKey) return false;
  if (e.key.toLowerCase() === "k" && (e.metaKey || e.ctrlKey)) return true;
  return e.key === "/" && !e.metaKey && !e.ctrlKey && !typing;
}

export function isTyping(target: EventTarget | null): boolean {
  if (!target || typeof (target as HTMLElement).tagName !== "string") return false;
  const el = target as HTMLElement;
  const tag = el.tagName.toLowerCase();
  return tag === "input" || tag === "textarea" || tag === "select" || el.isContentEditable === true;
}

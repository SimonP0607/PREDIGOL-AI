/**
 * Search and filters of Noticias (maqueta 10), as pure functions over the items GET /news already gives: what a search with
 * its filters leaves, the counts the filters show (each one counted with the others applied), what removing a filter would bring
 * back, and the figures of the result line. It filters, orders and counts what the API gave; it adds no news and no source.
 */
import type { NewsKind, NewsRelevance, NewsStatus } from "@/lib/api/v1/types_news";
import { type Entry, competitionOf, matchesQuery, fold, stamp } from "./front";

export type Range = "24h" | "7d" | "30d" | "all";
export type Sort = "recent" | "relevant";
/** The kinds read as the categories of the filter sheet. */
export type Category = "transfer" | "absences" | "lineup" | "coach" | "other";

export interface Find {
  query: string;
  competition: string | null;
  team: string | null;
  player: string;
  range: Range;
  categories: Category[];
  levels: NewsStatus[];
  sort: Sort;
}

export const EMPTY_FIND: Find = {
  query: "",
  competition: null,
  team: null,
  player: "",
  range: "all",
  categories: [],
  levels: [],
  sort: "recent",
};

export const RANGES: readonly Range[] = ["24h", "7d", "30d", "all"];
export const CATEGORIES: readonly Category[] = ["transfer", "absences", "lineup", "coach", "other"];
/** The levels of confirmation, and apart the warning: a contradiction is not a level. */
export const LEVELS: readonly NewsStatus[] = ["CONFIRMED", "PROBABLE", "RUMOR"];
export const WARNINGS: readonly NewsStatus[] = ["CONTRADICTORY"];

const HOURS: Record<Exclude<Range, "all">, number> = { "24h": 24, "7d": 168, "30d": 720 };

const CATEGORY_OF: Readonly<Partial<Record<NewsKind, Category>>> = {
  transfer: "transfer",
  injury: "absences",
  suspension: "absences",
  doubtful: "absences",
  lineup: "lineup",
  coach: "coach",
  news: "other",
  motivation: "other",
  weather: "other",
  travel: "other",
  schedule: "other",
  other: "other",
};

/** A kind this page does not know yet is among the others (UX-495). */
export const categoryOf = (kind: NewsKind): Category => CATEGORY_OF[kind] ?? "other";

/** The team an item is about: its own, else - when it names none - nobody (a side is not a filter). */
export const teamOf = (e: Entry): string | null => e.item.team?.name ?? null;

/** The filters in force, not counting the search words and the order. */
export function activeCount(f: Find, mine = false): number {
  return (
    (f.competition ? 1 : 0) +
    (f.team ? 1 : 0) +
    (f.player.trim() ? 1 : 0) +
    (f.range !== "all" ? 1 : 0) +
    (f.categories.length > 0 ? 1 : 0) +
    (f.levels.length > 0 ? 1 : 0) +
    (mine ? 1 : 0)
  );
}

/** Whether the reader is looking for something: words, a filter or a different order. The front shows only when not. */
export const isFinding = (f: Find, mine = false): boolean =>
  f.query.trim() !== "" || activeCount(f, mine) > 0 || f.sort !== "recent";

type Facet = "competition" | "team" | "player" | "range" | "categories" | "levels";

/** The items a search leaves; `skip` leaves one filter out, to count what it would add. */
export function findEntries(items: readonly Entry[], f: Find, now: number, skip?: Facet): Entry[] {
  const player = fold(f.player.trim());
  const out = items.filter((e) => {
    if (!matchesQuery(e, f.query)) return false;
    if (skip !== "competition" && f.competition && competitionOf(e.match) !== f.competition)
      return false;
    if (skip !== "team" && f.team && teamOf(e) !== f.team) return false;
    if (skip !== "player" && player && !fold(e.item.player ?? "").includes(player)) return false;
    if (skip !== "range" && f.range !== "all") {
      if (now - stamp(e) > HOURS[f.range] * 3_600_000) return false;
    }
    if (
      skip !== "categories" &&
      f.categories.length > 0 &&
      !f.categories.includes(categoryOf(e.item.kind))
    )
      return false;
    if (skip !== "levels" && f.levels.length > 0 && !f.levels.includes(e.item.status)) return false;
    return true;
  });
  return sortEntries(out, f.sort);
}

/** What is not known yet goes last (UX-495). */
const RELEVANCE: Readonly<Partial<Record<NewsRelevance, number>>> = { high: 0, medium: 1, low: 2 };
const STATUS_RANK: Readonly<Partial<Record<NewsStatus, number>>> = {
  CONFIRMED: 0,
  PROBABLE: 1,
  CONTRADICTORY: 2,
  RUMOR: 3,
  OUTDATED: 4,
};

export function sortEntries(entries: readonly Entry[], sort: Sort): Entry[] {
  const list = entries.slice();
  if (sort === "recent") return list.sort((a, b) => stamp(b) - stamp(a));
  return list.sort(
    (a, b) =>
      (RELEVANCE[a.item.relevance] ?? 9) - (RELEVANCE[b.item.relevance] ?? 9) ||
      (STATUS_RANK[a.item.status] ?? 9) - (STATUS_RANK[b.item.status] ?? 9) ||
      stamp(b) - stamp(a),
  );
}

/** Each value of a field with its items, the most first (ties by name). */
function tally(values: ReadonlyArray<string | null>): Array<{ name: string; count: number }> {
  const count = new Map<string, number>();
  for (const v of values) if (v) count.set(v, (count.get(v) ?? 0) + 1);
  return [...count.entries()]
    .map(([name, n]) => ({ name, count: n }))
    .sort((a, b) => b.count - a.count || a.name.localeCompare(b.name));
}

export interface Facets {
  competitions: Array<{ name: string; count: number }>;
  teams: Array<{ name: string; count: number }>;
  categories: Record<Category, number>;
  levels: Record<NewsStatus, number>;
}

/** What each facet offers, every one counted with the other filters applied (so a count says what choosing it would show). */
export function facetsOf(items: readonly Entry[], f: Find, now: number): Facets {
  const comp = findEntries(items, f, now, "competition");
  const team = findEntries(items, f, now, "team");
  const cat = findEntries(items, f, now, "categories");
  const lev = findEntries(items, f, now, "levels");
  const categories = { transfer: 0, absences: 0, lineup: 0, coach: 0, other: 0 };
  for (const e of cat) categories[categoryOf(e.item.kind)] += 1;
  const levels = { CONFIRMED: 0, PROBABLE: 0, CONTRADICTORY: 0, RUMOR: 0, OUTDATED: 0 };
  for (const e of lev) levels[e.item.status] += 1;
  return {
    competitions: tally(comp.map((e) => competitionOf(e.match))),
    teams: tally(team.map(teamOf)),
    categories,
    levels,
  };
}

/** The distinct outlets of some items. */
export function sourcesOf(entries: readonly Entry[]): number {
  const names = new Set<string>();
  for (const e of entries)
    for (const c of e.item.claims) for (const s of c.sources) names.add(s.name);
  return names.size;
}

export type Widen = { kind: "levels"; count: number } | { kind: "range"; to: Range; count: number };

const WIDER: Readonly<Record<Range, Range | null>> = {
  "24h": "7d",
  "7d": "30d",
  "30d": "all",
  all: null,
};

/** What would bring items back when there are none: every level, or the next wider range - only those that bring some. */
export function widenings(items: readonly Entry[], f: Find, now: number): Widen[] {
  const out: Widen[] = [];
  if (f.levels.length > 0) {
    const n = findEntries(items, { ...f, levels: [] }, now).length;
    if (n > 0) out.push({ kind: "levels", count: n });
  }
  const to = WIDER[f.range];
  if (to) {
    const n = findEntries(items, { ...f, range: to }, now).length;
    if (n > 0) out.push({ kind: "range", to, count: n });
  }
  return out;
}

/** The next wider range and how many items it would show, or null when it would add none. */
export function widerRange(
  items: readonly Entry[],
  f: Find,
  now: number,
): { to: Range; count: number } | null {
  const to = WIDER[f.range];
  if (!to) return null;
  const n = findEntries(items, { ...f, range: to }, now).length;
  return n > findEntries(items, f, now).length ? { to, count: n } : null;
}

export type AppliedChip =
  | { key: "competition"; value: string }
  | { key: "team"; value: string }
  | { key: "player"; value: string }
  | { key: "range"; value: Range }
  | { key: "category"; value: Category }
  | { key: "level"; value: NewsStatus };

/** The filters in force, one chip each (a category or a level once per value). */
export function appliedChips(f: Find): AppliedChip[] {
  return [
    ...(f.competition ? [{ key: "competition", value: f.competition } as const] : []),
    ...(f.team ? [{ key: "team", value: f.team } as const] : []),
    ...(f.player.trim() ? [{ key: "player", value: f.player.trim() } as const] : []),
    ...(f.range !== "all" ? [{ key: "range", value: f.range } as const] : []),
    ...f.categories.map((value) => ({ key: "category", value }) as const),
    ...f.levels.map((value) => ({ key: "level", value }) as const),
  ];
}

/** The same filters without the one a chip stands for. */
export function without(f: Find, chip: AppliedChip): Find {
  switch (chip.key) {
    case "competition":
      return { ...f, competition: null };
    case "team":
      return { ...f, team: null };
    case "player":
      return { ...f, player: "" };
    case "range":
      return { ...f, range: "all" };
    case "category":
      return { ...f, categories: f.categories.filter((c) => c !== chip.value) };
    case "level":
      return { ...f, levels: f.levels.filter((l) => l !== chip.value) };
  }
}

/** Every filter off, the words and the order kept. */
export const cleared = (f: Find): Find => ({ ...EMPTY_FIND, query: f.query, sort: f.sort });

export const toggle = <T>(list: readonly T[], v: T): T[] =>
  list.includes(v) ? list.filter((x) => x !== v) : [...list, v];

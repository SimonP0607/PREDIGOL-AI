/**
 * The layout of Noticias' front page (maqueta 08), as pure functions over the items GET /news already gives: which item is
 * the banner, the lead, which go to «Tus equipos», «Más recientes», each competition, «Bajas y sanciones» and the kinds - each
 * item in one block only -, the sections of the chip row, the search, and the figures of «De dónde sale la portada».
 * It orders and counts what the API gave; it writes no headline, no summary and no source of its own.
 */
import type { NewsKind, TodayNewsItem } from "@/lib/api/v1/types_news";
import { competitionLabel } from "@/product/matches/country";
import { initials } from "./stories";
import { headline, summary, who } from "./news";

export type Entry = TodayNewsItem;

/**
 * The competition of a match as this page names it, groups it and filters by it: with its country, because the news of England's
 * «Premier League» and of Egypt's are not one block (UX-475).
 */
export const competitionOf = (match: Entry["match"]): string =>
  competitionLabel({ name: match.competition, country: match.competition_country });

/** What somebody said (IA-555), not what happened. */
const isSaid = (e: TodayNewsItem): boolean => e.item.news_type === "statement";

/**
 * The front of maqueta 08 (UX-158), from the same feed: the lead - the newest high-relevance confirmed item, else the
 * newest -, «Última hora» (the next four by publication) and the rest; a rumour only in the rest. Pure: it orders what
 * the API gave. What somebody said is news of its own, but it does not lead and it is not «Última hora» (UX-496).
 */
export function frontOf(items: readonly TodayNewsItem[]): {
  lead: TodayNewsItem | null;
  breaking: TodayNewsItem[];
  rest: TodayNewsItem[];
} {
  if (items.length === 0) return { lead: null, breaking: [], rest: [] };
  // a rumour is never put up front (decision D-04): it stays in «Más recientes», labelled as one
  const said = items.filter((e) => e.item.status !== "RUMOR");
  const lead =
    said.find((e) => e.item.relevance === "high" && e.item.status === "CONFIRMED") ??
    said.find((e) => !isSaid(e)) ??
    said[0] ??
    null;
  const others = items.filter((e) => e !== lead);
  const when = (e: TodayNewsItem) => Date.parse(e.item.published_at ?? e.item.seen_at) || 0;
  const breaking = others
    .filter((e) => e.item.status !== "RUMOR" && !isSaid(e))
    .sort((a, b) => when(b) - when(a))
    .slice(0, 4);
  return { lead, breaking, rest: others.filter((e) => !breaking.includes(e)) };
}

/** The instant an item is dated by: its publication, else when PrediGol saw it. */
export function stamp(e: Entry): number {
  return Date.parse(e.item.published_at ?? e.item.seen_at) || 0;
}

/** Up to two letters for a team's monogram. */
export function monogram(name: string): string {
  return initials(name) || "PG";
}

/** A fixed hue (0 to 359) for a name, so the same team always has the same colour; never a claim about a real crest. */
export function hueOf(name: string): number {
  let h = 0;
  for (const ch of name) h = (h * 31 + ch.charCodeAt(0)) % 360;
  return h;
}

/** Lower case and without accents: «Atlético» matches «atletico». */
export function fold(text: string): string {
  return text.normalize("NFD").replace(/\p{M}/gu, "").toLowerCase();
}

/** Whether an item mentions the query: its teams, player, competition, headline, summary or sources. Empty query: everything. */
export function matchesQuery(e: Entry, q: string): boolean {
  const needle = fold(q.trim());
  if (!needle) return true;
  const { match, item } = e;
  const hay = [
    match.home,
    match.away,
    competitionOf(match),
    item.team?.name ?? "",
    item.player ?? "",
    who(item) ?? "",
    headline(item),
    ...item.claims.flatMap((c) => [summary(item, c), ...c.sources.map((s) => s.name)]),
  ];
  return hay.some((h) => fold(h).includes(needle));
}

export type Section =
  | { kind: "front" }
  | { kind: "breaking" }
  | { kind: "mine" }
  | { kind: "competition"; name: string };

export const sectionKey = (s: Section): string =>
  s.kind === "competition" ? `competition:${s.name}` : s.kind;

/** The competitions of the items, the ones with most items first (ties by name); at most `max`. */
export function topCompetitions(items: readonly Entry[], max = 2): string[] {
  const count = new Map<string, number>();
  for (const e of items) {
    const name = competitionOf(e.match);
    count.set(name, (count.get(name) ?? 0) + 1);
  }
  return [...count.entries()]
    .sort((a, b) => b[1] - a[1] || a[0].localeCompare(b[0]))
    .slice(0, max)
    .map(([name]) => name);
}

const ABSENCE: ReadonlySet<NewsKind> = new Set(["injury", "suspension", "doubtful"]);
const KIND_BLOCKS: readonly NewsKind[] = ["transfer", "lineup", "coach"];

export interface FrontLayout {
  banner: Entry | null;
  lead: Entry | null;
  recent: Entry[];
  competitions: Array<{ name: string; items: Entry[] }>;
  absences: Entry[];
  kinds: Array<{ kind: NewsKind; items: Entry[] }>;
}

/**
 * Cuts the items into the blocks of the front page. Newest first; an item appears in one block only (the lead and the
 * banner first, then the recent ones, the competitions, the absences and the kinds); a rumour is never the banner or the
 * lead (decision D-04) and shows in the blocks labelled as one. The blocks take what is left, so a short feed fills fewer.
 */
export function layoutOf(
  items: readonly Entry[],
  limits = { recent: 6, competition: 3, competitions: 2, absences: 5, kind: 3 },
): FrontLayout {
  const { lead } = frontOf(items);
  const used = new Set<Entry>();
  if (lead) used.add(lead);
  const newest = [...items].sort((a, b) => stamp(b) - stamp(a));
  const banner =
    newest.find((e) => e.item.status !== "RUMOR" && !isSaid(e) && !used.has(e)) ?? null;
  if (banner) used.add(banner);
  const take = (pool: readonly Entry[], n: number): Entry[] => {
    const out: Entry[] = [];
    for (const e of pool) {
      if (out.length >= n) break;
      if (used.has(e)) continue;
      out.push(e);
      used.add(e);
    }
    return out;
  };
  const recent = take(newest, limits.recent);
  const competitions = topCompetitions(
    newest.filter((e) => !used.has(e)),
    limits.competitions,
  )
    .map((name) => ({
      name,
      items: take(
        newest.filter((e) => competitionOf(e.match) === name),
        limits.competition,
      ),
    }))
    .filter((c) => c.items.length > 0);
  const absences = take(
    newest.filter((e) => ABSENCE.has(e.item.kind)),
    limits.absences,
  );
  const kinds = KIND_BLOCKS.map((kind) => ({
    kind,
    items: take(
      newest.filter((e) => e.item.kind === kind),
      limits.kind,
    ),
  })).filter((k) => k.items.length > 0);
  return { banner, lead, recent, competitions, absences, kinds };
}

/** The outlets of the items, each once. */
export function sourceNames(items: readonly Entry[]): string[] {
  return [
    ...new Set(items.flatMap((e) => e.item.claims.flatMap((c) => c.sources.map((s) => s.name)))),
  ];
}

/** How many of the outlets are the club, the league, the competition or an official source. */
export function officialSources(items: readonly Entry[]): number {
  const names = new Set<string>();
  for (const e of items)
    for (const c of e.item.claims)
      for (const s of c.sources)
        if (s.tier === "official" || s.tier === "club" || s.tier === "competition")
          names.add(s.name);
  return names.size;
}

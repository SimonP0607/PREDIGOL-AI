/**
 * The layout of Noticias (maqueta 08; UX-509), as pure functions over the items GET /news already gives: the news of each match together,
 * what opens the page, the topics of the chip row and the search. It orders and counts what the API gave; it writes no headline, no
 * summary and no source of its own.
 */
import type { NewsKind, NewsStatus, NewsTeam, TodayNewsItem } from "@/lib/api/v1/types_news";
import { competitionLabel } from "@/product/matches/country";
import { initials } from "./stories";
import {
  type NewsTopic,
  TOPICS,
  headline,
  onePerPlayer,
  standingOf,
  summary,
  topicOf,
  who,
} from "./news";

export type Entry = TodayNewsItem;

/**
 * The competition of a match as this page names it, groups it and filters by it: with its country, because the news of England's
 * «Premier League» and of Egypt's are not one block (UX-475).
 */
export const competitionOf = (match: Entry["match"]): string =>
  competitionLabel({ name: match.competition, country: match.competition_country });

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

/** What the chips of the page choose: everything, the news of football (UX-552), the reader's own, or one topic - the topics of a match's Noticias (UX-496). */
export type Section = "all" | "general" | "mine" | NewsTopic;

const ABSENCE: ReadonlySet<NewsKind> = new Set(["injury", "suspension", "doubtful"]);
const VERIFIED: ReadonlySet<NewsStatus> = new Set(["CONFIRMED", "PROBABLE"]);

/** Who is missing on a side, in one line: the ones out and the doubts, by name, and how many more are only a rumour. */
export interface Missing {
  team: NewsTeam;
  out: Entry[];
  doubtful: Entry[];
  rumours: number;
}

/** The news of one match (UX-509): who is missing on each side, each of what is not about who plays, and how many there are in all. */
export interface MatchGroup {
  match: Entry["match"];
  missing: Missing[];
  others: Entry[];
  count: number;
}

/** An absence that goes in its side's line: of a named player, with one version. */
function missingAs(e: Entry): "out" | "doubtful" | null {
  if (!ABSENCE.has(e.item.kind) || !e.item.team) return null;
  const standing = standingOf(e.item);
  return standing === "out" || standing === "doubtful" ? standing : null;
}

/** The feed's items, each player of a team once: the same one came as «baja», as «en duda» and as a rumour (UX-509). */
export const each = (items: readonly Entry[]): Entry[] =>
  onePerPlayer(
    items,
    (e) => e.item,
    (e) => e.match.fixture_id,
  );

/**
 * The items by match, in the order the matches come (UX-509). They were one list of lines, each with its two crests and its two names:
 * eleven absences of one match were eleven lines, and nobody saw that they were of the same one. On its card, who is missing on each
 * side; the starters, the ones back and the rest of who plays are on the match's own Noticias, which the card counts. Pure: it orders
 * and counts what the API gave.
 */
export function byMatch(items: readonly Entry[]): MatchGroup[] {
  const groups = new Map<number, MatchGroup>();
  const plays = new Map<number, Entry[]>();
  for (const e of items) {
    const id = e.match.fixture_id;
    const group = groups.get(id) ?? { match: e.match, missing: [], others: [], count: 0 };
    groups.set(id, group);
    group.count += 1;
    const standing = missingAs(e);
    if (standing) {
      const team = e.item.team!;
      let side = group.missing.find((m) => m.team.side === team.side);
      if (!side) group.missing.push((side = { team, out: [], doubtful: [], rumours: 0 }));
      if (VERIFIED.has(e.item.status)) side[standing].push(e);
      else side.rumours += 1;
    } else if (standingOf(e.item) === null) group.others.push(e);
    else plays.set(id, [...(plays.get(id) ?? []), e]);
  }
  const open = (e: Entry) => Number(e.item.status !== "CONFIRMED");
  const rumour = (e: Entry) => Number(e.item.status === "RUMOR");
  for (const [id, g] of groups) {
    // a match whose news are all of who starts or is back says them: its card had its title and «Ver las 2 noticias» (UX-579)
    if (g.missing.length === 0 && g.others.length === 0) g.others = plays.get(id) ?? [];
    // the home side first and, on each, the confirmed first; of the rest, the newest, and the rumours after what is known
    g.missing.sort((x, y) => Number(x.team.side === "away") - Number(y.team.side === "away"));
    for (const m of g.missing)
      for (const list of [m.out, m.doubtful]) list.sort((x, y) => open(x) - open(y));
    g.others.sort((x, y) => rumour(x) - rumour(y) || stamp(y) - stamp(x));
  }
  return [...groups.values()];
}

/**
 * What opens the page: the newest thing that happened - a coach, a signing, something of the club - that is not a rumour (decision
 * D-04), nor an absence, which its match tells, nor what somebody said (UX-496). None: the page opens on the matches.
 */
export function leadOf(items: readonly Entry[]): Entry | null {
  return (
    [...items]
      .sort((x, y) => stamp(y) - stamp(x))
      .find(
        (e) =>
          VERIFIED.has(e.item.status) &&
          e.item.relevance !== "low" &&
          standingOf(e.item) === null &&
          topicOf(e.item) !== "said" &&
          topicOf(e.item) !== "plays",
      ) ?? null
  );
}

/** The topics there are among the items, in their order, with how many of each. */
export function topicsOf(items: readonly Entry[]): Array<{ topic: NewsTopic; count: number }> {
  return TOPICS.map((topic) => ({
    topic,
    count: items.filter((e) => topicOf(e.item) === topic).length,
  })).filter((x) => x.count > 0);
}

/** The outlets of the items, each once. */
export function sourceNames(items: readonly Entry[]): string[] {
  return [
    ...new Set(items.flatMap((e) => e.item.claims.flatMap((c) => c.sources.map((s) => s.name)))),
  ];
}

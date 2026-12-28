/**
 * The words of a news card (plan UX, A10; section 27), apart from the page so they can be tested: the headline (what kind
 * of news and about whom), the status and the relevance with their explanations, the source's standing in words, the time
 * - relative, a day when the source gave only the day, or when PrediGol saw it -, PrediGol's own summary or, when it could
 * not be sent, a sentence written from the card's kind, player, team and source; and how the match's tab lays the cards out
 * (UX-496: by team and by topic, who plays first; the rumours and the outdated apart). From A11 the API may send the card's own headline in both languages and the
 * summary in English, checked where they were written: shown when the page is in that language, the words above otherwise.
 */
import { getLocale, intlTag, t, translateOr } from "@/lib/i18n";
import { formatDate, formatDateTime, formatRelative, getTimeZone, relativeDay } from "@/lib/time";
import type {
  NewsAssertion,
  NewsClaim,
  NewsItem,
  NewsKind,
  NewsSearch,
  NewsSource,
  NewsStatus,
  NewsType,
  TodayNewsItem,
} from "@/lib/api/v1/types_news";
import { ofWomen, womenSide } from "@/lib/i18n/feminine";

/** The kinds whose label depends on what is asserted (an absence, a doubt, a return, a starter). */
const BY_ASSERTION: ReadonlySet<NewsKind> = new Set(["injury", "suspension", "doubtful", "lineup"]);

/** «Baja por lesión», «En duda», «Titular», «Entrenador»... */
export function kindLabel(kind: NewsKind, assertion: NewsAssertion): string {
  // a kind of news this page has no word for yet (the readers of the press grow without it) is «Noticia», never its key (UX-495)
  return translateOr(
    `match.news.kind.${kind}.${BY_ASSERTION.has(kind) ? assertion : "any"}`,
    t("match.news.kind.other.any"),
  );
}

/** The types whose name says more than their kind (UX-496): a coach's statement is stored as «news», a contract renewed as a «transfer». */
const BY_TYPE: ReadonlySet<NewsType> = new Set(["statement", "transfer"]);

/** «Declaración», «Plantilla» for what the reader of the news wrote (IA-555); null for the rest, which their kind names. */
function typeLabel(item: Pick<NewsItem, "news_type">): string | null {
  return item.news_type && BY_TYPE.has(item.news_type)
    ? t(`match.news.type.${item.news_type}`)
    : null;
}

/** The name of an item as a label: its type's when it has one of its own, else its kind's with what the source asserts. */
export function itemLabel(item: Pick<NewsItem, "kind" | "news_type" | "claims">): string {
  return typeLabel(item) ?? kindLabel(item.kind, item.claims[0]?.assertion ?? "info");
}

/** The kinds whose name says nothing: «Noticia» beside a piece of news. */
const NAMELESS: ReadonlySet<NewsKind> = new Set(["news", "other"]);

/**
 * What kind of news it is, beside its status (UX-509): «Declaración», «Entrenador». Null where the title says it already - «Viktor
 * Lund, baja por lesión» - and where the kind has no name of its own.
 */
export function kindBeside(item: NewsItem): string | null {
  const said = item.player && BY_ASSERTION.has(item.kind) && !ownHeadline(item);
  if (said || (NAMELESS.has(item.kind) && !typeLabel(item))) return null;
  return item.claims.length > 1 ? topicLabel(item.kind) : itemLabel(item);
}

/** What a contradiction is about, without taking either side: «Sanción», «Alineación»... */
export function topicLabel(kind: NewsKind): string {
  return translateOr(`match.news.topic.${kind}`, t("match.news.topic.other"));
}

/** Who the card is about, or who speaks: «Bruno Fernandes (Manchester United)», the team alone, or nobody. */
export function who(item: Pick<NewsItem, "player" | "person" | "team">): string | null {
  const name = item.player ?? item.person;
  if (name && item.team) return `${name} (${item.team.name})`;
  return name ?? item.team?.name ?? null;
}

/** A first sentence and what follows it: a full stop after a word, before a capital - never the one of «J. Ramírez» or «Atl. Nacional». */
const FIRST = /^(.*?[\p{Ll}\d»)%]{3}[.!?])\s+(?=[\p{Lu}¿¡«"])/su;

/** A title has no full stop; the one of «a. m.» is not one. */
const untitled = (text: string): string => text.replace(/([\p{Ll}\d»)%]{2})\.$/u, "$1");

/** The summary in the page's own language; null when there is none, or when it is only in Spanish on another page. */
function saidHere(claim: NewsClaim): string | null {
  return (getLocale() === "es" ? claim.text : claim.text_en) || null;
}

/**
 * A piece of news as it is told (UX-509): the news itself is its title. It was «Declaración · Hugo Salinas (Envigado)» with the news
 * under it, so a list of titles said nothing. In order: PrediGol's own headline (A11); what the sources do not agree on; who plays, by
 * his name - «Viktor Lund (Aston Villa), baja por lesión» -; and the first sentence of the summary for the rest. `body` is what is left
 * to say under the title, or null.
 */
export function told(item: NewsItem, underTeam = false): { title: string; body: string | null } {
  const claim = item.claims[0];
  const words = claim && (claim.text || saidHere(claim)) ? summary(item, claim) : null;
  const own = ownHeadline(item);
  if (own) return { title: own, body: item.claims.length > 1 ? null : words };
  // under its team's crest (UX-496) the team is said already
  const about = underTeam && item.team ? (item.player ?? item.person ?? null) : who(item);
  if (item.claims.length > 1)
    return {
      title: about
        ? t("match.news.told.contradiction", { who: about })
        : t("match.news.told.contradictionAlone"),
      body: null,
    };
  const label = claim ? itemLabel(item) : topicLabel(item.kind);
  const named = about ? `${label} · ${about}` : label;
  if (!claim) return { title: named, body: null };
  if (item.player && about && BY_ASSERTION.has(item.kind))
    return {
      title: translateOr(`match.news.told.${item.kind}.${claim.assertion}`, named, { who: about }),
      body: words,
    };
  const said = saidHere(claim);
  if (said) {
    const first = FIRST.exec(said)?.[1] ?? said;
    return {
      title: untitled(first),
      body: said.slice(first.length).trim() || null,
    };
  }
  // the words are in Spanish alone on an English page: what it is and about whom, and they go under it, labelled
  if (words) return { title: named, body: words };
  return { title: untitled(summary(item, claim)), body: null };
}

/** The title alone, for a list. */
export const headline = (item: NewsItem, underTeam = false): string => told(item, underTeam).title;

/** PrediGol's own headline in the page's language, when the API sends one: it does not name the kind of news. */
export function ownHeadline(item: Pick<NewsItem, "headline_es" | "headline_en">): string | null {
  return (getLocale() === "es" ? item.headline_es : item.headline_en) ?? null;
}

/**
 * The header's line about the search (IA-016): «Última búsqueda hace 3 h · 6 fuentes leídas», «Aún no se ha buscado» - nothing when it is
 * not known (an older API, or a record that could not be read).
 */
export function searchLine(
  search: NewsSearch | null | undefined,
  now: number = Date.now(),
): string | null {
  if (!search) return null;
  if (search.searched === "no") return t("match.news.search.never");
  if (search.searched !== "yes" || !search.last_searched_at) return null;
  const when = t("match.news.search.last", { when: formatRelative(search.last_searched_at, now) });
  return typeof search.sources_read === "number"
    ? `${when} · ${t("match.news.search.read", { count: search.sources_read })}`
    : when;
}

/** What an empty list says (IA-016): not searched yet, searched on a date with nothing found, or - not known - nothing found. */
export function emptyText(search: NewsSearch | null | undefined, now: number = Date.now()): string {
  if (search?.searched === "no") {
    // IA-263: why exactly - «we search on the day of the match» only when that is true. «It starts on …» is for a time still to
    // come: once it has passed and the first search has not run yet, it is the day of the match
    if (
      search.plan === "scheduled" &&
      search.planned_from &&
      Date.parse(search.planned_from) > now
    ) {
      return t("match.news.plan.scheduledAt", {
        date: formatDateTime(search.planned_from, getTimeZone()),
      });
    }
    if (search.plan && search.plan !== "scheduled") return t(`match.news.plan.${search.plan}`);
    return t("match.news.emptyNotSearched");
  }
  if (search?.searched === "yes" && search.last_searched_at) {
    return t("match.news.emptySearched", {
      date: formatDateTime(search.last_searched_at, getTimeZone()),
    });
  }
  return t("match.news.empty");
}

export function statusLabel(status: NewsStatus): string {
  return t(`match.news.status.${status}.label`);
}

export function statusHelp(status: NewsStatus): string {
  return t(`match.news.status.${status}.help`);
}

/** What confirms an item (IA-589, UX-539): «por una fuente oficial». Null for one that is not confirmed, or that does not tell. */
export function confirmedBy(item: NewsItem): string | null {
  return item.status === "CONFIRMED" && item.confirmed_by
    ? t(`match.news.confirmedBy.${item.confirmed_by}`)
    : null;
}

/** What its level rests on: of a confirmed item, the one thing that confirms it instead of the three that could. */
export function levelHelp(item: NewsItem): string {
  return item.status === "CONFIRMED" && item.confirmed_by
    ? t(`match.news.confirmedWhy.${item.confirmed_by}`)
    : statusHelp(item.status);
}

/** «sport.es · medio de comunicación». */
export function sourceLine(source: NewsSource): string {
  return `${source.name} · ${t(`match.news.tier.${source.tier}`)}`;
}

/** The outlets named in a line; the rest are counted. */
const NAMED = 3;

/** Who is named first: who speaks for the club, the league or himself, then the press, and what nobody has checked last. */
const STANDING: Readonly<Record<NewsSource["tier"], number>> = {
  official: 0,
  club: 0,
  competition: 1,
  journalist: 2,
  media: 2,
  provider: 3,
  aggregator: 4,
  social: 5,
  unknown: 6,
};

export function byStanding(sources: readonly NewsSource[]): NewsSource[] {
  return [...sources].sort((a, b) => (STANDING[a.tier] ?? 9) - (STANDING[b.tier] ?? 9));
}

/**
 * Who says it, in a line (UX-509): «Según sport.es, avfc.co.uk (el club) y 2 más». The standing goes only where it says something - who
 * speaks for the club or the league, and what nobody has checked -: «sport.es · medio de comunicación» said what the name already did.
 */
export function sourcesLine(sources: readonly NewsSource[]): string {
  const names = [
    ...new Map(
      byStanding(sources).map((s) => [
        s.name,
        s.tier === "media"
          ? s.name
          : t("match.news.by.standing", { name: s.name, tier: t(`match.news.tier.${s.tier}`) }),
      ]),
    ).values(),
  ];
  if (names.length === 0) return t("match.news.by.line", { names: t("match.news.someSource") });
  const said = names.length > NAMED + 1 ? names.slice(0, NAMED) : names;
  const more = names.length - said.length;
  return t("match.news.by.line", {
    names: new Intl.ListFormat(intlTag(), { type: "conjunction" }).format(
      more > 0 ? [...said, t("match.news.by.more", { count: more })] : said,
    ),
  });
}

/**
 * When it was published, in the reader's zone: «Publicada hace 3 h»; «Publicada el vie 24 oct» when the source gave only
 * the day (read in UTC, the day the source wrote - never the evening before in America); «Vista por PrediGol hace 2 h»
 * when the source said nothing.
 */
export function whenText(
  at: { published_at: string | null; published_day_only: boolean; seen_at?: string },
  now: number = Date.now(),
): string {
  if (at.published_at && at.published_day_only) {
    return t("match.news.time.day", { date: formatDate(at.published_at, "UTC") });
  }
  if (at.published_at)
    return t("match.news.time.published", { when: formatRelative(at.published_at, now) });
  return t("match.news.time.seen", { when: formatRelative(at.seen_at ?? null, now) });
}

/** The same, beside its source or its status (UX-509): «hace 3 h», «el vie 24 oct», «la vimos hace 2 h». */
export function whenBrief(
  at: { published_at: string | null; published_day_only: boolean; seen_at?: string },
  now: number = Date.now(),
): string {
  if (at.published_at && at.published_day_only)
    return t("match.news.time.dayBrief", { date: formatDate(at.published_at, "UTC") });
  if (at.published_at) return formatRelative(at.published_at, now);
  return t("match.news.time.seenBrief", { when: formatRelative(at.seen_at ?? null, now) });
}

/** The exact time behind «hace 3 h», for a pointer or a tap: «24 oct 13:04». */
export function whenTitle(at: {
  published_at: string | null;
  published_day_only: boolean;
  seen_at?: string;
}): string {
  if (at.published_at && at.published_day_only) return formatDate(at.published_at, "UTC");
  const iso = at.published_at ?? at.seen_at ?? null;
  return iso ? formatDateTime(iso, getTimeZone()) : "";
}

/**
 * PrediGol's own summary - in English on an English page when the API sends its translation (A11) - or, when it could not be
 * sent (it did not read as Spanish, or it repeated the source's title), a sentence from the card's facts: «Bruno Fernandes
 * (Manchester United) no jugará, según as.com.» Never empty.
 */
export function summary(item: Pick<NewsItem, "player" | "team">, claim: NewsClaim): string {
  if (getLocale() !== "es" && claim.text_en) return claim.text_en;
  if (claim.text) return claim.text;
  const source = claim.sources[0]?.name ?? t("match.news.someSource");
  const person = item.player ? who(item) : null;
  if (person) return t(`match.news.fallback.${claim.assertion}.player`, { who: person, source });
  const team = item.team?.name ?? t("match.news.theTeam");
  return ofWomen(
    t(`match.news.fallback.${claim.assertion}.team`, { team, source }),
    womenSide(team),
  );
}

/** The language of the summary shown, for its element: Spanish unless it is the English translation or the card's own words. */
export function summaryLang(claim: NewsClaim): "es" | undefined {
  if (getLocale() !== "es" && claim.text_en) return undefined;
  return claim.text ? "es" : undefined;
}

/** Whether the summary shown is the Spanish one on a page in another language: it is labelled «(in Spanish)». */
export function shownInSpanish(claim: NewsClaim): boolean {
  return claim.text !== null && getLocale() !== "es" && !claim.text_en;
}

/** What a piece of news is about, for the tab's chips and its order (UX-496): who plays, the coach and the squad, what they say, the rest. */
export type NewsTopic = "plays" | "changes" | "said" | "rest";
export const TOPICS: readonly NewsTopic[] = ["plays", "changes", "said", "rest"];
const CHANGES: ReadonlySet<NewsKind> = new Set(["coach", "transfer"]);

export function topicOf(item: Pick<NewsItem, "kind" | "news_type">): NewsTopic {
  if (item.news_type === "statement") return "said";
  if (BY_ASSERTION.has(item.kind)) return "plays";
  return CHANGES.has(item.kind) ? "changes" : "rest";
}

/**
 * The news in the order they are told where only a few fit (Resumen, UX-496): who plays, the coach and the squad, what they say, the
 * rest; then the rumours and the outdated. Inside each, the API's order.
 */
export function byTopic(items: readonly NewsItem[]): NewsItem[] {
  const last: Readonly<Partial<Record<NewsStatus, number>>> = { RUMOR: 10, OUTDATED: 20 };
  const rank = (i: NewsItem) => (last[i.status] ?? 0) + TOPICS.indexOf(topicOf(i));
  return [...items].sort((a, b) => rank(a) - rank(b));
}

export interface TabLayout {
  /** The topics there are, with how many items of each - the rumours and the outdated too, so they add up to the tab's count. */
  topics: Array<{ topic: NewsTopic; count: number }>;
  /** The one shown, or null: all of them. */
  topic: NewsTopic | null;
  home: NewsItem[];
  away: NewsItem[];
  /** What names neither team. */
  match: NewsItem[];
  rumor: NewsItem[];
  outdated: NewsItem[];
}

/**
 * The match's news as the tab lays them out (UX-496, lámina 15): each side with its own and, inside it, who plays first, then the
 * coach and the squad, then what they say - so a confirmed statement never goes before a probable absence -, each topic in the
 * API's order (the surest and the most relevant first). The rumours and the outdated are apart, whatever their side (decision
 * D-04). `wanted` shows one topic; one that is not there any more shows them all.
 */
export function layoutOfTab(
  items: readonly NewsItem[],
  wanted: NewsTopic | null = null,
): TabLayout {
  const topics = TOPICS.map((topic) => ({
    topic,
    count: items.filter((i) => topicOf(i) === topic).length,
  })).filter((x) => x.count > 0);
  const topic = topics.some((x) => x.topic === wanted) ? wanted : null;
  const shown = topic ? items.filter((i) => topicOf(i) === topic) : items;
  const kept = shown.filter((i) => i.status !== "RUMOR" && i.status !== "OUTDATED");
  const inOrder = (side: "home" | "away" | undefined) =>
    TOPICS.flatMap((x) => kept.filter((i) => i.team?.side === side && topicOf(i) === x));
  return {
    topics,
    topic,
    home: inOrder("home"),
    away: inOrder("away"),
    match: inOrder(undefined),
    rumor: shown.filter((i) => i.status === "RUMOR"),
    outdated: shown.filter((i) => i.status === "OUTDATED"),
  };
}

/** How a player stands, for the list of who plays (UX-509); «info»: something is said of him, but not whether he plays. */
export type Standing = "out" | "doubtful" | "available" | "starts" | "info";
const STANDINGS: readonly Standing[] = ["out", "doubtful", "available", "starts", "info"];

/** How the player of an item stands, or null when it is told as a card: it names no player, or the sources do not agree on him. */
export function standingOf(item: NewsItem): Standing | null {
  if (!item.player || item.claims.length !== 1 || !BY_ASSERTION.has(item.kind)) return null;
  const said = item.claims[0]!.assertion;
  if (said === "info" && item.kind === "doubtful") return "doubtful";
  return STANDINGS.includes(said) ? said : null;
}

/** A name to tell people apart: no accents, no case, no punctuation. */
const nameKey = (name: string): string =>
  name
    .normalize("NFKD")
    .replace(/\p{M}/gu, "")
    .toLowerCase()
    .replace(/[^\p{L}\p{N}]+/gu, " ")
    .trim();

/** Whether two names of one team are the same player: the same words, or the same surname with the first name missing, cut or in short. */
export function samePlayer(a: string, b: string): boolean {
  const [x, y] = [nameKey(a), nameKey(b)];
  if (x === y) return true;
  const [xs, ys] = [x.split(" "), y.split(" ")];
  if (xs.at(-1) !== ys.at(-1)) return false;
  if (xs.length === 1 || ys.length === 1) return true;
  const [f, g] = [xs[0]!, ys[0]!];
  return f.startsWith(g) || g.startsWith(f) || f.slice(0, 3) === g.slice(0, 3);
}

/** The surest first; that the sources do not agree is known better than what one outlet says. */
const SUREST: Readonly<Partial<Record<NewsStatus, number>>> = {
  CONFIRMED: 0,
  CONTRADICTORY: 1,
  PROBABLE: 2,
  RUMOR: 3,
  OUTDATED: 4,
};

const seenAt = (i: NewsItem): number => Date.parse(i.published_at ?? i.seen_at) || 0;
const outlets = (i: NewsItem): number => i.claims.reduce((n, c) => n + c.sources.length, 0);

function surer(a: NewsItem, b: NewsItem): boolean {
  const by = (SUREST[a.status] ?? 9) - (SUREST[b.status] ?? 9) || outlets(b) - outlets(a);
  return by < 0 || (by === 0 && seenAt(a) > seenAt(b));
}

/**
 * Who plays, each player once (UX-509): with every outlet read, a player came as «baja», as «en duda» and as a rumour of the same, three
 * lines one under the other, and his team counted three. The surest version stands - then the one more outlets tell, then the newest -;
 * the others are on its page. The rest of the news is left as it comes.
 */
export function onePerPlayer<T>(
  list: readonly T[],
  itemOf: (x: T) => NewsItem,
  matchOf: (x: T) => string | number = () => "",
): T[] {
  const about = (x: T) => {
    const i = itemOf(x);
    return i.player && BY_ASSERTION.has(i.kind) ? i.player : null;
  };
  const teams = new Map<string, T[]>();
  for (const x of list) {
    const name = about(x);
    if (!name) continue;
    const key = `${matchOf(x)} ${itemOf(x).team?.side ?? ""}`;
    const team = teams.get(key) ?? [];
    teams.set(key, team);
    const at = team.findIndex((y) => samePlayer(about(y)!, name));
    if (at < 0) team.push(x);
    else if (surer(itemOf(x), itemOf(team[at]!))) team[at] = x;
  }
  const kept = new Set([...teams.values()].flat());
  return list.filter((x) => about(x) === null || kept.has(x));
}

/** Who plays, in one list (UX-509): the ones out, the doubts, the ones back, the starters and those only said to be hurt; the rest apart. */
export function whoPlays(items: readonly NewsItem[]): {
  groups: Array<{ standing: Standing; items: NewsItem[] }>;
  rest: NewsItem[];
} {
  const groups = STANDINGS.map((standing) => ({
    standing,
    items: items.filter((i) => standingOf(i) === standing),
  })).filter((g) => g.items.length > 0);
  return { groups, rest: items.filter((i) => standingOf(i) === null) };
}

/** The press's absences for Alineaciones: what is said about who will not play or is in doubt - never a rumour, and each player once. */
const ABSENCE_KINDS: ReadonlySet<NewsKind> = new Set(["injury", "suspension", "doubtful"]);
const SAID: ReadonlySet<NewsStatus> = new Set(["CONFIRMED", "PROBABLE", "CONTRADICTORY"]);

export function pressAbsences(items: NewsItem[]): NewsItem[] {
  return onePerPlayer(items, (i) => i).filter(
    (i) =>
      ABSENCE_KINDS.has(i.kind) &&
      SAID.has(i.status) &&
      i.claims.some((c) => c.assertion === "out" || c.assertion === "doubtful"),
  );
}

/** The summary the server sends (3 for everyone, 2 for the reader's own); the web keeps that cap if it were ever sent more. */
export const HOME_NEWS = 3;

const STATUS_RANK: Readonly<Partial<Record<NewsStatus, number>>> = {
  CONFIRMED: 0,
  PROBABLE: 1,
  RUMOR: 2,
};
const RELEVANCE_RANK = { high: 0, medium: 1, low: 2 } as const;

/**
 * Inicio's «Noticias» (plan de Inicio, 3.3): the server already chose them - confirmed only with an official source or two
 * distinct outlets, at most one rumour - so the web keeps its order (confirmed, probable, then the one rumour; the most
 * relevant, then the newest) and its cap, and adds nothing of its own.
 */
export function homeNews<T extends TodayNewsItem>(items: T[], limit: number = HOME_NEWS): T[] {
  const when = (i: T) => Date.parse(i.item.published_at ?? i.item.seen_at);
  return items
    .slice()
    .sort(
      (a, b) =>
        (STATUS_RANK[a.item.status] ?? 9) - (STATUS_RANK[b.item.status] ?? 9) ||
        RELEVANCE_RANK[a.item.relevance] - RELEVANCE_RANK[b.item.relevance] ||
        when(b) - when(a),
    )
    .slice(0, limit);
}

/**
 * The words of a news card (plan UX, A10; section 27), apart from the page so they can be tested: the headline (what kind
 * of news and about whom), the status and the relevance with their explanations, the source's standing in words, the time
 * - relative, a day when the source gave only the day, or when PrediGol saw it -, PrediGol's own summary or, when it could
 * not be sent, a sentence written from the card's kind, player, team and source; and how the match's tab lays the cards out
 * (UX-496: by team and by topic, who plays first; the rumours and the outdated apart). From A11 the API may send the card's own headline in both languages and the
 * summary in English, checked where they were written: shown when the page is in that language, the words above otherwise.
 */
import { getLocale, t, translateOr } from "@/lib/i18n";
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

/**
 * The headline: PrediGol's own one in the page's language when the API sends it (A11; never for a contradiction), otherwise
 * the kind and its protagonist - «Baja por lesión · Bruno Fernandes (Manchester United)».
 */
export function headline(item: NewsItem, underTeam = false): string {
  const own = ownHeadline(item);
  if (own) return own;
  const label = item.claims.length > 1 || !item.claims[0] ? topicLabel(item.kind) : itemLabel(item);
  // under its team's crest (UX-496) the team is said already: «Baja por lesión · Bruno Fernandes»
  const about = underTeam && item.team ? (item.player ?? item.person) : who(item);
  return about ? `${label} · ${about}` : label;
}

/** PrediGol's own headline in the page's language, when the API sends one: it does not name the kind of news. */
export function ownHeadline(item: Pick<NewsItem, "headline_es" | "headline_en">): string | null {
  return (getLocale() === "es" ? item.headline_es : item.headline_en) ?? null;
}

/**
 * How the card relates to the match (IA-016), from what it already carries: what it is about and whom it touches - «Sanción · equipo
 * visitante», «Alineación · equipo local», «Noticia · el partido».
 */
export function relation(item: Pick<NewsItem, "kind" | "news_type" | "team">): string {
  const topic = typeLabel(item) ?? topicLabel(item.kind);
  return t(`match.news.relation.${item.team?.side ?? "match"}`, { topic });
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

/** «sport.es · medio de comunicación». */
export function sourceLine(source: NewsSource): string {
  return `${source.name} · ${t(`match.news.tier.${source.tier}`)}`;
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
  return t(`match.news.fallback.${claim.assertion}.team`, {
    team: item.team?.name ?? t("match.news.theTeam"),
    source,
  });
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
const TOPICS: readonly NewsTopic[] = ["plays", "changes", "said", "rest"];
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

/** The press's absences for Alineaciones: what is said about who will not play or is in doubt - never a rumour. */
const ABSENCE_KINDS: ReadonlySet<NewsKind> = new Set(["injury", "suspension", "doubtful"]);
const SAID: ReadonlySet<NewsStatus> = new Set(["CONFIRMED", "PROBABLE", "CONTRADICTORY"]);

export function pressAbsences(items: NewsItem[]): NewsItem[] {
  return items.filter(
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

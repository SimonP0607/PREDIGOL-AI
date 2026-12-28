/**
 * The news of football that is of no match (IA-585; contract C-06 1.2; UX-552): a signing, a coach who goes, a sanction, what a star said. What a
 * page needs of a story, as pure functions: its words - PrediGol's own, never an article's - in the reader's language, how sure it is, in the
 * same words a match's news have, what kind of news it is and whose face goes beside it.
 */
import { getLocale } from "@/lib/i18n";
import { isMissing, present, type Maybe } from "@/lib/api/v1/types_intelligence";
import type { NewsSource, NewsStatus } from "@/lib/api/v1/types_news";
import type {
  SearchHit,
  StoryCard,
  StoryDetail,
  StoryEntity,
  StoryFront,
  StoryLevel,
  StoryNewsType,
  StoryRelated,
  StorySource,
} from "@/lib/api/v1/types_stories";
import { t } from "./storyText";

/** PrediGol's words, and «es» when they are the Spanish ones on a page in another language: they say so there. */
export interface Said {
  text: string;
  lang: "es" | undefined;
}

function said(es: Maybe<string>, en: Maybe<string> | undefined): Said | null {
  const here = getLocale() === "es";
  const own = here ? null : present(en)?.trim();
  if (own) return { text: own, lang: undefined };
  const text = present(es)?.trim();
  return text ? { text, lang: here ? undefined : "es" } : null;
}

type Titled = Pick<StoryCard, "headline_es" | "headline_en">;

export const headlineOf = (card: Titled): Said | null => said(card.headline_es, card.headline_en);

export const summaryOf = (card: Pick<StoryCard, "summary_es" | "summary_en">): Said | null =>
  said(card.summary_es, card.summary_en);

export const essentialsOf = (story: StoryDetail): Said | null =>
  said(story.essentials_es, story.essentials_en) ?? summaryOf(story);

/**
 * How sure it is, in the words of the page (`NewsStatus`): official or of two origins is confirmed, a single origin is probable. What somebody
 * said is neither: its kind says it, «Declaración».
 */
const CERTAINTY: Readonly<Record<StoryLevel, NewsStatus | null>> = {
  oficial: "CONFIRMED",
  dos_origenes: "CONFIRMED",
  un_medio: "PROBABLE",
  rumor: "RUMOR",
  declaracion: null,
};

export function certaintyOf(card: { level: Maybe<StoryLevel> }): NewsStatus | null {
  const level = present(card.level);
  return level ? (CERTAINTY[level] ?? null) : null;
}

/** What that certainty rests on, in a sentence. Several outlets that tell what one of them found are still one origin. */
export function restsOn(story: Pick<StoryCard, "level" | "sources_count">): string | null {
  const level = present(story.level);
  if (!level || !(level in CERTAINTY)) return null;
  return level === "un_medio"
    ? t("stories.rests.un_medio", { count: story.sources_count })
    : t(`stories.rests.${level}`);
}

/** Whole keys, so a word of the catalogue never goes unused or unseen. */
const KIND: Readonly<Partial<Record<StoryNewsType, string>>> = {
  transfer: "stories.kind.transfer",
  absence: "stories.kind.absence",
  coach: "stories.kind.coach",
  discipline: "stories.kind.discipline",
  statement: "stories.kind.statement",
  stakes: "stories.kind.stakes",
  institutional: "stories.kind.institutional",
  schedule: "stories.kind.schedule",
  opinion: "stories.kind.opinion",
};

/** «Fichajes», «Técnicos», «Declaración»; null for the ones nobody could tell. */
export function kindOf(card: {
  news_type?: StoryNewsType;
  level: Maybe<StoryLevel>;
}): string | null {
  const key = card.news_type ? KIND[card.news_type] : undefined;
  if (key) return t(key);
  return present(card.level) === "declaracion" ? t("stories.kind.statement") : null;
}

export interface Face {
  id: number;
  name: string;
  src: string | null;
}

function first(card: Pick<StoryCard, "entities">, type: StoryEntity["type"]): Face | null {
  const named = card.entities.filter((e) => e.type === type && present(e.name));
  const e = named.find((x) => x.role === "protagonista") ?? named[0];
  return e ? { id: e.id, name: present(e.name)!, src: e.image_url ?? null } : null;
}

/** Whose face goes beside the news: the player it is about and his club, or the club alone. */
export function facesOf(card: Pick<StoryCard, "entities">): {
  player: Face | null;
  team: Face | null;
} {
  const player = card.entities.some((e) => e.type === "player" && e.role === "protagonista")
    ? first(card, "player")
    : null;
  return { player, team: first(card, "team") };
}

/** The teams and the players it names, each with a page of its own; who it is about first, as they come. */
export function namedBy(
  story: Pick<StoryCard, "entities">,
): Array<Face & { type: "team" | "player" }> {
  return story.entities.flatMap((e) => {
    const name = present(e.name);
    return name && (e.type === "team" || e.type === "player")
      ? [{ type: e.type, id: e.id, name, src: e.image_url ?? null }]
      : [];
  });
}

/** The front page: what opens it - the server never opens with a rumour nor with a single outlet - and the rest, each once and with a title. */
export function newsOfFront(front: Maybe<StoryFront> | null | undefined): {
  lead: StoryCard | null;
  rest: StoryCard[];
  mine: StoryCard[];
} {
  if (!front || isMissing(front)) return { lead: null, rest: [], mine: [] };
  const titled = (list: readonly StoryCard[]) => list.filter((c) => headlineOf(c) !== null);
  const lead = present(front.lead_story);
  const opens = lead && headlineOf(lead) ? lead : null;
  const seen = new Set(opens ? [opens.id] : []);
  const rest = titled([...front.featured.items, ...front.breaking.items]).filter(
    (c) => !seen.has(c.id) && seen.add(c.id),
  );
  return { lead: opens, rest, mine: titled(front.mine.items) };
}

/** One line of a list, whichever of the contract's shapes it comes from. */
export type StoryLine = Titled &
  Pick<StoryCard, "level"> & {
    id: string;
    news_type?: StoryNewsType;
    latest_at?: string;
    entities?: StoryEntity[];
  };

export const lineOfHit = (hit: SearchHit): StoryLine => ({ ...hit, id: hit.story_id });
export const lineOfRelated = (r: StoryRelated): StoryLine => r;

/** The outlets as the page's lines of sources write them (`sourcesLine`), each once: C-06 tells no outlet's standing. */
export function outletsOf(story: Pick<StoryCard, "sources">): NewsSource[] {
  const seen = new Set<string>();
  return [...story.sources]
    .sort((a, b) => whenOf(a) - whenOf(b))
    .filter((s) => !seen.has(s.name) && seen.add(s.name))
    .map((s) => ({
      name: s.name,
      tier: "media",
      url: safeUrl(s.url),
      published_at: present(s.published_at),
      published_day_only: s.published_day_only,
    }));
}

const whenOf = (s: StorySource): number => Date.parse(present(s.published_at) ?? s.known_at) || 0;

/** The address of an outlet's page, only when it is a plain web address: nothing else is ever made a link. */
export function safeUrl(url: string): string | null {
  try {
    const u = new URL(url);
    return u.protocol === "https:" || u.protocol === "http:" ? u.toString() : null;
  } catch {
    return null;
  }
}

const SKIP = new Set([
  "fc",
  "cf",
  "cd",
  "ca",
  "de",
  "del",
  "la",
  "el",
  "los",
  "las",
  "y",
  "and",
  "the",
  "club",
  "sc",
  "ac",
]);

/** Up to two letters for the monogram of a name: «Atlético Nacional» → AN, «Junior» → JU. */
export function initials(name: string): string {
  const words = name
    .normalize("NFD")
    .replace(/\p{M}/gu, "")
    .split(/[^\p{L}\p{N}]+/u)
    .filter((w) => w && !SKIP.has(w.toLowerCase()));
  const first = words[0] ?? "";
  if (words.length >= 2) return `${first.charAt(0)}${words[1]?.charAt(0) ?? ""}`.toUpperCase();
  return first.slice(0, 2).toUpperCase();
}

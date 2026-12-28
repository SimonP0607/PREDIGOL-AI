/**
 * One news item as its page reads it (maqueta 09), from what GET /matches/{id}/news already gives: the item of the address, its
 * distinct sources, how many of them are official, the order in which the sources published and the match's other items.
 * It orders and counts; it writes no headline, no summary and no source of its own.
 */
import type { NewsItem, NewsSource, NewsTier } from "@/lib/api/v1/types_news";
import { samePlayer } from "./news";

export function itemOf(items: readonly NewsItem[], id: string): NewsItem | null {
  return items.find((i) => i.id === id) ?? null;
}

const OFFICIAL: ReadonlySet<NewsTier> = new Set<NewsTier>(["official", "competition", "club"]);

export const isOfficial = (tier: NewsTier): boolean => OFFICIAL.has(tier);

/** The item's sources, each outlet once (the first that has a page), in the order its claims gave them. */
export function distinctSources(item: NewsItem): NewsSource[] {
  const byName = new Map<string, NewsSource>();
  for (const claim of item.claims) {
    for (const s of claim.sources) {
      const seen = byName.get(s.name);
      if (!seen || (!seen.url && s.url)) byName.set(s.name, s);
    }
  }
  return [...byName.values()];
}

export function officialCount(item: NewsItem): number {
  return distinctSources(item).filter((s) => isOfficial(s.tier)).length;
}

const OUTLETS: ReadonlySet<NewsTier> = new Set<NewsTier>(["media", "journalist"]);

/**
 * Confirmed though its own sources would not be enough - none is official, and there are not two outlets -: the official line-up or
 * squad list of the match confirms it (IA-554). Without saying so its page read «Confirmado… Ninguna es oficial.» (UX-480).
 */
export function confirmedByList(item: NewsItem): boolean {
  if (item.status !== "CONFIRMED") return false;
  if (item.confirmed_by) return item.confirmed_by === "list"; // the server says it since IA-589
  if (officialCount(item) > 0) return false;
  return distinctSources(item).filter((s) => OUTLETS.has(s.tier)).length < 2;
}

/** The first source with a public page: «Leer en la fuente». */
export function firstLink(item: NewsItem): NewsSource | null {
  return distinctSources(item).find((s) => s.url) ?? null;
}

const when = (s: NewsSource): number => (s.published_at ? Date.parse(s.published_at) : NaN);

/** The sources in the order they published, the oldest first; those that gave no date go last. */
export function timelineOf(item: NewsItem): NewsSource[] {
  return distinctSources(item)
    .map((s, i) => ({ s, i }))
    .sort((a, b) => {
      const x = when(a.s);
      const y = when(b.s);
      if (Number.isNaN(x) && Number.isNaN(y)) return a.i - b.i;
      if (Number.isNaN(x)) return 1;
      if (Number.isNaN(y)) return -1;
      return x - y || a.i - b.i;
    })
    .map((e) => e.s);
}

const stamp = (i: NewsItem): number => Date.parse(i.published_at ?? i.seen_at) || 0;

/**
 * The match's other items: first what others say of the same player - the match's list keeps the surest version of each (UX-509) -, then the
 * newest; never the outdated ones, at most `max`.
 */
export function relatedOf(items: readonly NewsItem[], id: string, max = 3): NewsItem[] {
  const own = itemOf(items, id);
  const same = (i: NewsItem) =>
    Boolean(own?.player && i.player) &&
    own!.team?.side === i.team?.side &&
    samePlayer(own!.player!, i.player!);
  return items
    .filter((i) => i.id !== id && i.status !== "OUTDATED")
    .sort((a, b) => Number(same(b)) - Number(same(a)) || stamp(b) - stamp(a))
    .slice(0, max);
}

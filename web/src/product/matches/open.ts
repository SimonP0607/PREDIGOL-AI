/**
 * What a full day shows before anything is touched (UX-508): the competitions that open by themselves, how many matches each shows, and
 * where the list is split in two on a wide screen. A Saturday has more than a hundred matches in twenty competitions: the big ones and
 * the reader's own come open, the rest are one line each, with their number, a tap away. Pure: no React here.
 *
 * Nothing of it depends on what is in play or on what the reader folds: during the day no competition opens, closes or changes of
 * column by itself.
 */
import { isMain } from "./order";

/** A competition of a day with its rows: the matches of Partidos, the prices of Cuotas (UX-514). */
export interface DayGroup<T = unknown> {
  id: number;
  competition: Parameters<typeof isMain>[0];
  items: readonly T[];
}

/** A day with this many matches or fewer is read whole: everything open. */
export const SMALL_DAY = 20;
/** With fewer matches than this in sight, the next competitions open too: a day without a big league never looks empty. */
export const ENOUGH = 10;
/** Matches a competition shows before «Ver los N partidos»: a big one, a whole matchday; any other, half a dozen. */
const MAIN_LIMIT = 10;
const OTHER_LIMIT = 6;

/** The limit of a competition that opened by itself; a league the reader follows has none (`DayList`). */
export function limitOf(group: Pick<DayGroup, "competition">): number {
  return isMain(group.competition) ? MAIN_LIMIT : OTHER_LIMIT;
}

/**
 * The matches an open competition shows before «Ver los N partidos»: the first ones by kick-off, and any of the reader's own (`keep`)
 * wherever it is. One match beyond the limit is not worth a button.
 */
export function firstOf<T>(
  group: Pick<DayGroup<T>, "items">,
  limit: number | undefined,
  keep: (item: T) => boolean = () => false,
): readonly T[] {
  if (limit === undefined || group.items.length <= limit + 1) return group.items;
  return group.items.filter((it, i) => i < limit || keep(it));
}

/** How many they are, more or less: the reader's own beyond the limit are not counted. */
export function shownOf(group: Pick<DayGroup, "items">, limit: number | undefined): number {
  return firstOf(group, limit).length;
}

/** The competitions that open by themselves: the big ones and the reader's own (`own`), then the next ones until there is enough to read. */
export function openByDefault<G extends DayGroup>(
  groups: readonly G[],
  own: (group: G) => boolean,
): ReadonlySet<number> {
  const total = groups.reduce((n, g) => n + g.items.length, 0);
  if (total <= SMALL_DAY) return new Set(groups.map((g) => g.id));
  const open = new Set<number>();
  let seen = 0;
  const add = (g: G) => {
    open.add(g.id);
    seen += shownOf(g, limitOf(g));
  };
  for (const g of groups) if (isMain(g.competition) || own(g)) add(g);
  for (const g of groups) {
    if (seen >= ENOUGH) break;
    if (!open.has(g.id)) add(g);
  }
  return open;
}

/** What a header and a match take, more or less: only to split the list, never to draw it. */
const HEAD = 57;
const ROW = 66;

/**
 * Where the second column begins: the list goes down the first one and goes on in the second, each about half of it. Counted with the
 * matches of each competition alone, so it stays where it is while they are played and while the reader opens and closes others.
 */
export function secondColumn<G extends DayGroup>(
  groups: readonly G[],
  isOpen: (group: G) => boolean,
  limited: boolean,
): number {
  const heights = groups.map((g) =>
    isOpen(g) ? HEAD + ROW * shownOf(g, limited ? limitOf(g) : undefined) : HEAD,
  );
  const half = heights.reduce((sum, h) => sum + h, 0) / 2;
  let sum = 0;
  for (let i = 0; i < heights.length; i++) {
    const h = heights[i] ?? 0;
    // the one that crosses the middle goes where it leaves the two columns more even
    if (sum + h >= half) return sum + h - half <= half - sum || i === 0 ? i + 1 : i;
    sum += h;
  }
  return groups.length;
}

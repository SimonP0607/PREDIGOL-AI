/** The address of one of the reader's parlays in Mis picks: the notice of how it ended opens it there (UX-517). */
export const parlayAnchor = (id: number): string => `parlay-${id}`;

/** The parlay an address names (`#parlay-12`), or none. */
export function parlayOf(hash: string): number | null {
  const found = /^#?parlay-(\d{1,15})$/.exec(hash);
  return found ? Number(found[1]) : null;
}

/** A notice is a month old at most: how many pages of what is over are read to find the parlay it names. */
export const PAGES_TO_FIND = 5;

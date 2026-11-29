/**
 * What the index of «Cómo le va a PrediGol» names and how it knows which part is being read (UX-253; canvas sheet T08,
 * decision C-05). No drawing here: the strip itself is SectionIndex.
 */
import { t } from "./indexText";

export interface IndexItem {
  /** The id of the part in the page: the link is `#id`. */
  id: string;
  label: string;
}

/** The parts of «Cómo le va a PrediGol» the index names, in the order a phone reads them. */
export function transparencyParts({
  zero,
  picks,
}: {
  /** Nothing published yet: the page opens with its plain statement, not with the period's summary. */
  zero: boolean;
  /** The picks one by one are on the page (the list reads its own pages; a caller may leave it out). */
  picks: boolean;
}): IndexItem[] {
  return [
    {
      id: zero ? "transparency-zero" : "transparency-summary",
      label: t("transparencyindex.summary"),
    },
    { id: "transparency-parlays", label: t("transparencyindex.parlays") },
    ...(picks ? [{ id: "transparency-picks", label: t("transparency.picks.title") }] : []),
    { id: "transparency-forecast", label: t("transparency.forecast.title") },
    { id: "transparency-how", label: t("transparency.how.title") },
  ];
}

/**
 * The part being read: the lowest one whose top has passed the reading line; before any has, the first. Only positions
 * count, so the answer is the same whatever order the parts are given in.
 */
export function activePart(
  tops: ReadonlyArray<readonly [id: string, top: number]>,
  line: number,
): string | null {
  let on = tops[0]?.[0] ?? null;
  let best = Number.NEGATIVE_INFINITY;
  for (const [id, top] of tops) {
    if (top <= line && top > best) {
      best = top;
      on = id;
    }
  }
  return on;
}

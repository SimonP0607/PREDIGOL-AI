/**
 * How tall a competition of the day is before it is drawn (UX-489). Partidos draws only what is near the screen (`content-visibility`):
 * a full day is eight thousand elements, and on a slow phone each touch went through all of them. The rest keeps its place with this
 * height, so the scroll bar and the way back from a match stay true: what its rows are going to take or, coming back to the list as it
 * was left, the one it had.
 */
import type { CSSProperties } from "react";
import { rivalryTag } from "@/product/shared/rivalry";
import type { MatchItem } from "./model";
import { rowForecast } from "./rowForecast";
import { rowStake } from "./rowStake";

/** The header of a competition and its «Ver los N partidos», each with its line. */
const HEAD = 45;
const MORE = 45;

/** A row: its two names and its margins, the forecast's bar, a line of tags and, on a phone, what does not fit beside the names. */
function rowSize(item: MatchItem, phone: boolean): number {
  const forecast = rowForecast(item) !== null;
  const tags = rowStake(item) !== null || rivalryTag(item.match) !== null;
  const under = phone && (forecast || item.match.odds.bookmakers > 0);
  return (phone ? 71 : 67) + (forecast ? 13 : 0) + (tags ? 24 : 0) + (under ? 28 : 0);
}

export function sectionSize(
  items: readonly MatchItem[],
  { more, folded, phone }: { more: boolean; folded: boolean; phone: boolean },
): number {
  if (folded) return HEAD;
  return items.reduce((sum, it) => sum + rowSize(it, phone), HEAD + (more ? MORE : 0));
}

/** The two heights, a phone's and from 640 px on, for the class that reads them (`SIZED`); `kept`: the one it had. */
export function sizeStyle(
  items: readonly MatchItem[],
  state: { more: boolean; folded: boolean },
  kept: number | undefined,
): CSSProperties {
  const px = (phone: boolean) => `${kept ?? sectionSize(items, { ...state, phone })}px`;
  return { "--size": px(true), "--size-sm": px(false) } as CSSProperties;
}

export const SIZED =
  "[contain-intrinsic-block-size:auto_var(--size)] [content-visibility:auto] sm:[contain-intrinsic-block-size:auto_var(--size-sm)]";

/** The list as it was left: what it showed (its day and its filters) and how tall each competition was. */
let left: { view: string; sizes: ReadonlyMap<number, number> } | null = null;

export function keepSizes(view: string, sizes: ReadonlyMap<number, number>): void {
  left = { view, sizes };
}

/** The heights to come back with; none when it is another day or other filters. */
export function keptSizes(view: string): ReadonlyMap<number, number> {
  return left?.view === view ? left.sizes : new Map();
}

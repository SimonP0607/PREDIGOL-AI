/**
 * How tall a competition of the day is before it is drawn (UX-489). Partidos draws only what is near the screen (`content-visibility`):
 * a full day is eight thousand elements, and on a slow phone each touch went through all of them. The rest keeps its place with this
 * height, so the scroll bar and the way back from a match stay true: what its rows are going to take or, coming back to the list as it
 * was left, the one it had.
 */
import type { CSSProperties } from "react";
import type { Place } from "@/product/houses/places";
import { rivalryTag } from "@/product/shared/rivalry";
import type { MatchItem } from "./model";
import { rowForecast, rowHasPick } from "./rowForecast";
import { rowStake } from "./rowStake";

/** The header of a competition and its «Ver los N partidos», each with its line. */
const HEAD = 45;
const MORE = 45;

/** A row: its two names and its margins, a line of tags when it has something to say under them, and one with the reader's houses. */
const ROW = 67;
const TAGS = 24;

/** Which of the reader's houses have each match, by its id (UX-568). */
export type RowPlaces = ReadonlyMap<number, readonly Place[]>;
export const NO_ROW_PLACES: RowPlaces = new Map();

/** The reader's houses and markets that have a match; none once it has started: what they had before it is not on offer any more. */
export function rowPlaces(item: MatchItem, places: RowPlaces): readonly Place[] | undefined {
  return item.group === "scheduled" ? places.get(item.match.id) : undefined;
}

function rowSize(item: MatchItem, places: RowPlaces): number {
  const tags =
    rowStake(item) !== null ||
    rivalryTag(item.match) !== null ||
    rowHasPick(item) ||
    rowForecast(item)?.top === "draw";
  return ROW + (tags ? TAGS : 0) + (rowPlaces(item, places) ? TAGS : 0);
}

export function sectionSize(
  items: readonly MatchItem[],
  { more, folded }: { more: boolean; folded: boolean },
  places: RowPlaces = NO_ROW_PLACES,
): number {
  if (folded) return HEAD;
  return items.reduce((sum, it) => sum + rowSize(it, places), HEAD + (more ? MORE : 0));
}

/** The height, for the class that reads it (`SIZED`); `kept`: the one it had. */
export function sizeStyle(
  items: readonly MatchItem[],
  state: { more: boolean; folded: boolean },
  kept: number | undefined,
  places: RowPlaces = NO_ROW_PLACES,
): CSSProperties {
  return { "--size": `${kept ?? sectionSize(items, state, places)}px` } as CSSProperties;
}

export const SIZED = "[contain-intrinsic-block-size:auto_var(--size)] [content-visibility:auto]";

/** The list as it was left: what it showed (its day and its filters) and how tall each competition was. */
let left: { view: string; sizes: ReadonlyMap<number, number> } | null = null;

export function keepSizes(view: string, sizes: ReadonlyMap<number, number>): void {
  left = { view, sizes };
}

/** The heights to come back with; none when it is another day or other filters. */
export function keptSizes(view: string): ReadonlyMap<number, number> {
  return left?.view === view ? left.sizes : new Map();
}

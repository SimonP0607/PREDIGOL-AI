/**
 * The zone marks of a table (UX-325, UX-326): one per meaning, as lámina int-11 draws them - green, qualifies or goes up; blue, a
 * promotion or relegation play-off; red, goes down - with a legend that names only the marks the table has and says where they
 * come from. The marks themselves are drawn in `zoneMarks.tsx`.
 *
 * - A table whose zones were read with the season's rules (IA-391: `zones_reviewed`) is painted from each row's `zone` and `place`,
 *   the same the reading tells of that side; a row with zone null is in no zone, and the provider's words are not painted.
 * - Any other table, from the provider's own description (UX-325, `zoneMark`).
 */
import type { RowZone, TableRow } from "@/lib/api/v1/types_center";
import { addCatalog, hasKey, t as translate } from "@/lib/i18n";
import es from "@/locales/es/zonemarks.json";
import en from "@/locales/en/zonemarks.json";
import { placeShort } from "@/product/reading/places";
import { zoneMark, type ZoneMark } from "@/product/teams/phaseTable";

addCatalog("zonemarks", { es, en });

/** A line of the marks' own catalog: a mark's meaning (`up`, `playoff`, `down`) or the legend's source. */
export function zt(key: string): string {
  return translate(`zonemarks.${key}`);
}

export const MARK_ORDER: readonly ZoneMark[] = ["up", "playoff", "down"];

/** The colour of each mark: the system's own, as lámina int-11 draws its table (green up, red out); blue for a play-off. */
export const MARK_CLASS: Readonly<Record<ZoneMark, string>> = {
  up: "bg-primary",
  playoff: "bg-info",
  down: "bg-negative",
};

/** A reviewed row's mark: down only for the relegation places themselves; their play-off is blue; any other zone goes up. */
export function rulesMark(
  zone: RowZone | null | undefined,
  place: string | null | undefined,
): ZoneMark | null {
  if (!zone) return null;
  if (zone === "relegation") return place === "relegation_playoff" ? "playoff" : "down";
  return "up";
}

export interface RowMarkInfo {
  mark: ZoneMark;
  /** What the mark means, as the legend says it. */
  meaning: string;
  /** The row's own words: its place or zone by the rules («Champions League», «Playoff de permanencia»), or the provider's. */
  detail: string | null;
  /** What a screen reader says: the meaning, and the place by the rules (never the provider's words, in its own language). */
  said: string;
}

function capital(s: string): string {
  return s ? s.charAt(0).toUpperCase() + s.slice(1) : s;
}

/** A reviewed row's place («Europa League», «playoff de ascenso») or else its zone («título», «descenso»), first letter up. */
function rulesDetail(zone: RowZone, place: string | null | undefined): string | null {
  const short = placeShort(place ?? null, zone);
  if (short) return capital(short);
  const key = `match.facts.zone.${zone}`;
  return hasKey(key) ? capital(translate(key)) : null;
}

/** The mark of a row: by the season's rules in a reviewed table, by the provider's words in any other. */
export function markOf(row: TableRow, reviewed: boolean): RowMarkInfo | null {
  if (reviewed) {
    const mark = row.zone ? rulesMark(row.zone, row.place) : null;
    if (!mark || !row.zone) return null;
    const meaning = zt(mark);
    const detail = rulesDetail(row.zone, row.place);
    return {
      mark,
      meaning,
      detail,
      said: detail && detail !== meaning ? `${meaning}: ${detail}` : meaning,
    };
  }
  const mark = zoneMark(row.description);
  if (!mark) return null;
  const meaning = zt(mark);
  return { mark, meaning, detail: row.description ?? null, said: meaning };
}

/** The marks a table's rows carry, in the legend's order. */
export function marksIn(rows: readonly TableRow[], reviewed: boolean): ZoneMark[] {
  const found = new Set(rows.map((r) => markOf(r, reviewed)?.mark).filter(Boolean));
  return MARK_ORDER.filter((m) => found.has(m));
}

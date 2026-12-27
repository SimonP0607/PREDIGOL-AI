/**
 * The words of a season table's zones (lámina I07, o24 on 19-dic): a second division's top places go up, they are not an
 * international place; a row outside every zone says so in the terms of its table; the average keeps the API's three cut
 * decimals in the reader's language.
 */
import type { SeasonTable } from "@/lib/api/v1/types_season_tables";
import { getLocale } from "@/lib/i18n";
import { t } from "./text";

/** The word of a zone: a second division's top places go up, they are not an international place (o24, 19-dic). */
export const ZONE_WORD: Record<string, string> = {
  continental: "continental",
  relegation: "relegation",
  relegation_playoff: "relegationPlayoff",
  promotion: "promotion",
  next_phase: "nextPhase",
};

/** What a row outside every zone says: «Sin cupo» beside places, «Fuera del descenso» beside relegation, «Sin ascenso». */
export function noZoneWord(table: SeasonTable): string {
  const kinds = new Set(table.zones.map((z) => z.kind));
  const only = (...k: string[]) => kinds.size > 0 && [...kinds].every((x) => k.includes(x));
  if (only("continental")) return t("competitions.tables.noZone");
  if (only("relegation", "relegation_playoff")) return t("competitions.tables.noZoneRelegation");
  if (only("promotion")) return t("competitions.tables.noZonePromotion");
  return "—";
}

/** The average as the API cuts it («1.793»), in the reader's language («1,793»): the digits are kept, never rounded again. */
export function averageText(cut: string | null): string {
  if (cut === null) return "—";
  return getLocale() === "en" ? cut : cut.replace(".", ",");
}

/** The average of a scenario: cut to three decimals as the API cuts the table's own, in the reader's language (FE-014). */
export function scenarioAverage(points: number, played: number): string {
  if (played === 0) return averageText(null);
  return averageText((Math.trunc((points / played) * 1000) / 1000).toFixed(3));
}

/** A zone in the reader's words, one for the table and the calculator: an «Ascenso» is not an international place. */
export function zoneText(zone: SeasonTable["zones"][number]): string {
  const word = ZONE_WORD[zone.kind];
  return word ? t(`competitions.tables.zone.${word}`) : (zone.target ?? zone.kind);
}

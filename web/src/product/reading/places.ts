/**
 * The concrete place of stakes-v6 (`place`, sent with FBI_CONTEXT_PLACES on; contract of Intelligence of 11-dic-2026) in the words
 * the chronicle uses for it: «puestos de Europa League», «puestos de playoff de ascenso». The place belongs to the fact it comes
 * with: the team's own in `stakes_zone`, the one above in `stakes_gap_up`, the one below in `stakes_gap_down`, the one it fights for
 * in `stakes_pressure`. A code the templates do not know, a place that is not of the fact's zone, or a `playoff` whose zone does
 * not say which one gives null, and the sentence keeps the zone («zona de plazas internacionales»): never a wrong place.
 */
import { hasKey, t } from "@/lib/i18n";

/** The places each zone can hold: an international place is never a relegation one, whatever a fact carries. */
const ZONE_PLACES: Readonly<Record<string, readonly string[]>> = {
  europe: [
    "ucl",
    "uel",
    "uecl",
    "libertadores",
    "sudamericana",
    "concacaf_cl",
    "leagues_cup",
    "afc_cl",
    "caf_cl",
    "continental",
    "playoff",
  ],
  promotion: ["promotion", "playoff"],
  relegation: ["relegation", "relegation_playoff"],
};

/** The key of the place's words: a `playoff` reads by its zone (the promotion play-offs, or the play-off for a place abroad). */
export function placeKey(place: string | null, zone: string | null): string | null {
  if (!place || !zone || !ZONE_PLACES[zone]?.includes(place)) return null;
  if (place === "playoff") return zone === "promotion" ? "playoff_promotion" : "playoff_europe";
  return place;
}

export interface PlaceWords {
  /** After «en»: «puestos de Europa League». */
  bare: string;
  /** After «a» or «de»: «los puestos de Europa League», «las plazas internacionales». */
  the: string;
}

export function placeWords(place: string | null, zone: string | null): PlaceWords | null {
  const key = placeKey(place, zone);
  if (!key) return null;
  const bare = `match.facts.place.${key}.bare`;
  const the = `match.facts.place.${key}.the`;
  return hasKey(bare) && hasKey(the) ? { bare: t(bare), the: t(the) } : null;
}

/** The place's short name for a cell of the key figures («Europa League», «playoff de ascenso»), or null. */
export function placeShort(place: string | null, zone: string | null): string | null {
  const key = placeKey(place, zone);
  const name = key ? `match.keyFigures.places.${key}` : null;
  return name && hasKey(name) ? t(name) : null;
}

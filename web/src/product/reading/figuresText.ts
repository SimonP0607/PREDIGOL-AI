/** The words of two key figures (AP-P07), for the table of them and for the glance (UX-623): how far a side is from what it plays for, and its rest. */
import { hasKey, t } from "@/lib/i18n";
import { localInt } from "@/lib/i18n/format";
import type { SideFigures } from "./figuresModel";
import { placeKey } from "./places";
import { NO_SPOTS, type SpotMap } from "./spots";

/**
 * What a distance is counted from, with its preposition («de Europa League», «del descenso directo», «de la siguiente fase»), or null for
 * a zone the page does not know: never the raw code. First the concrete place of the reading (FBI_CONTEXT_PLACES on), then the one the
 * table names, and last the zone.
 */
function from(place: string | null, spot: string | null, zone: string): string | null {
  const key = placeKey(place, zone);
  if (key && hasKey(`match.keyFigures.fromPlace.${key}`))
    return t(`match.keyFigures.fromPlace.${key}`);
  if (spot) return t("match.keyFigures.fromName", { name: spot });
  return hasKey(`match.keyFigures.fromZone.${zone}`)
    ? t(`match.keyFigures.fromZone.${zone}`)
    : null;
}

export function distanceText(s: SideFigures, spots: SpotMap = NO_SPOTS): string | null {
  if (!s.gap) return null;
  // a general «plazas internacionales» says which one when the table does: the team's own spot or the nearest above it
  const spot = s.gap.zone === "europe" && s.rank !== null ? spots.toward(s.rank) : null;
  const where = from(s.gap.place, spot, s.gap.zone);
  if (where === null) return null;
  // UX-325: level on points, not «0 a título»
  if (s.gap.points === 0) return t("match.keyFigures.gapTied", { from: where });
  return t(s.gap.direction === "up" ? "match.keyFigures.gapUp" : "match.keyFigures.gapDown", {
    count: s.gap.points,
    from: where,
  });
}

/** Whole days, as the reader counts them and as the rest of the page says them (UX-505): «5 días», not «4,7 días». */
function days(d: number): string {
  const n = Math.round(d);
  return t("match.keyFigures.days", { count: n, days: localInt(n) });
}

export function restText(s: SideFigures): string | null {
  if (!s.rest) return null;
  return s.rest.atMost
    ? t("match.keyFigures.restAtMost", { days: days(s.rest.days) })
    : days(s.rest.days);
}

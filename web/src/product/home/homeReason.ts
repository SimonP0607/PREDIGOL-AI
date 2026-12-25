/**
 * The sentence of a reason the server chose for a match on Inicio (plan de Inicio, 3.1b): the API sends a code and the values
 * (``HomeReason``) and the words are here, in the reader's language. A reason this client does not know, or one missing a value
 * its sentence needs, says nothing: no line is better than a wrong one.
 */
import { getLocale, hasKey, t } from "@/lib/i18n";
import type { HomeReason } from "@/lib/api/v1/types_product";
import { placeWords } from "@/product/reading/places";

type Params = HomeReason["params"];

function text(p: Params, key: string): string | null {
  const v = p[key];
  return typeof v === "string" && v.length > 0 ? v : null;
}

function int(p: Params, key: string): number | null {
  const v = p[key];
  return typeof v === "number" && Number.isFinite(v) ? v : null;
}

/**
 * «Blues pelea por no descender», or null for a pressure the templates do not know. With FBI_CONTEXT_PLACES on, a side carries the
 * place it fights for (`place`, as the reading's `stakes_pressure` does): «Leverkusen pelea por los puestos de Champions League» -
 * never for relegation (a side there fights NOT to go down), and a place that is not of its pressure keeps the general words.
 */
function pressureText(
  team: string | null,
  pressure: string | null,
  place: string | null,
): string | null {
  const key = `home.reason.pressure.${pressure ?? ""}`;
  if (!team || !pressure || !hasKey(key)) return null;
  const words = wordsOf(pressure, place);
  return words ? t("home.reason.pressurePlace", { team, place: words }) : t(key, { team });
}

/** The place a side fights for, in words; null when the general words of its pressure say it. */
function wordsOf(pressure: string, place: string | null): string | null {
  return pressure === "europe" || pressure === "promotion"
    ? (placeWords(place, pressure)?.the ?? null)
    : null;
}

/**
 * Both sides for the same: «Pattani y Chonburi FC pelean por no descender», said once and not «Pattani pelea por no descender y Chonburi
 * FC pelea por no descender» (UX-425). Null when each plays for something of its own. The language's list writes «e Independiente».
 */
function pressureOfBoth(p: Params): string | null {
  const [team, other] = [text(p, "team"), text(p, "other_team")];
  const pressure = text(p, "pressure");
  if (!team || !other || !pressure || pressure !== text(p, "other_pressure")) return null;
  const words = wordsOf(pressure, text(p, "place"));
  if (words !== wordsOf(pressure, text(p, "other_place"))) return null;
  const teams = new Intl.ListFormat(getLocale(), { type: "conjunction" }).format([team, other]);
  if (words) return t("home.reason.pressurePlaceBoth", { teams, place: words });
  const key = `home.reason.pressureBoth.${pressure}`;
  return hasKey(key) ? t(key, { teams }) : null;
}

export function reasonText(reason: HomeReason): string | null {
  const p = reason.params;
  switch (reason.code) {
    case "final":
      return t("home.reason.final");
    case "tie": {
      const home = text(p, "home");
      const away = text(p, "away");
      const h = int(p, "agg_home");
      const a = int(p, "agg_away");
      if (home === null || away === null || h === null || a === null) return null;
      if (h === a) return t("home.reason.tieLevel", { goals: h });
      const homeLeads = h > a;
      return t("home.reason.tieAhead", {
        team: homeLeads ? home : away,
        lead: Math.max(h, a),
        trail: Math.min(h, a),
      });
    }
    case "first_leg": {
      const home = text(p, "home");
      const away = text(p, "away");
      const h = int(p, "first_home");
      const a = int(p, "first_away");
      if (home === null || away === null || h === null || a === null) return null;
      return t("home.reason.firstLeg", { home, away, firstHome: h, firstAway: a });
    }
    case "stakes": {
      const first = pressureText(text(p, "team"), text(p, "pressure"), text(p, "place"));
      if (first === null) return null;
      const state = text(p, "state");
      if (state !== null) {
        // In play: what the side fights for and how it is going.
        const key = `home.reason.state.${state}`;
        return hasKey(key) ? `${first} ${t(key)}.` : `${first}.`;
      }
      const both = pressureOfBoth(p);
      if (both !== null) return `${both}.`;
      const other = pressureText(
        text(p, "other_team"),
        text(p, "other_pressure"),
        text(p, "other_place"),
      );
      return other === null ? `${first}.` : `${t("home.reason.both", { first, second: other })}.`;
    }
    case "comeback": {
      const team = text(p, "team");
      const down = int(p, "down_by");
      const state = text(p, "state");
      if (team === null || down === null || (state !== "level" && state !== "ahead")) return null;
      return t(state === "level" ? "home.reason.comebackLevel" : "home.reason.comebackAhead", {
        team,
        count: down,
      });
    }
    default:
      return null;
  }
}

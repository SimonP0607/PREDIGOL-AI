/**
 * «Qué le sirve» (UX-532) in the reader's words. Pure: the places, the points and what each other match has to give are the server's
 * (`fbi.statmath.round_places`); here they are only said.
 */
import { getLocale, intlTag } from "@/lib/i18n";
import type { TableRow } from "@/lib/api/v1/types_center";
import type {
  NeedsMatch,
  NeedsOutcome,
  NeedsReach,
  NeedsResult,
  TeamNeeds,
} from "@/lib/api/v1/types_team_needs";
import type { TeamBadge } from "@/lib/api/v1/types_product";
import { formatKickoffInside } from "@/lib/time";
import { placeWords } from "@/product/reading/places";
import { markOf } from "@/product/shared/zoneMarkModel";
import { t } from "./text";

export const RESULTS: readonly NeedsResult[] = ["win", "draw", "loss"];

const ORDINAL = new Intl.PluralRules("en", { type: "ordinal" });
const ENDING: Partial<Record<Intl.LDMLPluralRule, string>> = { one: "st", two: "nd", few: "rd" };

/** «2.º», «2nd». */
export function placeOf(n: number): string {
  return getLocale() === "en" ? `${n}${ENDING[ORDINAL.select(n)] ?? "th"}` : `${n}.º`;
}

/** «2.º», «1.º o 2.º», «7.º u 8.º» (it is read «octavo»), «2.º a 5.º». */
export function rangeOf({ best, worst }: Pick<NeedsReach, "best" | "worst">): string {
  if (best === worst) return placeOf(best);
  const key = worst - best > 1 ? "many" : worst === 8 ? "twoU" : "two";
  return t(`serves.range.${key}`, { a: placeOf(best), b: placeOf(worst) });
}

/** Where the result leaves it, as a sentence. */
export function landsOf(r: NeedsReach): string {
  const key = r.best === r.worst ? "one" : r.worst - r.best === 1 ? "two" : "many";
  return t(`serves.lands.${key}`, {
    a: placeOf(r.best),
    b: placeOf(r.worst),
    range: rangeOf(r),
    points: t("serves.points", { count: r.points }),
  });
}

/** The place it ends the round in whatever anybody does, its own match included; null when that is not decided. */
export function samePlace(data: TeamNeeds): number | null {
  const { best } = data.win;
  return RESULTS.every((r) => data[r].best === best && data[r].worst === best) ? best : null;
}

export interface Wished {
  match: NeedsMatch;
  text: string;
  /** Whose crest goes with it: the side the sentence names, or both. */
  teams: TeamBadge[];
}

/** What a wish asks of its match: «Que gane Hull City», «Que no gane Chelsea», «Que empaten». */
export function wishOf(match: NeedsMatch, results: readonly NeedsOutcome[]): Wished {
  const has = (o: NeedsOutcome) => results.includes(o);
  const both = [match.home, match.away];
  const say = (key: string, team?: TeamBadge): Wished => ({
    match,
    text: t(`serves.wish.${key}`, team ? { team: team.name } : undefined),
    teams: team ? [team] : both,
  });
  if (results.length === 1) {
    return has("draw") ? say("draw") : say("wins", has("home") ? match.home : match.away);
  }
  if (!has("draw")) return say("notDraw");
  return say("notWins", has("home") ? match.away : match.home);
}

/** «hoy 14:00», or that it is being played. */
export const whenOf = (m: NeedsMatch) =>
  m.status_group === "live" ? t("serves.live") : formatKickoffInside(m.kickoff_at);

/** The matches that take the club to its best place with this result, in the order they are played. */
export function wishesOf(data: TeamNeeds, r: NeedsReach): Wished[] {
  const wanted = new Map(r.wishes.map((w) => [w.fixture_id, w.results]));
  return data.others.flatMap((m) => {
    const results = wanted.get(m.fixture_id);
    return results ? [wishOf(m, results)] : [];
  });
}

/** The clubs it would be level with at its best place: «Liverpool y Chelsea». Null with none. */
export function levelWith(data: TeamNeeds, r: NeedsReach): string | null {
  const names = r.level.flatMap((id) => data.rows.find((x) => x.team_id === id)?.team ?? []);
  if (names.length === 0) return null;
  return new Intl.ListFormat(intlTag(), { type: "conjunction" }).format(names);
}

interface Zone {
  mark: "up" | "playoff" | "down";
  /** After «a»: «puestos de Champions League». */
  bare: string;
  /** After «de»: «los puestos de Champions League». */
  the: string;
}

/** What a place gives: by the season's rules with its name, or what its mark means. The first place is said by its number. */
function zoneAt(row: TableRow | undefined, reviewed: boolean): Zone | null {
  const mark = row ? markOf(row, reviewed)?.mark : null;
  if (!row || !mark || row.zone === "title") return null;
  // a place abroad whose cup is not known is still one
  const place = row.place ?? (row.zone === "europe" ? "continental" : null);
  const words = reviewed ? placeWords(place, row.zone ?? null) : null;
  return {
    mark,
    bare: words?.bare ?? t(`serves.zone.bare.${mark}`),
    the: words?.the ?? t(`serves.zone.the.${mark}`),
  };
}

/**
 * What the result does to the zone the club is in: it falls to one of the places that go down, or may; it leaves them, or may; it enters
 * better ones, or may; it leaves those it has, or may. Null when it stays as it is. Going down is said before anything else.
 */
export function zoneLine(data: TeamNeeds, r: NeedsReach): string | null {
  const at = (rank: number) => zoneAt(data.rows[rank - 1], data.zones_reviewed);
  const now = at(data.rank);
  const reach = Array.from({ length: r.worst - r.best + 1 }, (_, i) => at(r.best + i));
  const every = (test: (z: Zone | null) => boolean) => reach.every(test);
  const some = (test: (z: Zone | null) => boolean) => reach.some(test);
  const down = (z: Zone | null) => z?.mark === "down";
  const same = (z: Zone | null) => z?.bare === now?.bare;
  const say = (key: string, sure: boolean, place: string) =>
    t(`serves.zone.${sure ? "sure" : "may"}.${key}`, { place });
  if (!down(now) && some(down)) return say("falls", every(down), reach.find(down)!.bare);
  if (now && down(now) && some((z) => !down(z)))
    return say(
      "leaves",
      every((z) => !down(z)),
      now.the,
    );
  const best = reach[0] ?? null;
  if (best && best.mark !== "down" && !same(best) && r.best < data.rank)
    return say(
      "enters",
      every((z) => z?.bare === best.bare),
      best.bare,
    );
  if (now && !down(now) && r.worst > data.rank && some((z) => !same(z)))
    return say(
      "leaves",
      every((z) => !same(z)),
      now.the,
    );
  return null;
}

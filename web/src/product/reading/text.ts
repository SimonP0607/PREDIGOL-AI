/**
 * The structured reading in the reader's words (plan UX, A9): every fact the API sends is a code with its parameters, and
 * this writes it from the templates of match.facts in Spanish or English. A code without a template is left out - never
 * shown raw - and a parameter that is missing leaves out the part that needs it, so a sentence never carries a gap.
 *
 * The rules of section 26 live in the templates and are tested: no certainty ("seguro", "fijo", "garantizado"), no "value"
 * without a published pick, the probability always labelled when it is the model's own number (uncalibrated).
 *
 * The two codes of «Por qué hay valor» (UX-011, value_pick and value_price) come from a pick PrediGol published and are
 * written from match.understand, a namespace of its own (its title and note do say «valor») with its own test - no
 * certainty there either - so the guard of match.facts stays as strict as it was.
 */
import { getLocale, hasKey, t } from "@/lib/i18n";
import { formatOdds, fmtPct, localFixed } from "@/lib/i18n/format";
import type { MatchReading, ReadingFact, ReadingParam } from "@/lib/api/v1/types_reading";
import { roundLabel } from "@/product/match/model";
import { domesticName } from "@/product/matches/country";
import { selectionLabel } from "@/product/shared/markets";
import CODES from "./codes.json";
import { placeWords } from "./places";

export const READING_CODES: readonly string[] = CODES;

type P = Record<string, ReadingParam>;

function str(p: P, key: string): string | null {
  const v = p[key];
  return typeof v === "string" && v ? v : null;
}

function int(p: P, key: string): number | null {
  const v = p[key];
  return typeof v === "number" && Number.isFinite(v) ? v : null;
}

function list(p: P, key: string): string[] {
  const v = p[key];
  return Array.isArray(v)
    ? v.filter((x): x is string => typeof x === "string" && x.length > 0)
    : [];
}

/** A word of a closed list (a zone, a pressure, a block): null for a value the templates do not know. */
function known(key: string): string | null {
  return hasKey(key) ? t(key) : null;
}

/**
 * A number with its noun in the reader's grammar - «1 partido», «2 partidos», «1 empate» - so a sentence never reads
 * «1 partidos» (plan Partidos y Match Center, A1). The nouns are match.facts.count, plural by `count` as the catalogs do.
 */
function counted(noun: string, n: number): string {
  return t(`match.facts.count.${noun}`, { count: n });
}

/** Days, whole or with one decimal, singular only for exactly 1: «1 día», «3,5 días». */
function dayCount(key: string, d: number): string {
  return t(key, { count: d, days: localFixed(d, d % 1 === 0 ? 0 : 1) });
}

function joinAnd(items: string[]): string {
  if (items.length <= 1) return items.join("");
  return `${items.slice(0, -1).join(", ")}${t("match.facts.and")}${items[items.length - 1]}`;
}

function pct(p: P, key = "probability"): string | null {
  const v = int(p, key);
  return v === null ? null : fmtPct(v, 0);
}

function uncal(p: P): string {
  return p["calibrated"] === false ? t("match.facts.uncalibrated") : "";
}

/** «la victoria de Liverpool» / «el empate»; null when a side's name is missing. */
function outcome(p: P): string | null {
  const o = str(p, "outcome");
  if (o === "draw") return t("match.facts.outcome.draw");
  if (o !== "home" && o !== "away") return null;
  const team = str(p, "team");
  return team ? t(`match.facts.outcome.${o}`, { team }) : null;
}

/** A probability as the whole percentage the reader sees (28,5 -> 29, as Intl rounds it), so a gap is the difference of the two shown. */
function whole(v: number): number {
  return Math.round(Number((v * 100).toPrecision(12)));
}

/** «Gana Nacional», «Más de 2,5 goles»: the pick's selection as the rest of the page names it; null without its market. */
function pickLabel(p: P): string | null {
  const market = str(p, "market");
  const selection = str(p, "selection");
  if (!market || !selection) return null;
  const line = int(p, "line");
  return selectionLabel({
    market_key: market,
    selection,
    line,
    home: str(p, "home") ?? undefined,
    away: str(p, "away") ?? undefined,
  });
}

/** The probability PrediGol gives the pick next to the market's, and how far apart they are when it is by whole points. */
function valuePick(p: P): string | null {
  const label = pickLabel(p);
  const model = int(p, "p_model");
  const market = int(p, "p_market");
  if (!label || model === null || market === null) return null;
  const points = whole(model) - whole(market);
  return t("match.understand.pick", {
    selection: label,
    model: fmtPct(model, 0),
    market: fmtPct(market, 0),
    gap: points > 0 ? t("match.understand.gap", { count: points }) : "",
  });
}

/** The price against the fair price of each: the market's (1 / its probability) and PrediGol's (1 / its own). */
function valuePrice(p: P): string | null {
  const label = pickLabel(p);
  const odds = int(p, "odds");
  if (!label || odds === null || odds <= 0) return null;
  const lead = t(
    p["taken"] === true ? "match.understand.price.taken" : "match.understand.price.now",
    {
      selection: label,
      odds: formatOdds(odds),
    },
  );
  const fairMarket = int(p, "fair_market");
  const fairModel = int(p, "fair_model");
  const vars = {
    fair_market: fairMarket === null ? "" : formatOdds(fairMarket),
    fair_model: fairModel === null ? "" : formatOdds(fairModel),
  };
  if (fairMarket !== null && fairModel !== null)
    return lead + t("match.understand.price.both", vars);
  if (fairModel !== null) return lead + t("match.understand.price.model", vars);
  if (fairMarket !== null) return lead + t("match.understand.price.market", vars);
  return lead;
}

function places(best: number | null, worst: number | null): string | null {
  if (best === null || worst === null) return null;
  return best === worst
    ? t("match.facts.places.one", { best })
    : t("match.facts.places.range", { best, worst });
}

function total(p: P): string | null {
  const o = str(p, "outcome");
  const line = str(p, "line") ?? "2.5";
  if (o !== "over" && o !== "under") return null;
  return t(`match.facts.total.${o}`, { line: localFixed(Number(line), 1) });
}

function tieAhead(n: number): string {
  if (n >= 2) return t("match.facts.tie.ahead_many", { count: n });
  if (n === 1) return t("match.facts.tie.ahead_one");
  if (n === 0) return t("match.facts.tie.ahead_zero");
  return n === -1
    ? t("match.facts.tie.ahead_lose_one")
    : t("match.facts.tie.ahead_lose_many", { count: -n });
}

function tieLevel(n: number): string {
  if (n === 0) return t("match.facts.tie.level_zero");
  if (n > 0)
    return n === 1
      ? t("match.facts.tie.level_win_one")
      : t("match.facts.tie.level_win_many", { count: n });
  return n === -1
    ? t("match.facts.tie.level_lose_one")
    : t("match.facts.tie.level_lose_many", { count: -n });
}

/**
 * «ganó 3, empató 1 y perdió 1 de sus últimos 5 partidos»: a record in words, only what there is, and «ganó sus últimos 5 partidos» when
 * they are all the same (UX-510: before, «GGEPG» and «3G 1E 1P»). `of`: the latest ones, or all of those played at one venue.
 */
function recordWords(w: number, d: number, l: number, of: "last" | "played"): string | null {
  const count = w + d + l;
  const parts = (
    [
      ["W", w],
      ["D", d],
      ["L", l],
    ] as const
  ).filter(([, n]) => n > 0);
  if (parts.length === 0) return null;
  if (parts.length === 1)
    return t(`match.facts.${of}.all`, {
      record: t(`match.facts.recordAll.${parts[0]![0]}`),
      count,
    });
  const record = joinAnd(parts.map(([k, n]) => t(`match.facts.record.${k}`, { count: n })));
  return t(`match.facts.${of}.some`, { record, count });
}

function writers(): Record<string, (p: P) => string | null> {
  return {
    match_intro: (p) => {
      const name = str(p, "competition");
      if (!name) return null;
      // UX-399: a country's competition the provider calls by a common noun («Cup», of Egypt; «Emir Cup») is named as the header of
      // the match names it («Copa de Egipto», «Copa del Emir»). The fact does not say the country: the page of the match does
      // (`inItsCountry`). Without it, or for a competition with a name of its own, the name stays as it came.
      const competition = domesticName(name, str(p, "competition_country")) ?? name;
      // The provider's own words («Regular Season - 12») read as the header reads them («Jornada 12»). IA-294: a matchday
      // comes as `match_day` (with its `stage` when there is one: «Clausura · Jornada 5»); `round` stays for the rounds that
      // are not one (a cup's, a playoff's).
      const day = p["match_day"];
      const stage = str(p, "stage");
      const round =
        typeof day === "number" || (typeof day === "string" && /^\d+$/.test(day))
          ? roundLabel(stage ? `${stage} - ${day}` : `Regular Season - ${day}`)
          : roundLabel(str(p, "round"));
      const base = round
        ? t("match.facts.match_intro.round", { competition, round })
        : t("match.facts.match_intro.plain", { competition });
      return p["neutral"] === true ? base + t("match.facts.match_intro.neutral") : base;
    },
    match_kind: (p) => {
      const kind = str(p, "kind");
      // a derby or a clásico has the name of the list of those that have one (IA-531): «el derbi sevillano», "El Clásico"
      const name = str(p, getLocale() === "en" ? "rivalry_en" : "rivalry_es");
      if (kind === "derby" || kind === "classic")
        return name ? t("match.facts.match_kind.named", { name }) : null;
      if (!kind || !["final", "second_leg", "knockout", "friendly"].includes(kind)) return null;
      const said = t(`match.facts.match_kind.${kind}`);
      return name ? `${said} ${t("match.facts.match_kind.also", { name })}` : said;
    },
    expected_result: (p) => {
      const o = outcome(p);
      const v = pct(p);
      return o && v
        ? t("match.facts.expected_result", { outcome: o, pct: v, uncal: uncal(p) })
        : null;
    },
    forecast_missing: (p) => missing(p),
    no_forecast: (p) => missing(p),
    value_pick: valuePick,
    value_price: valuePrice,
    stakes_zone: (p) => {
      const team = str(p, "team");
      const code = str(p, "zone");
      const zone = known(`match.facts.zone.${code ?? ""}`);
      if (!team || !zone) return null;
      const rank = int(p, "rank");
      const at = rank === null ? "" : t("match.facts.rank", { rank });
      // with the concrete place (FBI_CONTEXT_PLACES on) the sentence names it as the chronicle does: «en puestos de Europa League»
      const place = placeWords(str(p, "place"), code);
      return place
        ? t("match.facts.stakes_place", { team, rank: at, place: place.bare })
        : t("match.facts.stakes_zone", { team, rank: at, zone });
    },
    stakes_gap_up: (p) => gap(p, "stakes_gap_up"),
    stakes_gap_down: (p) => gap(p, "stakes_gap_down"),
    stakes_pressure: (p) => {
      const team = str(p, "team");
      const pressure = str(p, "pressure");
      const key = `match.facts.pressure.${pressure ?? ""}`;
      if (!team || !hasKey(key)) return null;
      // what it fights for, by name when the place says it - never for relegation: a side there fights NOT to go down
      const place =
        pressure === "europe" || pressure === "promotion"
          ? placeWords(str(p, "place"), pressure)
          : null;
      return place ? t("match.facts.pressure_place", { team, place: place.the }) : t(key, { team });
    },
    first_leg: (p) => {
      const h = int(p, "home_goals");
      const a = int(p, "away_goals");
      return h === null || a === null
        ? null
        : t("match.facts.first_leg", { home_goals: h, away_goals: a });
    },
    tie_outlook: (p) => {
      const ahead = int(p, "ahead_from");
      const level = int(p, "level_at");
      const home = str(p, "home");
      if (ahead === null || level === null || !home) return null;
      return t("match.facts.tie_outlook", { home, ahead: tieAhead(ahead), level: tieLevel(level) });
    },
    table_after: (p) => {
      const result = str(p, "result");
      const home = str(p, "home");
      const away = str(p, "away");
      const hp = int(p, "home_points");
      const ap = int(p, "away_points");
      const hPlaces = places(int(p, "home_best"), int(p, "home_worst"));
      const aPlaces = places(int(p, "away_best"), int(p, "away_worst"));
      const key = `match.facts.table_after.${result ?? ""}`;
      if (!hasKey(key) || !home || !away || hp === null || ap === null || !hPlaces || !aPlaces)
        return null;
      return t(key, {
        home,
        away,
        home_points: counted("points", hp),
        away_points: ap,
        home_places: hPlaces,
        away_places: aPlaces,
      });
    },
    rest_days: (p) => {
      const team = str(p, "team");
      const d = int(p, "days");
      if (!team || d === null) return null;
      const days = dayCount(
        p["at_most"] === true ? "match.facts.days.at_most" : "match.facts.days.exact",
        d,
      );
      const matches = int(p, "matches_14d");
      return matches === null
        ? t("match.facts.rest_days", { team, days })
        : t("match.facts.rest_days_matches", {
            team,
            days,
            matches: counted("matches", matches),
          });
    },
    next_match: (p) => {
      const team = str(p, "team");
      const d = int(p, "days");
      if (!team || d === null) return null;
      const days = dayCount("match.facts.count.days", d);
      const competition = str(p, "competition");
      return competition
        ? t("match.facts.next_match_comp", { team, days, competition })
        : t("match.facts.next_match", { team, days });
    },
    form: (p) => {
      const team = str(p, "team");
      const sequence = str(p, "sequence") ?? "";
      const of = (letter: string) => [...sequence].filter((c) => c === letter).length;
      const record = recordWords(of("W"), of("D"), of("L"), "last");
      if (!team || !record) return null;
      return t("match.facts.form", {
        team,
        record,
        gf: localFixed(int(p, "goals_for") ?? 0, 1),
        ga: localFixed(int(p, "goals_against") ?? 0, 1),
      });
    },
    venue_record: (p) => {
      const team = str(p, "team");
      const side = str(p, "side");
      if (!team || (side !== "home" && side !== "away")) return null;
      const record = recordWords(
        int(p, "wins") ?? 0,
        int(p, "draws") ?? 0,
        int(p, "losses") ?? 0,
        "played",
      );
      return record ? t(`match.facts.venue_record.${side}`, { team, record }) : null;
    },
    xg: (p) => {
      const team = str(p, "team");
      const xf = int(p, "xg_for");
      const xa = int(p, "xg_against");
      if (!team || xf === null || xa === null) return null;
      const n = int(p, "n");
      const vars = { team, xg_for: localFixed(xf, 2), xg_against: localFixed(xa, 2) };
      return n === null
        ? t("match.facts.xg_plain", vars)
        : t("match.facts.xg", { ...vars, matches: counted("matches", n) });
    },
    streak_unbeaten: (p) => streak(p, "streak_unbeaten"),
    streak_winless: (p) => streak(p, "streak_winless"),
    h2h: (p) => {
      const n = int(p, "n");
      const home = str(p, "home");
      const away = str(p, "away");
      if (n === null || !home || !away) return null;
      // The effective number of meetings (`n_effective`, older ones weigh less) stays in the API: it is not the reader's word.
      return t("match.facts.h2h", {
        meetings: counted("meetings", n),
        home,
        away,
        home_wins: counted("wins", int(p, "home_wins") ?? 0),
        draws: counted("draws", int(p, "draws") ?? 0),
        away_wins: int(p, "away_wins") ?? 0,
      });
    },
    top_scorer: (p) => {
      const team = str(p, "team");
      const player = str(p, "player");
      const goals = int(p, "goals");
      if (!team || !player || goals === null) return null;
      const scored = counted("goals", goals);
      // IA-349: the goals of the side's latest matches, never a season's - «lleva 4 goles en 8 partidos recientes», the matches
      // being those he played. A fact read before IA-349 has no `matches`: its sentence says «de los últimos partidos».
      const matches = int(p, "matches");
      if (matches !== null && matches > 0)
        return t("match.facts.top_scorer_recent", {
          team,
          player,
          goals: scored,
          matches: counted("recent_matches", matches),
        });
      const minutes = int(p, "minutes");
      return minutes === null
        ? t("match.facts.top_scorer", { team, player, goals: scored })
        : t("match.facts.top_scorer_minutes", {
            team,
            player,
            goals: scored,
            minutes: counted("minutes", minutes),
          });
    },
    key_absences: (p) => {
      const team = str(p, "team");
      const players = list(p, "players");
      const count = int(p, "count") ?? players.length;
      if (!team || players.length === 0) return null;
      const more = count - players.length;
      return more > 0
        ? t("match.facts.key_absences_more", { team, players: joinAnd(players), more })
        : t("match.facts.key_absences", { team, players: joinAnd(players) });
    },
    market_unpriced: () => t("match.facts.market_unpriced"),
    market_favourite: (p) => {
      const o = outcome(p);
      const v = pct(p);
      if (!o || !v) return null;
      const books = int(p, "bookmakers");
      return books === null
        ? t("match.facts.market_favourite", { outcome: o, pct: v })
        : t("match.facts.market_favourite_books", {
            outcome: o,
            pct: v,
            books: counted("books", books),
          });
    },
    market_moved: (p) => {
      const o = outcome(p);
      const opening = pct(p, "opening");
      const now = pct(p, "now");
      return o && opening && now
        ? t("match.facts.market_moved", { outcome: o, opening, now })
        : null;
    },
    market_total: (p) => {
      const tt = total(p);
      const v = pct(p);
      return tt && v ? t("match.facts.market_total", { total: tt, pct: v }) : null;
    },
    no_context_yet: (p) =>
      t(p["forecast"] === false ? "match.facts.nothing_yet" : "match.facts.no_context_yet"),
    lineups_unconfirmed: () => t("match.facts.lineups_unconfirmed"),
    short_rest: (p) => withTeam(p, "match.facts.short_rest"),
    rest_disadvantage: (p) => withTeam(p, "match.facts.rest_disadvantage"),
    contradictory_news: (p) => howMany(p, "match.facts.contradictory_news"),
    rumours: (p) => howMany(p, "match.facts.rumours"),
    no_external_info: () => t("match.facts.no_external_info"),
    h2h_weak: (p) => {
      const n = int(p, "n");
      if (n === null) return null;
      return t("match.facts.h2h_weak", { meetings: counted("meetings", n) });
    },
    data_not_fit: () => t("match.facts.data_not_fit"),
    not_checked: (p) => {
      const blocks = list(p, "blocks").flatMap((b) => known(`match.facts.blocks.${b}`) ?? []);
      return blocks.length ? t("match.facts.not_checked", { blocks: joinAnd(blocks) }) : null;
    },
    uncalibrated: (p) => {
      const markets = list(p, "markets").flatMap((m) => known(`match.facts.markets.${m}`) ?? []);
      return markets.length
        ? t("match.facts.uncalibrated_markets", { markets: joinAnd(markets) })
        : null;
    },
    none_found: () => t("match.facts.none_found"),
    description_only: () => t("match.facts.description_only"),
    likely: (p) => {
      const market = str(p, "market");
      const v = pct(p);
      if (!v) return null;
      if (market === "1X2") {
        const o = outcome(p);
        return o ? t("match.facts.likely.1X2", { outcome: o, pct: v, uncal: uncal(p) }) : null;
      }
      if (market === "OU") {
        const tt = total(p);
        return tt ? t("match.facts.likely.OU", { total: tt, pct: v, uncal: uncal(p) }) : null;
      }
      if (market === "BTTS") {
        const o = str(p, "outcome");
        return o === "yes" || o === "no"
          ? t("match.facts.likely.BTTS", {
              btts: t(`match.facts.btts.${o}`),
              pct: v,
              uncal: uncal(p),
            })
          : null;
      }
      return null;
    },
  };
}

function missing(p: P): string | null {
  const reason = str(p, "reason");
  return reason && ["data_not_fit", "quarantined", "no_forecast_yet", "hidden"].includes(reason)
    ? t(`match.facts.missing.${reason}`)
    : null;
}

function gap(p: P, code: "stakes_gap_up" | "stakes_gap_down"): string | null {
  const team = str(p, "team");
  const zoneCode = str(p, "zone");
  const zone = known(`match.facts.zone.${zoneCode ?? ""}`);
  const g = int(p, "gap");
  if (!team || !zone || g === null) return null;
  // the place of a distance is the one above (or below) the side, never its own: «a 4 puntos de los puestos de ascenso directo»
  const place = placeWords(str(p, "place"), zoneCode);
  // UX-325: no distance at all is a tie, as the chronicle says it - never «le saca 0 puntos» or «está a 0 puntos»
  if (g === 0)
    return place
      ? t("match.facts.stakes_gap_tied_place", { team, place: place.the })
      : t("match.facts.stakes_gap_tied", { team, zone });
  return place
    ? t(`match.facts.${code}_place`, { team, count: g, place: place.the })
    : t(`match.facts.${code}`, { team, count: g, zone });
}

function streak(p: P, code: "streak_unbeaten" | "streak_winless"): string | null {
  const team = str(p, "team");
  const n = int(p, "n");
  // IA-250: a run as long as the dossier's window ends at its edge - «al menos N», never «N» as if it were the whole run
  const key = p["at_least"] === true ? `match.facts.${code}_atLeast` : `match.facts.${code}`;
  return team && n !== null ? t(key, { team, matches: counted("matches", n) }) : null;
}

function withTeam(p: P, key: string): string | null {
  const team = str(p, "team");
  return team ? t(key, { team }) : null;
}

function howMany(p: P, key: string): string | null {
  const count = int(p, "count");
  return count === null || count <= 0 ? null : t(key, { count });
}

let cached: Record<string, (p: P) => string | null> | null = null;

/**
 * A reading with the country of its match's competition on the fact that names the competition (UX-399), so that `match_intro`
 * can name it in the reader's language. The same reading when there is nothing to add; never a change to the answer it was given.
 */
export function inItsCountry(reading: MatchReading, country: string | null): MatchReading {
  if (!country) return reading;
  const named = (f: ReadingFact): boolean =>
    f.code === "match_intro" && f.params["competition_country"] === undefined;
  if (!reading.sections.some((s) => s.facts.some(named))) return reading;
  return {
    ...reading,
    sections: reading.sections.map((s) => ({
      ...s,
      facts: s.facts.map((f) =>
        named(f) ? { ...f, params: { ...f.params, competition_country: country } } : f,
      ),
    })),
  };
}

/** A reading that says there is no forecast does not say, three lines below, that the forecast is the only thing there is (UX-637). */
export function withNoForecast(reading: MatchReading): MatchReading {
  const says = (code: string) => reading.sections.some((s) => s.facts.some((f) => f.code === code));
  if (!says("no_context_yet") || !(says("no_forecast") || says("forecast_missing"))) return reading;
  return {
    ...reading,
    sections: reading.sections.map((s) => ({
      ...s,
      facts: s.facts.map((f) =>
        f.code === "no_context_yet" ? { ...f, params: { ...f.params, forecast: false } } : f,
      ),
    })),
  };
}

/** The fact in the reader's words, or null: a code this page does not know is left out, never shown raw. */
export function factText(fact: ReadingFact): string | null {
  cached ??= writers();
  const write = cached[fact.code];
  if (!write) return null;
  const text = write(fact.params);
  return text && text.trim() ? text : null;
}

/** The codes this page writes (the parity test holds them equal to codes.json and to the API's). */
export function writtenCodes(): string[] {
  cached ??= writers();
  return Object.keys(cached);
}

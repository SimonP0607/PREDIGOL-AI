/// <reference types="bun" />
/**
 * The structured reading in the reader's words (plan UX, A9; section 26): every code the API sends has a sentence in Spanish
 * and in English, a code this page does not know is left out (never shown raw), a missing parameter leaves the sentence out
 * rather than with a gap, and no template says what the plan forbids - certainty ("seguro", "fijo", "garantizado") or value.
 */
import { afterEach, describe, expect, test } from "bun:test";
import { setLocale, type Locale } from "@/lib/i18n";
import enMatch from "@/locales/en/match.json";
import esMatch from "@/locales/es/match.json";
import type { ReadingFact } from "@/lib/api/v1/types_reading";
import CODES from "./codes.json";
import type { MatchReading } from "@/lib/api/v1/types_reading";
import {
  factText as written,
  inItsCountry,
  READING_CODES,
  writtenCodes,
  withNoForecast,
} from "./text";

/** Intl writes «52 %» with a no-break space: compared as a plain one. */
const factText = (fact: ReadingFact): string | null =>
  written(fact)?.replace(/[\u00a0\u202f]/g, " ") ?? null;

setLocale("es");
afterEach(() => setLocale("es"));

const f = (code: string, params: ReadingFact["params"], ref = "packet:x"): ReadingFact => ({
  code,
  params,
  ref,
});

/** One fact of every code, with the parameters the API sends. */
const SAMPLES: ReadingFact[] = [
  f("match_intro", { competition: "Liga BetPlay", round: "Fecha 17", neutral: true }),
  f("match_kind", { kind: "final" }),
  f("expected_result", {
    outcome: "away",
    team: "Millonarios",
    probability: 0.523,
    calibrated: false,
  }),
  f("forecast_missing", { reason: "no_forecast_yet" }),
  f("stakes_zone", { side: "home", team: "Nacional", rank: 3, zone: "title" }),
  f("stakes_gap_up", { side: "home", team: "Nacional", gap: 1, zone: "title" }),
  f("stakes_gap_down", { side: "away", team: "Millonarios", gap: 4, zone: "relegation" }),
  f("stakes_pressure", { side: "away", team: "Millonarios", pressure: "title" }),
  f("first_leg", { home_goals: 1, away_goals: 2 }),
  f("tie_outlook", { ahead_from: 2, level_at: 1, home: "Nacional", away: "Millonarios" }),
  f("table_after", {
    result: "draw",
    home: "Nacional",
    home_points: 30,
    home_best: 2,
    home_worst: 4,
    away: "Millonarios",
    away_points: 31,
    away_best: 1,
    away_worst: 1,
  }),
  f("rest_days", { side: "home", team: "Nacional", days: 3, matches_14d: 4, at_most: true }),
  f("next_match", { side: "home", team: "Nacional", days: 3.5, competition: "Copa Libertadores" }),
  f("form", {
    side: "home",
    team: "Nacional",
    sequence: "WWDLW",
    n: 5,
    ppg: 2,
    goals_for: 1.8,
    goals_against: 1,
  }),
  f("venue_record", { side: "home", team: "Nacional", n: 4, wins: 3, draws: 1, losses: 0 }),
  f("xg", { side: "home", team: "Nacional", xg_for: 1.71, xg_against: 1.02, n: 9 }),
  f("streak_unbeaten", { side: "home", team: "Nacional", n: 5 }),
  f("streak_winless", { side: "away", team: "Millonarios", n: 4 }),
  f("h2h", {
    n: 8,
    n_effective: 2.4,
    home: "Nacional",
    home_wins: 2,
    draws: 3,
    away: "Millonarios",
    away_wins: 3,
  }),
  f("top_scorer", {
    side: "home",
    team: "Nacional",
    player: "Dorlan Pabón",
    goals: 7,
    minutes: 900,
  }),
  f("key_absences", {
    side: "home",
    team: "Nacional",
    count: 4,
    players: ["A. Uno", "B. Dos", "C. Tres"],
  }),
  f("market_unpriced", {}),
  f("market_favourite", { outcome: "home", team: "Nacional", probability: 0.412, bookmakers: 11 }),
  f("market_moved", { outcome: "home", team: "Nacional", opening: 0.352, now: 0.318 }),
  f("market_total", { outcome: "over", line: "2.5", probability: 0.585 }),
  f("no_context_yet", {}),
  f("lineups_unconfirmed", {}),
  f("short_rest", { side: "home", team: "Nacional" }),
  f("rest_disadvantage", { side: "home", team: "Nacional" }),
  f("contradictory_news", { count: 2 }),
  f("rumours", { count: 1 }),
  f("no_external_info", {}),
  f("h2h_weak", { n: 2, n_effective: 0.8 }),
  f("data_not_fit", {}),
  f("not_checked", { blocks: ["stats", "lineups"] }),
  f("uncalibrated", { markets: ["1X2", "BTTS"] }),
  f("none_found", {}),
  f("description_only", {}),
  f("likely", {
    market: "OU",
    outcome: "over",
    team: null,
    line: "2.5",
    probability: 0.62,
    calibrated: true,
  }),
  f("no_forecast", { reason: "quarantined" }),
  f(
    "value_pick",
    {
      market: "1X2",
      selection: "Home",
      line: 0,
      home: "Nacional",
      away: "Millonarios",
      p_model: 0.523,
      p_market: 0.452,
    },
    "pick:7",
  ),
  f(
    "value_price",
    {
      market: "1X2",
      selection: "Home",
      line: 0,
      home: "Nacional",
      away: "Millonarios",
      odds: 2.31,
      fair_market: 2.21,
      fair_model: 1.91,
      taken: false,
    },
    "pick:7",
  ),
];

function strings(node: unknown): string[] {
  if (typeof node === "string") return [node];
  if (node && typeof node === "object") return Object.values(node).flatMap(strings);
  return [];
}

describe("every code has its sentence", () => {
  test("the codes the page writes are the API's (codes.json, which a backend test holds to fbi.api.services.reading)", () => {
    expect([...writtenCodes()].sort()).toEqual([...CODES].sort());
    expect(READING_CODES).toEqual(CODES);
    expect(new Set(SAMPLES.map((s) => s.code))).toEqual(new Set(CODES));
  });

  for (const locale of ["es", "en"] as const satisfies readonly Locale[]) {
    test(`a sentence for every code in ${locale}, with no placeholder left and no raw code`, () => {
      setLocale(locale);
      for (const sample of SAMPLES) {
        const text = factText(sample);
        expect(text, sample.code).toBeTruthy();
        expect(text ?? "", sample.code).not.toMatch(/[{}]|match\.facts|undefined|null|NaN/);
        if (sample.code.includes("_")) expect(text ?? "", sample.code).not.toContain(sample.code);
      }
    });
  }
});

describe("what the sentences say", () => {
  test("a derby or a clásico is called by its name, alone or besides what kind of match it is (UX-412)", () => {
    const derby = {
      rivalry: "derby",
      rivalry_es: "el derbi sevillano",
      rivalry_en: "the Seville derby",
    };
    const clasico = {
      rivalry: "classic",
      rivalry_es: "el clásico del fútbol español",
      rivalry_en: "El Clásico",
    };
    const kind = (is: string, named = {}) => factText(f("match_kind", { kind: is, ...named }));
    expect(kind("derby", derby)).toBe(
      "Es el derbi sevillano: la historia del cruce no cambia las probabilidades.",
    );
    expect(kind("classic", clasico)).toBe(
      "Es el clásico del fútbol español: la historia del cruce no cambia las probabilidades.",
    );
    expect(kind("final", clasico)).toBe("Es una final. Además, es el clásico del fútbol español.");
    expect(kind("friendly", derby)).toBe(
      "Es un amistoso: rotaciones probables y poco en juego. Además, es el derbi sevillano.",
    );
    expect(kind("final")).toBe("Es una final.");
    // the name is what makes it one: two clubs of a city, without a name in the list, are an ordinary match
    expect([kind("derby"), kind("classic"), kind("super_cup", derby)]).toEqual([null, null, null]);
    setLocale("en");
    expect(kind("classic", clasico)).toBe(
      "It is El Clásico: the history of the fixture does not change the probabilities.",
    );
    expect(kind("knockout", derby)).toBe("It is a knockout match. It is also the Seville derby.");
  });

  test("the round of the match intro reads as the header reads it, never the provider's English", () => {
    const intro = f("match_intro", { competition: "La Liga", round: "Regular Season - 12" });
    expect(factText(intro)).toBe("Partido de La Liga (Fecha 12).");
    expect(factText(intro)).not.toContain("Regular Season");
    expect(
      factText(f("match_intro", { competition: "Liga BetPlay", round: "Clausura - 11" })),
    ).toBe("Partido de Liga BetPlay (Clausura · Fecha 11).");
    expect(factText(f("match_intro", { competition: "La Liga" }))).toBe("Partido de La Liga.");
    // IA-294: the matchday as `match_day`, with its stage when there is one
    expect(factText(f("match_intro", { competition: "La Liga", match_day: 15 }))).toBe(
      "Partido de La Liga (Fecha 15).",
    );
    expect(
      factText(f("match_intro", { competition: "Liga BetPlay", match_day: 5, stage: "Clausura" })),
    ).toBe("Partido de Liga BetPlay (Clausura · Fecha 5).");
    setLocale("en");
    expect(factText(intro)).toBe("A La Liga match (Matchday 12).");
  });

  test("with no forecast, the risks do not say that the forecast is all there is (UX-637)", () => {
    const risk = f("no_context_yet", {});
    const said = (summary: ReadingFact[]) => {
      const reading = {
        sections: [
          { key: "summary", facts: summary },
          { key: "risks", facts: [risk] },
        ],
      } as unknown as MatchReading;
      return factText(withNoForecast(reading).sections[1]!.facts[0]!);
    };
    const none = "PrediGol todavía no reunió los datos de este partido.";
    expect(said([f("forecast_missing", { reason: "no_forecast_yet" })])).toBe(none);
    expect(said([f("no_forecast", { reason: "no_forecast_yet" })])).toBe(none);
    expect(said([])).toBe(
      "PrediGol todavía no reunió los datos de este partido: por ahora solo tiene el pronóstico.",
    );
    expect(risk.params).toEqual({});
  });

  test("a country's cup is named as the header of its match names it, once its country is known (UX-399)", () => {
    // as production sent them on 23-dec-2026: «Emir Cup» (Qatar), «Cup» (Egypt) and «Super Cup» (Saudi Arabia)
    const emir = f("match_intro", { competition: "Emir Cup", round: null, neutral: null });
    expect(factText(emir)).toBe("Partido de Emir Cup.");
    const reading = {
      fixture_id: 7158472,
      sections: [
        { key: "summary", facts: [emir, f("forecast_missing", { reason: "no_forecast_yet" })] },
        { key: "risks", facts: [f("no_context_yet", {})] },
      ],
    } as unknown as MatchReading;
    const named = inItsCountry(reading, "Qatar");
    expect(factText(named.sections[0]!.facts[0]!)).toBe("Partido de Copa del Emir.");
    // only the fact that names the competition changes, and the answer it was given stays as it came
    expect(named.sections[0]!.facts[1]).toBe(reading.sections[0]!.facts[1]!);
    expect(named.sections[1]).toEqual(reading.sections[1]!);
    expect(emir.params).toEqual({ competition: "Emir Cup", round: null, neutral: null });
    expect(inItsCountry(reading, null)).toBe(reading);
    expect(
      inItsCountry({ ...reading, sections: [reading.sections[1]!] }, "Qatar").sections,
    ).toEqual([reading.sections[1]!]);
    const of = (competition: string, country: string, more: ReadingFact["params"] = {}) =>
      factText(f("match_intro", { competition, competition_country: country, ...more }));
    expect(of("Cup", "Egypt")).toBe("Partido de Copa de Egipto.");
    expect(of("Super Cup", "Saudi-Arabia", { round: "Final" })).toBe(
      "Partido de Supercopa de Arabia Saudí (Final).",
    );
    // a competition with a name of its own keeps it, and so does one whose country the dictionary does not have
    expect(of("Premier League", "England")).toBe("Partido de Premier League.");
    expect(of("Cup", "Atlantis")).toBe("Partido de Cup.");
    setLocale("en");
    expect(of("Emir Cup", "Qatar")).toBe("A Amir Cup match.");
  });

  test("the result PrediGol expects, labelled when uncalibrated", () => {
    expect(factText(SAMPLES[2]!)).toBe(
      "PrediGol ve como resultado más probable la victoria de Millonarios (52 %, pronóstico preliminar).",
    );
    setLocale("en");
    expect(factText(SAMPLES[2]!)).toBe(
      "PrediGol sees a Millonarios win as the likeliest result (52%, preliminary estimate).",
    );
  });

  test("a calendar that is not whole says «a lo sumo»; a form in words, not in letters", () => {
    expect(factText(SAMPLES[11]!)).toBe(
      "Nacional llega con a lo sumo 3 días de descanso y 4 partidos en los últimos 14 días.",
    );
    expect(factText(SAMPLES[13]!)).toContain(
      "ganó 3, empató 1 y perdió 1 de sus últimos 5 partidos",
    );
    setLocale("en");
    expect(factText(SAMPLES[13]!)).toContain("won 3, drew 1 and lost 1 of their last 5 matches");
  });

  test("a record in words: only what there is, and one verb when it is always the same (UX-510)", () => {
    const form = (sequence: string) =>
      factText(
        f("form", { team: "Nacional", sequence, n: 5, ppg: 1, goals_for: 1, goals_against: 1 }),
      );
    expect(form("WWDWW")).toStartWith("Nacional ganó 4 y empató 1 de sus últimos 5 partidos:");
    expect(form("LLLLL")).toStartWith("Nacional perdió sus últimos 5 partidos:");
    expect(factText(SAMPLES.find((x) => x.code === "venue_record")!)).toBe(
      "En casa, Nacional ganó 3 y empató 1 de sus 4 partidos.",
    );
    setLocale("en");
    expect(form("LLLLL")).toStartWith("Nacional lost their last 5 matches:");
  });

  test("a count of one reads in the singular, never «1 partidos» or «1 empates» (plan Partidos y Match Center, A1)", () => {
    const one = [
      f("rest_days", { side: "home", team: "Nacional", days: 1, matches_14d: 1 }),
      f("h2h", {
        n: 1,
        n_effective: 0.4,
        home: "Nacional",
        home_wins: 1,
        draws: 1,
        away: "Millonarios",
        away_wins: 0,
      }),
      f("next_match", { side: "home", team: "Nacional", days: 1 }),
      f("form", { team: "Nacional", sequence: "W", n: 1, ppg: 3, goals_for: 2, goals_against: 0 }),
      f("venue_record", { side: "away", team: "Nacional", n: 1, wins: 1, draws: 0, losses: 0 }),
      f("xg", { team: "Nacional", xg_for: 1.2, xg_against: 0.8, n: 1 }),
      f("streak_unbeaten", { team: "Nacional", n: 1 }),
      f("top_scorer", { team: "Nacional", player: "Dorlan Pabón", goals: 1, minutes: 1 }),
      f("market_favourite", { outcome: "home", team: "Nacional", probability: 0.4, bookmakers: 1 }),
      f("h2h_weak", { n: 1, n_effective: 0.2 }),
      f("table_after", {
        result: "home_win",
        home: "Nacional",
        home_points: 1,
        home_best: 1,
        home_worst: 1,
        away: "Millonarios",
        away_points: 0,
        away_best: 2,
        away_worst: 2,
      }),
    ].map(factText);
    expect(one).toEqual([
      "Nacional llega con 1 día de descanso y 1 partido en los últimos 14 días.",
      "Cara a cara (90 minutos): 1 partido, 1 victoria de Nacional, 1 empate y 0 de Millonarios.",
      "Nacional vuelve a jugar en 1 día.",
      "Nacional ganó su último partido: 2,0 goles a favor y 0,0 en contra por partido.",
      "Fuera, Nacional ganó su único partido.",
      "Nacional crea ocasiones para 1,20 goles por partido y permite 0,80, en 1 partido con estadísticas.",
      "Nacional suma 1 partido sin perder.",
      "Nacional: Dorlan Pabón lleva 1 gol en 1 minuto de los últimos partidos.",
      "Para 1 casa, lo más probable es la victoria de Nacional: 40 %.",
      "El cara a cara dice poco: 1 partido, con poco peso para este partido.",
      "Si gana Nacional: Nacional sumaría 1 punto (puesto 1.º) y Millonarios, 0 (puesto 2.º).",
    ]);
    for (const text of one) {
      expect(text ?? "").not.toMatch(
        /\b1 (partidos|empates|victorias|días|goles|minutos|casas|puntos)\b/,
      );
    }
    setLocale("en");
    expect(factText(f("rest_days", { team: "Nacional", days: 1, matches_14d: 1 }))).toBe(
      "Nacional comes in with 1 day of rest and 1 match in the last 14 days.",
    );
    expect(
      factText(
        f("h2h", {
          n: 1,
          home: "Nacional",
          home_wins: 1,
          draws: 0,
          away: "Millonarios",
          away_wins: 0,
        }),
      ),
    ).toBe(
      "Head to head (90 minutes): 1 meeting, 1 win for Nacional, 0 draws and 0 for Millonarios.",
    );
  });

  test("and the plural stays the plural, with decimals for days", () => {
    expect(factText(SAMPLES[12]!)).toBe("Nacional vuelve a jugar en 3,5 días (Copa Libertadores).");
    expect(factText(SAMPLES[18]!)).toBe(
      "Cara a cara (90 minutos): 8 partidos, 2 victorias de Nacional, 3 empates y 3 de Millonarios.",
    );
    expect(factText(SAMPLES[19]!)).toBe(
      "Nacional: Dorlan Pabón lleva 7 goles en 900 minutos de los últimos partidos.",
    );
  });

  test("the head to head has no «efectivos» for the reader: the effective count stays in the API", () => {
    for (const locale of ["es", "en"] as const) {
      setLocale(locale);
      expect(SAMPLES[32]!.code).toBe("h2h_weak");
      for (const text of [factText(SAMPLES[18]!), factText(SAMPLES[32]!)]) {
        expect(text ?? "").not.toMatch(/efectiv|effective|2,4|2\.4|0,8|0\.8/);
      }
    }
    for (const s of strings({ es: esMatch.facts, en: enMatch.facts })) {
      expect(s).not.toContain("n_effective");
      expect(s).not.toMatch(/efectivos|effective\)/);
    }
  });

  test("the bookmakers: implied probability, its move, never a price or a name", () => {
    expect(factText(SAMPLES[22]!)).toBe(
      "Para 11 casas, lo más probable es la victoria de Nacional: 41 %.",
    );
    expect(factText(SAMPLES[23]!)).toBe(
      "Desde que salieron las cuotas, la victoria de Nacional pasó de 35 % a 32 %.",
    );
  });

  test("risks say how many, never what; a list of names ends in «y»", () => {
    expect(factText(SAMPLES[30]!)).toBe("Hay 1 rumor sin confirmar: no cuenta como hecho.");
    expect(factText(SAMPLES[29]!)).toBe("Hay 2 informaciones contradictorias sobre el partido.");
    expect(factText(SAMPLES[20]!)).toBe(
      "Bajas importantes de Nacional: A. Uno, B. Dos y C. Tres y 1 más.",
    );
    expect(factText(SAMPLES[34]!)).toBe(
      "No pudimos comprobar: las estadísticas y las alineaciones.",
    );
  });

  test("why there is value: the probability of each, the gap in whole points, the price against the fair price of each", () => {
    expect(factText(SAMPLES[40]!)).toBe(
      "Gana Nacional: PrediGol le da 52 % de probabilidad y el mercado, 45 % (diferencia de 7 puntos porcentuales).",
    );
    expect(factText(SAMPLES[41]!)).toBe(
      "Gana Nacional: la mejor cuota ahora es 2,31. La cuota justa del mercado es 2,21 y la cuota según PrediGol, 1,91.",
    );
    setLocale("en");
    expect(factText(SAMPLES[40]!)).toBe(
      "Nacional to win: PrediGol gives it a 52% probability and the market, 45% (a gap of 7 percentage points).",
    );
  });

  test("a pick already taken says the price it was taken at; a missing fair price leaves its clause out", () => {
    const price = (extra: ReadingFact["params"]) =>
      f(
        "value_price",
        { market: "OU", selection: "Over", line: 2.5, home: "A", away: "B", odds: 1.95, ...extra },
        "pick:9",
      );
    expect(factText(price({ taken: true, fair_market: null, fair_model: null }))).toBe(
      "Más de 2,5 goles: la cuota con la que se tomó fue 1,95.",
    );
    expect(factText(price({ taken: true, fair_market: null, fair_model: 1.8 }))).toBe(
      "Más de 2,5 goles: la cuota con la que se tomó fue 1,95. La cuota según PrediGol es 1,80.",
    );
    expect(factText(price({ taken: false, fair_market: 2, fair_model: null }))).toBe(
      "Más de 2,5 goles: la mejor cuota ahora es 1,95. La cuota justa del mercado es 2,00.",
    );
  });

  test("the gap is the difference of the two percentages shown, and never a negative or a zero one", () => {
    const pick = (p_model: number, p_market: number) =>
      f(
        "value_pick",
        { market: "BTTS", selection: "Yes", line: 0, home: "A", away: "B", p_model, p_market },
        "pick:9",
      );
    expect(factText(pick(0.285, 0.275))).toContain("(diferencia de 1 punto porcentual)");
    expect(factText(pick(0.5, 0.5))).not.toContain("diferencia");
    expect(factText(pick(0.48, 0.5))).not.toContain("diferencia");
  });

  test("an unknown code or a missing parameter: no sentence at all", () => {
    expect(
      factText(f("value_pick", { market: "1X2", selection: "Home", p_model: 0.5 })),
    ).toBeNull();
    expect(factText(f("value_price", { market: "1X2", selection: "Home", odds: null }))).toBeNull();
    expect(factText(f("a_code_from_the_future", { x: 1 }))).toBeNull();
    expect(factText(f("expected_result", { outcome: "home", probability: 0.5 }))).toBeNull();
    expect(factText(f("stakes_pressure", { team: "Nacional", pressure: "unknown" }))).toBeNull();
    expect(factText(f("not_checked", { blocks: ["nothing_we_know"] }))).toBeNull();
    expect(factText(f("form", { team: "Nacional" }))).toBeNull();
    expect(factText(f("rumours", { count: 0 }))).toBeNull();
  });
});

describe("the contracts of Intelligence of 11-dic-2026: the recent scorer and the places of the table", () => {
  test("IA-349: the goals of the latest matches, said as such - never a season's, never «máximo goleador»", () => {
    const recent = factText(
      f("top_scorer", {
        team: "Nacional",
        player: "Dorlan Pabón",
        goals: 4,
        minutes: 707,
        matches: 8,
      }),
    );
    expect(recent).toBe("Nacional: Dorlan Pabón lleva 4 goles en 8 partidos recientes.");
    expect(
      factText(f("top_scorer", { team: "Nacional", player: "Dorlan Pabón", goals: 2, matches: 1 })),
    ).toBe("Nacional: Dorlan Pabón lleva 2 goles en 1 partido reciente.");
    // a fact read before IA-349 (no `matches`) still says they are the latest matches' goals
    expect(
      factText(
        f("top_scorer", { team: "Nacional", player: "Dorlan Pabón", goals: 3, minutes: 707 }),
      ),
    ).toBe("Nacional: Dorlan Pabón lleva 3 goles en 707 minutos de los últimos partidos.");
    for (const s of strings({ facts: esMatch.facts })) expect(s).not.toMatch(/máximo goleador/i);
    setLocale("en");
    expect(
      factText(f("top_scorer", { team: "Nacional", player: "Dorlan Pabón", goals: 4, matches: 8 })),
    ).toBe("Nacional: Dorlan Pabón has 4 goals in 8 recent matches.");
  });

  test("with the concrete place (FBI_CONTEXT_PLACES on) the sentence names it, as the chronicle does", () => {
    expect(
      factText(f("stakes_zone", { team: "Sevilla", rank: 5, zone: "europe", place: "uel" })),
    ).toBe("Sevilla (5.º) está en puestos de Europa League.");
    expect(
      factText(
        f("stakes_gap_up", { team: "Blackburn", gap: 1, zone: "promotion", place: "playoff" }),
      ),
    ).toBe("Blackburn está a 1 punto de los puestos de playoff de ascenso.");
    expect(
      factText(f("stakes_gap_up", { team: "Twente", gap: 3, zone: "europe", place: "playoff" })),
    ).toBe("Twente está a 3 puntos de los puestos de playoff por una plaza internacional.");
    expect(
      factText(
        f("stakes_gap_up", { team: "Al Ain", gap: 3, zone: "europe", place: "continental" }),
      ),
    ).toBe("Al Ain está a 3 puntos de las plazas internacionales.");
    expect(
      factText(
        f("stakes_gap_down", {
          team: "Amarante",
          gap: 2,
          zone: "relegation",
          place: "relegation_playoff",
        }),
      ),
    ).toBe("Amarante le saca 2 puntos a los puestos de playoff de permanencia.");
    // UX-325: no distance is a tie, as the chronicle says it (Al-Nassr and Colchester in production on 15-dic)
    expect(
      factText(f("stakes_gap_up", { team: "Al-Nassr", gap: 0, zone: "title", place: "title" })),
    ).toBe("Al-Nassr está igualado a puntos con la zona de título.");
    expect(
      factText(
        f("stakes_gap_down", {
          team: "Colchester",
          gap: 0,
          zone: "relegation",
          place: "relegation",
        }),
      ),
    ).toBe("Colchester está igualado a puntos con los puestos de descenso directo.");
    expect(
      factText(f("stakes_pressure", { team: "Sevilla", pressure: "europe", place: "ucl" })),
    ).toBe("Sevilla pelea por los puestos de Champions League.");
  });

  test("a place that is not of the fact's zone, or one the page does not know, keeps the zone's sentence", () => {
    expect(
      factText(f("stakes_zone", { team: "Sevilla", rank: 5, zone: "europe", place: "relegation" })),
    ).toBe("Sevilla (5.º) está en la zona de plazas internacionales.");
    expect(
      factText(f("stakes_zone", { team: "Sevilla", rank: 5, zone: "europe", place: "mars_cup" })),
    ).toBe("Sevilla (5.º) está en la zona de plazas internacionales.");
    // the leader keeps «zona de título»: the title is no place with words of its own
    expect(
      factText(f("stakes_zone", { team: "Nacional", rank: 1, zone: "title", place: "title" })),
    ).toBe("Nacional (1.º) está en la zona de título.");
    // a side fighting relegation fights NOT to go down: its place never turns it into «pelea por los puestos de descenso»
    expect(
      factText(
        f("stakes_pressure", { team: "Watford", pressure: "relegation", place: "relegation" }),
      ),
    ).toBe("Watford pelea por no descender.");
  });

  test("the zone of the own tournament's next phase (Primera A, Liga MX, MLS) has its words, and its pressure too", () => {
    expect(factText(f("stakes_zone", { team: "Bucaramanga", rank: 2, zone: "playoff" }))).toBe(
      "Bucaramanga (2.º) está en la zona de clasificación a la siguiente fase.",
    );
    expect(factText(f("stakes_gap_up", { team: "Millonarios", gap: 2, zone: "playoff" }))).toBe(
      "Millonarios está a 2 puntos de la zona de clasificación a la siguiente fase.",
    );
    expect(factText(f("stakes_pressure", { team: "Pumas", pressure: "playoff" }))).toBe(
      "Pumas pelea por clasificar a la siguiente fase.",
    );
  });

  test("in English", () => {
    setLocale("en");
    expect(
      factText(f("stakes_zone", { team: "Sevilla", rank: 5, zone: "europe", place: "uel" })),
    ).toBe("Sevilla (5) is in the Europa League places.");
    expect(
      factText(
        f("stakes_gap_down", { team: "Watford", gap: 1, zone: "relegation", place: "relegation" }),
      ),
    ).toBe("Watford is 1 point clear of the automatic relegation places.");
    expect(factText(f("stakes_zone", { team: "Pumas", rank: 7, zone: "playoff" }))).toBe(
      "Pumas (7) is in the next-phase qualification zone.",
    );
  });
});

describe("what the templates never say (plan section 26)", () => {
  const CERTAINTY_ES =
    /\b(seguro|segura|fijo|fija|garantizad[oa]s?|asegurad[oa]s?|ganancia|ganar[áa])\b/i;
  const CERTAINTY_EN = /\b(sure|surely|guaranteed|lock|profit|will win)\b/i;
  test("the words of «Por qué hay valor» promise nothing, in either language", () => {
    for (const s of strings(esMatch.understand)) expect(s).not.toMatch(CERTAINTY_ES);
    for (const s of strings(enMatch.understand)) expect(s).not.toMatch(CERTAINTY_EN);
  });

  const VETOED_ES = /\b(seguro|segura|fijo|fija|garantizad[oa]s?|valor|apuesta)\b/i;
  const VETOED_EN = /\b(sure|guaranteed|value|lock|bet)\b/i;
  test("no certainty and no value in Spanish", () => {
    for (const s of strings({
      facts: esMatch.facts,
      block: esMatch.readingBlock,
      post: esMatch.postmatch,
    }))
      expect(s).not.toMatch(VETOED_ES);
  });
  test("no certainty and no value in English", () => {
    for (const s of strings({
      facts: enMatch.facts,
      block: enMatch.readingBlock,
      post: enMatch.postmatch,
    }))
      expect(s).not.toMatch(VETOED_EN);
  });
});

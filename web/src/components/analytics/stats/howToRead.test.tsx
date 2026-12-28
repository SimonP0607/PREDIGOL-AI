/// <reference types="bun" />
/**
 * AP-T03: the sentences «Cómo leerlo» of a team's charts are written from the contract's figures (C-13, the backend's own fixture),
 * in words, with no method names and no «p63»; the review of the 14 checks stays true (texts of 12 px, a table for each chart).
 */
import { afterEach, describe, expect, test } from "bun:test";
import { readFileSync, readdirSync } from "node:fs";
import { join } from "node:path";
import { renderToStaticMarkup } from "react-dom/server";
import { setLocale } from "@/lib/i18n";
import type { Pulse, StatsProfile, TeamBody } from "@/lib/api/v1/types_stats";
import { present } from "@/lib/api/v1/types_intelligence";
import { readingSentence, reviewProblems } from "../evidence";
import { READER_REVIEW } from "../readerReview";
import preview from "./fixtures/c13_preview.json";
import player from "./fixtures/c13_player.json";
import type { PlayerBody } from "@/lib/api/v1/types_stats";
import {
  comparePlayersReading,
  compareRadarReading,
  figurePlace,
  lastFiveReading,
  minutesReading,
  playerReading,
  scatterReading,
  together,
  halvesReading,
  intervalsReading,
  performanceReading,
  placeInWords,
  pulseReading,
  radarReading,
  slotWords,
  standsOut,
  statesReading,
  survivalReading,
  trendsReading,
  xgReading,
  xgPoint,
} from "./howToRead";
import { banded } from "./format";
import { PercentileBars } from "./PercentileBars";
import { RadarBars } from "./RadarBars";
import { XgLine } from "./SmallCharts";

afterEach(() => setLocale("es"));

const body = (preview as unknown as StatsProfile).entities[0]!.team as TeamBody;
const name = body.team.name;
const said = (r: { sentence: string }) => r.sentence;

describe("the place in its league, in words", () => {
  test("better, worse and the middle", () => {
    setLocale("es");
    expect(placeInWords(63)).toBe("mejor que el 63\u00a0% de su liga");
    expect(placeInWords(20)).toBe("peor que el 80\u00a0% de su liga");
    expect(placeInWords(50)).toBe("justo en la mitad de su liga");
    // where the page already says against whom (UX-505)
    expect(placeInWords(63, true)).toBe("mejor que el 63\u00a0%");
    expect(placeInWords(20, true)).toBe("peor que el 80\u00a0%");
    setLocale("en");
    expect(placeInWords(63)).toBe("better than 63\u00a0% of its league");
  });

  test("the bins of the pulse are said as minutes, the added time as added time", () => {
    setLocale("es");
    expect(slotWords("46-50")).toBe("los minutos 46–50");
    expect(slotWords("45+")).toBe("el tiempo añadido del primer tiempo");
    expect(slotWords("90+")).toBe("el tiempo añadido del segundo tiempo");
  });

  test("a percentile bar says it in words, never as «p63», and turns a less-is-better figure round", () => {
    setLocale("es");
    const html = renderToStaticMarkup(<PercentileBars figures={body.figures} />);
    expect(html).toMatch(
      /mejor que el \d+ % de su liga|peor que el \d+ % de su liga|mitad de su liga/,
    );
    expect(html).not.toMatch(/>p\d+</);
  });
});

describe("the sentences of the team's charts come from the contract", () => {
  test("every chart with data has a sentence; the ones that go beside a rival's say whose it is", () => {
    setLocale("es");
    const n = body.record.matches;
    const named = [
      performanceReading(name, body.figures, n, 18),
      body.states && present(body.states) ? statesReading(name, present(body.states)!) : null,
      present(body.pulse_for)
        ? pulseReading(name, present(body.pulse_for)!, present(body.pulse_against))
        : null,
      present(body.survival) ? survivalReading(name, present(body.survival)!) : null,
      radarReading(name, body.radar, n),
    ].filter((x): x is NonNullable<typeof x> => x !== null);
    // one team at a time: its page, or the one chosen over the chart of a match (UX-511)
    const own = [
      present(body.intervals) ? intervalsReading(name, present(body.intervals)!) : null,
      present(body.halves) ? halvesReading(name, present(body.halves)!) : null,
    ].filter((x): x is NonNullable<typeof x> => x !== null);
    expect(named.length + own.length).toBeGreaterThanOrEqual(5);
    for (const s of named) expect(readingSentence(s)).toContain(name);
    for (const s of [...named, ...own]) {
      expect(s.kind).toBe("text");
      expect(s.sentence).not.toMatch(/\\bp\\d{2}\\b|bootstrap|Kaplan|pulso-v|API-Football/i);
      expect(s.sentence).not.toMatch(/undefined|NaN|\\{[a-z]+\\}/);
    }
  });

  /** A pulse of five-minute stretches: the index of each and the low end of its band. */
  const pulseOf = (bins: Array<[string, number, number]>): Pulse =>
    ({
      subject: "goles_a_favor",
      matches: 8,
      bins: bins.map(([label, index, low]) => ({
        label,
        start: Number.parseInt(label, 10),
        index,
        low,
        high: index * 2,
      })),
    }) as unknown as Pulse;

  test("a stretch stands out only when the whole of its band is above the league, with the ones beside it (UX-505)", () => {
    const bins: Array<[string, number, number]> = [
      ["60-65", 121, 61],
      ["65-70", 158, 102],
      ["70-75", 200, 117],
      ["75-80", 195, 105],
      ["80-85", 145, 65],
    ];
    expect(standsOut(pulseOf(bins))).toEqual({ from: 65, to: 80 });
    expect(standsOut(pulseOf([["60-65", 180, 61]]))).toBeNull();
    // one goal in the added time was «un 397 % más de goles que la media de su liga»
    expect(standsOut(pulseOf([["90+", 497, 120]]))).toBeNull();
  });

  test("the pulse says from what minute to what minute, or that nothing is out of the ordinary, and its sample", () => {
    setLocale("es");
    const good = pulseOf([
      ["65-70", 158, 102],
      ["70-75", 200, 117],
    ]);
    const flat = pulseOf([["0-5", 75, 23]]);
    expect(said(pulseReading("Leeds", good, null))).toBe(
      "Leeds marca más que la media de su liga entre los minutos 65 y 75. Con 8 partidos.",
    );
    expect(said(pulseReading("Leeds", flat, good))).toBe(
      "Leeds recibe más goles que la media de su liga entre los minutos 65 y 75. Con 8 partidos.",
    );
    expect(said(pulseReading("Leeds", flat, flat))).toBe(
      "Leeds va al ritmo de su liga todo el partido: ningún tramo se sale de lo normal. Con 8 partidos.",
    );
  });

  test("a sample under five matches is said to be an anecdote", () => {
    setLocale("es");
    const r = halvesReading(name, { ...present(body.halves)!, matches_with_data: 3 });
    expect(r.sentence).toContain("Son pocos partidos (3)");
    expect(r.n).toBeLessThan(r.minSample);
  });

  test("the xG sentence needs xG: a league without it has none, so no chart is drawn", () => {
    setLocale("es");
    const none = body.series.map((p) => ({ ...p, xg_for_avg5: null, xg_against_avg5: null }));
    expect(xgPoint(none as never)).toBeNull();
    expect(xgReading(name, none as never)).toBeNull();
  });

  test("English reads in English", () => {
    setLocale("en");
    const s = said(radarReading(name, body.radar, body.record.matches));
    // the sample has every aspect in the same place: said once (UX-511)
    expect(s).toBe(`${name}, in every aspect: right in the middle of its league.`);
    const axes = body.radar.map((a, i) => ({ ...a, percentile: i === 0 ? 90 : 40 }));
    const apart = said(radarReading(name, axes as never, body.record.matches));
    expect(apart).toMatch(/^The strongest of .+better than 90\u00a0% of its league\. The lowest: /);
    expect(apart).not.toMatch(/mejor|peor/);
  });

  test("the trends name what differs most from the league, with its sample", () => {
    setLocale("es");
    // one match of the ten, or two as favourite, do not stand out: «en el 100 % de sus 1 partidos» (UX-559)
    const one = { ...body.trends.items[0]!, key: "corners_over_9_5", hits: 1, n: 1, pct: 100 };
    const far = { ...one, league_pct: 22, deviation_pts: 78 };
    expect(trendsReading(name, [far], 10)).toBeNull();
    expect(trendsReading(name, [{ ...far, n: 4 }], 4)).toBeNull();
    expect(trendsReading(name, [{ ...far, n: 5 }], 10)).not.toBeNull();
    expect(trendsReading(name, [{ ...far, n: 5 }], 16)).toBeNull();
    const r = trendsReading(name, body.trends.items, body.record.matches);
    if (r)
      expect(r.sentence).toMatch(
        /«.+», en el \d+\u00a0% de sus \d+ partidos; en la liga, en el \d+\u00a0%\.$/,
      );
  });
});

const pl = (player as unknown as StatsProfile).entities[0]!.player as PlayerBody;

describe("the sentences of a player's charts and of the comparisons", () => {
  test("a player against his position, in words, with the 90 minutes behind it", () => {
    setLocale("es");
    const r = playerReading(pl, "delantero");
    expect(r.sentence).toContain(pl.player.name);
    // against whom is said once, at the start of the sentence (UX-511)
    expect(r.sentence).toContain("entre los de su puesto (delantero)");
    expect(r.sentence).toMatch(/mejor que el \d+ %|peor que el \d+ %|en la mitad/);
    expect(r.sentence).not.toMatch(/\bp\d{2}\b|undefined|NaN|de su liga/);
    expect(r.minSample).toBe(Math.ceil(pl.min_nineties));
  });

  test("few minutes played are said to be an anecdote", () => {
    setLocale("es");
    const r = playerReading({ ...pl, nineties: 1.2, min_nineties: 5 }, "medio");
    expect(r.sentence).toContain("Pocos minutos jugados (1 partido completo)");
    expect(r.n).toBeLessThan(r.minSample);
  });

  test("the last five say the values the server sent and their mean", () => {
    setLocale("es");
    const metric = pl.last5[0]!.values[0]!.key;
    const r = lastFiveReading(pl.player.name, pl.last5, metric);
    expect(r.sentence).toContain(pl.player.name);
    expect(r.sentence).toMatch(/de media, [\d,]+/);
  });

  test("one match is said of one, and with nothing to say there is no anecdote (UX-562)", () => {
    setLocale("es");
    const strip = [
      { ...pl.last5[0]!, values: [{ key: "goals", value: 2 }] },
    ] as unknown as PlayerBody["last5"];
    expect(lastFiveReading("Careca", strip, "goals").sentence).toBe(
      "Careca, goles en su último partido: 2. Es un solo partido: tómalo como una anécdota, no como una tendencia.",
    );
    const none = [
      { ...pl.last5[0]!, values: [{ key: "goals", value: { missing_reason: "sin_datos" } }] },
    ] as unknown as PlayerBody["last5"];
    expect(lastFiveReading("Careca", none, "goals").sentence).toBe(
      "Careca: no hay cifra de goles en sus últimos partidos.",
    );
    const single = {
      ...pl,
      appearances: 1,
      starts: 1,
      recent_minutes: [{ ...pl.recent_minutes[0]!, minutes: 54 }],
    };
    expect(minutesReading(single).sentence).toStartWith(
      `${pl.player.name} ha jugado un partido en la temporada: 54 minutos.`,
    );
    const apart = {
      ...pl,
      nineties: 0.6,
      min_nineties: 5,
      figures: pl.figures.map((f) => ({
        ...f,
        percentile: { missing_reason: "muestra_insuficiente" },
        distribution: { missing_reason: "muestra_insuficiente" },
      })),
    } as unknown as PlayerBody;
    const r = playerReading(apart, "delantero");
    expect(r.sentence).toBe(
      `${pl.player.name}: todavía no hay cifras suficientes para compararlo con los de su puesto.`,
    );
    // under the minimum it is still told to be few («Pocos partidos»)
    expect(r.n < r.minSample).toBe(true);
    expect(comparePlayersReading(apart, apart).sentence).toEndWith(
      "todavía no hay cifras suficientes para compararlos.",
    );
    expect(banded(apart.figures)).toEqual([]);
    expect(banded(pl.figures).length).toBeGreaterThan(0);
  });

  test("minutes: starts of appearances and the sum of the last ones", () => {
    setLocale("es");
    const r = minutesReading(pl);
    expect(r.sentence).toContain(`titular en ${pl.starts} de ${pl.appearances} partidos`);
    expect(r.sentence).toContain(
      `sumó ${pl.recent_minutes.reduce((a, m) => a + m.minutes, 0)} minutos`,
    );
  });

  test("two teams: the aspect where they differ most; two players: the figure", () => {
    setLocale("es");
    const r = compareRadarReading(
      { name: "A", axes: body.radar },
      {
        name: "B",
        axes: body.radar.map((x) => ({ ...x, percentile: 100 - (x.percentile as number) })),
      },
      20,
    );
    expect(r.sentence).toMatch(/^A y B se parecen menos en /);
    const other = { ...pl, player: { ...pl.player, name: "Otro" } };
    const p = comparePlayersReading(pl, other);
    expect(p.sentence).toContain(pl.player.name);
    expect(p.sentence).toContain("Otro");
  });

  test("the scatter sentence needs both points", () => {
    setLocale("es");
    const pt = { player_id: 1, shots_per90: 3.456, on_target_pct: 41.6 };
    expect(scatterReading({ name: "A", point: pt }, { name: "B", point: null }, 10, 5)).toBeNull();
    expect(
      scatterReading(
        { name: "A", point: pt },
        { name: "B", point: { ...pt, shots_per90: 1 } },
        10,
        5,
      )!.sentence,
    ).toBe("A: 3,5 tiros por 90 minutos y 42\u00a0% al arco; B: 1,0 y 42\u00a0%.");
  });

  test("a figure's place is null when the server sent no percentile", () => {
    const f = { ...pl.figures[0]!, percentile: { missing_reason: "sin_datos" } } as never;
    expect(figurePlace(f)).toBeNull();
  });
});

describe("two teams of one match", () => {
  test("the readings of home and away are said one after the other and the smaller sample caps the level", () => {
    setLocale("es");
    const survival = present(body.survival)!;
    const a = survivalReading("Local", { ...survival, matches: 9 });
    const b = survivalReading("Visitante", { ...survival, matches: 3 });
    const both = together([a, b]);
    expect(both.sentence.startsWith("En la mitad de los partidos de Local ya hay un gol")).toBe(
      true,
    );
    expect(both.sentence).toContain("En la mitad de los partidos de Visitante ya hay un gol");
    expect(both.n).toBe(3);
    expect(both.minSample).toBe(5);
  });
});

describe("the review of the 14 checks stays true", () => {
  test("it is complete", () => {
    expect(reviewProblems(READER_REVIEW)).toEqual([]);
  });

  test("no text of the drawings is under 12 px", () => {
    const dir = join(import.meta.dir);
    const bad: string[] = [];
    for (const f of readdirSync(dir).filter((x) => /\.tsx$/.test(x) && !/\.test\./.test(x))) {
      const src = readFileSync(join(dir, f), "utf8");
      for (const m of src.matchAll(/fontSize[=:]\s*\{?\s*"?([\d.]+)/g))
        if (Number(m[1]) < 12) bad.push(`${f}: fontSize ${m[1]}`);
      if (/text-caption|text-\[(?:[0-9]|1[01])px\]/.test(src)) bad.push(`${f}: text under 12 px`);
    }
    expect(bad).toEqual([]);
  });

  test("the radar starts as bars, and each drawing keeps its table or list for a screen reader", () => {
    setLocale("es");
    const radar = renderToStaticMarkup(
      <RadarBars sides={[{ name, axes: body.radar, color: "red" }]} />,
    );
    expect(radar).toContain('aria-checked="true"');
    expect(radar).not.toMatch(/>p\d+</);
    const xg = renderToStaticMarkup(<XgLine series={body.series} />);
    expect(xg).toContain("<table");
  });
});

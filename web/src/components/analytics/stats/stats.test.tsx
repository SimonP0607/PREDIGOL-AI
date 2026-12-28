/// <reference types="bun" />
/**
 * Plan EA (EA-101): the statistics' components draw the contract's examples (the backend's own fixtures of C-13 and C-14, copied
 * here) without recomputing them, say why a value is missing, and show a model's figure only where the server sends one for the reader.
 */
import { afterEach, describe, expect, test } from "bun:test";
import { renderToStaticMarkup } from "react-dom/server";
import { setLocale } from "@/lib/i18n";
import type { Probability } from "@/lib/api/v1/types_intelligence";
import type {
  MarketProbs,
  StatsProfile,
  TeamBody,
  PlayerBody,
  TrendColumn,
  TrendRow,
} from "@/lib/api/v1/types_stats";
import preview from "./fixtures/c13_preview.json";
import player from "./fixtures/c13_player.json";
import probs from "./fixtures/c14_match.json";
import probsPrivate from "./fixtures/c14_match_private.json";
import { lineWindow } from "@/product/match/stats/lines";
import { FigurePairs } from "./FigurePairs";
import { PercentileBars } from "./PercentileBars";
import { RadarBars } from "./RadarBars";
import { PulseChart } from "./PulseChart";
import { numberFrom, roundTicks } from "./axes";
import { MirrorBins } from "./MirrorBins";
import { SurvivalCurve } from "./SurvivalCurve";
import { TrendMatrix, WilsonRow } from "./Trends";
import { DistributionRow } from "./PositionDistribution";
import { LastFive, StateBar } from "./SmallCharts";
import { figValue, goodness, missingText, toldAxes, toldMatrix, unmeasured } from "./format";
import {
  MarketCard,
  PROBABILITIES_REVIEW,
  TriMark,
} from "@/product/match/stats/ProbabilitiesPanel";
import { reviewProblems } from "@/components/analytics/evidence";

setLocale("es");
afterEach(() => setLocale("es"));

const profile = preview as unknown as StatsProfile;
const home = profile.entities[0]!.team as TeamBody;
const p = (player as unknown as StatsProfile).entities[0]!.player as PlayerBody;

describe("C-13 drawn", () => {
  test("percentile bars: every figure, its value and its percentile", () => {
    const html = renderToStaticMarkup(<PercentileBars figures={home.figures} />);
    expect(html).toContain("Goles esperados a favor");
    expect(html).toContain("Sin datos");
    expect(html.match(/<li/g)?.length).toBe(home.figures.length);
  });

  test("a value under the coverage says so, never a zero", () => {
    expect(missingText({ missing_reason: "sin_cobertura" })).toBe(
      "Su liga no lo registra lo suficiente",
    );
    expect(
      missingText({ missing_reason: "muestra_insuficiente", sample: 2, min_sample: 8 }),
    ).toContain("2 de 8");
  });

  test("a less-is-better figure turns its percentile round for its colour only", () => {
    const f = home.figures.find((x) => x.key === "goals_against")!;
    expect(goodness({ ...f, percentile: 20 })).toBe(80);
    expect(figValue({ ...f, value: 1.5 })).toBe("1,50");
  });

  test("two teams figure by figure: the figure's name is always there, and whose each value is (UX-351)", () => {
    const away = profile.entities[1]!.team as TeamBody;
    const html = renderToStaticMarkup(
      <FigurePairs
        keys={["goals_for", "xg_for", "not_a_figure"]}
        sides={[
          { name: "Local FC", color: "red", figures: home.figures },
          { name: "Visita FC", color: "blue", figures: away.figures },
        ]}
      />,
    );
    expect(html.match(/<li/g)?.length).toBe(2);
    expect(html).toContain("Goles esperados a favor");
    // on a phone the name has the whole line: beside the two values it had no width at all
    expect(html).toMatch(/col-span-2[^>]*>Goles a favor</);
    expect(html).not.toContain("truncate");
    expect(html.match(/Local FC: /g)?.length).toBe(2);
    expect(html.match(/Visita FC: /g)?.length).toBe(2);
  });

  test("a figure or an axis nobody has is not a row of dashes: a league without match figures (UX-557)", () => {
    const none = { missing_reason: "sin_datos" } as const;
    const lost = (body: TeamBody, keys: readonly string[]) =>
      body.figures.map((f) => (keys.includes(f.key) ? { ...f, value: none, percentile: none } : f));
    const away = profile.entities[1]!.team as TeamBody;
    const pairs = (h: TeamBody["figures"], a: TeamBody["figures"]) =>
      renderToStaticMarkup(
        <FigurePairs
          keys={["goals_for", "xg_for", "shots_for"]}
          sides={[
            { name: "Local FC", color: "red", figures: h },
            { name: "Visita FC", color: "blue", figures: a },
          ]}
        />,
      );
    const two = ["xg_for", "shots_for"];
    expect(pairs(lost(home, two), lost(away, two)).match(/<li/g)).toHaveLength(1);
    // one of the two has it: the row stays, and says who does not
    const one = pairs(lost(home, two), lost(away, ["xg_for"]));
    expect(one.match(/<li/g)).toHaveLength(2);
    expect(one).toContain("—");

    const without = (body: TeamBody, keys: readonly string[]) => ({
      axes: body.radar.map((a) => (keys.includes(a.key) ? { ...a, percentile: none } : a)),
    });
    const all = ["ataque", "pegada", "volumen", "presencia", "defensa", "disciplina"];
    expect(toldAxes([without(home, []), without(away, [])])).toEqual(all as never);
    expect(toldAxes([without(home, all), without(away, ["ataque"])])).toEqual(
      all.slice(1) as never,
    );
    expect(toldAxes([without(home, all), without(away, all)])).toEqual([]);
    const four = all.slice(2);
    const radar = renderToStaticMarkup(
      <RadarBars sides={[{ name: "Local FC", color: "red", ...without(home, four) }]} />,
    );
    // two axes are a line and not a shape: the bars, and nothing to choose
    expect(radar.match(/<li/g)).toHaveLength(2);
    expect(radar).not.toContain('role="radio');
    // what the league does not write down, and what is still to come
    const f = home.figures.find((x) => x.key === "goals_for")!;
    expect(unmeasured(f)).toBe(false);
    expect(unmeasured({ ...f, value: none })).toBe(true);
    expect(unmeasured({ ...f, value: { missing_reason: "sin_cobertura" } } as never)).toBe(true);
    const short = { missing_reason: "muestra_insuficiente", sample: 2, min_sample: 8 };
    expect(unmeasured({ ...f, value: short } as never)).toBe(false);
  });

  test("the pulse draws the band and keeps a table of its numbers", () => {
    const pulse = home.pulse_for as Exclude<TeamBody["pulse_for"], { missing_reason: string }>;
    const html = renderToStaticMarkup(
      <PulseChart label="Pulso" series={[{ name: "A favor", pulse, color: "red" }]} />,
    );
    expect(html).toContain("<polygon");
    expect(html).toContain("<table");
    expect(html).toContain("90+");
    // our index is not a number a reader knows: neither up the side nor in the key; the table says what 100 is (UX-505)
    expect(html).not.toMatch(/>(0|100|150|300)<\/text>|= 100/);
    expect(html).toContain("Media de su liga");
    expect(html).toContain("100 es la media de su liga");
  });

  test("the line of xG counts by round numbers: its axis cut «2,85» (UX-436)", () => {
    expect(roundTicks([3.8, 1.2])).toEqual([0, 1, 2, 3, 4]);
    expect(roundTicks([1.9, null, 0.4])).toEqual([0, 0.5, 1, 1.5, 2]);
    expect(roundTicks([0.3])).toEqual([0, 0.5, 1]);
    expect(roundTicks([5.3])).toEqual([0, 2, 4, 6]);
    expect(roundTicks([null])).toEqual([0, 0.5, 1]);
  });

  test("a bar's number goes past the league's mark that would strike it through, and only then", () => {
    expect(numberFrom(24, 31)).toBe(31);
    expect(numberFrom(0, 7)).toBe(7);
    expect(numberFrom(24, 40)).toBe(24); // the mark is over the number already
    expect(numberFrom(24, 10)).toBe(24); // the mark is inside the bar
  });

  test("goals by interval, survival, states and trends", () => {
    const intervals = home.intervals as Exclude<TeamBody["intervals"], { missing_reason: string }>;
    expect(renderToStaticMarkup(<MirrorBins intervals={intervals} />)).toContain("1-15");
    // a match's page says it with the bars; the buttons with each goal are the team's (UX-505)
    expect(renderToStaticMarkup(<MirrorBins intervals={intervals} />)).toContain("<button");
    expect(renderToStaticMarkup(<MirrorBins intervals={intervals} list={false} />)).not.toContain(
      "<button",
    );
    const s = home.survival as Exclude<TeamBody["survival"], { missing_reason: string }>;
    expect(
      renderToStaticMarkup(
        <SurvivalCurve series={[{ name: "x", points: s.points, color: "red" }]} />,
      ),
    ).toContain("<path");
    const st = home.states as Exclude<TeamBody["states"], { missing_reason: string }>;
    expect(renderToStaticMarkup(<StateBar states={st} />)).toContain("puntos rescatados");
    const row = home.trends.items[0]!;
    const drawn = renderToStaticMarkup(<WilsonRow label="x" row={row} />);
    // «7 de 10», as it is said, and no «IC» (UX-511)
    expect(drawn).toContain(`${row.hits} de ${row.n}`);
    expect(drawn).not.toMatch(/IC|95/);
    const matrix = renderToStaticMarkup(
      <TrendMatrix
        columns={[{ context: "all", matches: 5, rows: home.trends.items }]}
        keys={["win"]}
      />,
    );
    expect(matrix).toContain("Gana");
    // a least width of 320 px left the last context past the edge of a 360 px phone (UX-465)
    expect(matrix).not.toMatch(/min-w-\[/);
  });

  test("what repeats is of most of its matches: no row nor column of dashes (UX-559)", () => {
    const row = (key: string, hits: number, n: number) =>
      ({ ...home.trends.items[0]!, key, hits, n }) as TrendRow;
    const columns: TrendColumn[] = [
      { context: "all", matches: 10, rows: [row("btts", 6, 10), row("corners_over_9_5", 1, 2)] },
      { context: "away", matches: 6, rows: [row("btts", 4, 6), row("corners_over_9_5", 1, 1)] },
      { context: "favorite", matches: 0, rows: [] },
    ];
    const told = toldMatrix(columns, ["over_2_5", "btts", "corners_over_9_5"]);
    expect(told.keys).toEqual(["btts"]);
    expect(told.columns.map((c) => [c.context, c.rows.map((r) => r.key)])).toEqual([
      ["all", ["btts"]],
      ["away", ["btts"]],
    ]);
    const html = renderToStaticMarkup(<TrendMatrix columns={told.columns} keys={told.keys} />);
    expect(html).toContain("6/10");
    expect(html).not.toContain("—");
    expect(html).not.toMatch(/favorito/i);
    expect(html).toContain("En casa y fuera");
    expect(toldMatrix([], ["btts"])).toEqual({ columns: [], keys: [] });
    // «— · — · 0 de 1»: all of them together do not say it, so one place's single match does not (UX-562)
    const cards = toldMatrix(
      [
        { context: "all", matches: 6, rows: [row("btts", 2, 6), row("cards_over_4_5", 0, 1)] },
        { context: "away", matches: 2, rows: [row("btts", 0, 2), row("cards_over_4_5", 0, 1)] },
      ],
      ["btts", "cards_over_4_5"],
    );
    expect(cards.keys).toEqual(["btts"]);
  });

  test("a player on the distribution of his position, and his last five", () => {
    const f = p.figures[0]!;
    const html = renderToStaticMarkup(
      <DistributionRow players={[{ name: "J", figure: f, color: "red" }]} />,
    );
    expect(html).toContain("rounded-full");
    const strip = renderToStaticMarkup(<LastFive strip={p.last5} metric="goals" />);
    expect(strip).toContain("Media");
  });
});

describe("C-14 drawn", () => {
  const reader = probs as unknown as MarketProbs;
  const owner = probsPrivate as unknown as MarketProbs;
  test("the reader never gets a model figure on a market in calibration", () => {
    const corners = reader.markets.items.find((m) => m.unit === "CORNERS_OU")!;
    expect(corners.state).toBe("en_calibracion");
    for (const s of corners.selections) {
      expect("missing_reason" in (s.model as object)).toBe(true);
      expect(s.model_shadow).toBeUndefined();
    }
  });

  test("three marks: the model's bar only where there is one; the owner sees the shadow as such", () => {
    const one = reader.markets.items.find((m) => m.unit === "1X2")!;
    expect(renderToStaticMarkup(<TriMark s={one.selections[0]!} owner={false} />)).toContain(
      "bg-primary",
    );
    const corners = owner.markets.items.find((m) => m.unit === "CORNERS_OU")!;
    expect(
      renderToStaticMarkup(<TriMark s={corners.selections[0]!} owner={false} />),
    ).not.toContain("bg-warning");
    expect(renderToStaticMarkup(<TriMark s={corners.selections[0]!} owner={true} />)).toContain(
      "bg-warning",
    );
  });
});

describe("the probabilities of a market inside EvidenceChart (UX-231)", () => {
  const reader = probs as unknown as MarketProbs;
  const sides = { home: "Local", away: "Visitante" };
  const draw = (unit: string) =>
    renderToStaticMarkup(
      <MarketCard
        m={reader.markets.items.find((m) => m.unit === unit)!}
        sides={sides}
        owner={false}
      />,
    );

  test("its review of the 14 checks is complete", () => {
    expect(reviewProblems(PROBABILITIES_REVIEW)).toEqual([]);
  });

  test("it carries its level, its sentence and the equivalent table", () => {
    const html = draw("1X2");
    expect(html).toContain("data-evidence=");
    expect(html).toContain('data-review="completa"');
    expect(html).toContain("la marca │");
    expect(html).toContain('data-testid="probs-table"');
    expect(html).toContain("Ver como tabla");
  });

  test("a market in calibration says it has no published probability of PrediGol", () => {
    expect(draw("CORNERS_OU")).toContain("aún no tiene probabilidad de PrediGol publicada");
  });

  test("a market in calibration whose line was measured carries its figure and says so (C-14 1.5.0, IA-571)", () => {
    const corners = reader.markets.items.find((m) => m.unit === "CORNERS_OU")!;
    const figure = {
      ...(reader.markets.items.find((m) => m.unit === "1X2")!.selections[0]!.model as Probability),
      value: 0.52,
      pct: 52,
      calibration: "calibrada" as const,
      origin: "reader_lines-v1",
    };
    const measured = {
      ...corners,
      selections: corners.selections.map((s) => ({ ...s, model: figure })),
    };
    const html = renderToStaticMarkup(<MarketCard m={measured} sides={sides} owner={false} />);
    expect(measured.state).toBe("en_calibracion");
    expect(html).toContain("52\u00a0%");
    expect(html).toContain("la barra es la probabilidad de PrediGol");
    expect(html).not.toContain("aún no tiene probabilidad de PrediGol publicada");
    expect(html).not.toContain("En validación");
  });
});

describe("the lines of a total (FE-003)", () => {
  test("the chip of the line shown is always among the eight", () => {
    const lines = [4.5, 5.5, 6.5, 7, 7.5, 8, 8.5, 9, 9.5, 10, 10.5, 11, 11.5, 12.5];
    expect(lineWindow(lines, 11)).toContain(11);
    expect(lineWindow(lines, 11)).toHaveLength(8);
    expect(lineWindow(lines, 4.5)[0]).toBe(4.5);
    expect(lineWindow(lines, 12.5).at(-1)).toBe(12.5);
    expect(lineWindow([1, 2, 3], 2)).toEqual([1, 2, 3]);
  });
});

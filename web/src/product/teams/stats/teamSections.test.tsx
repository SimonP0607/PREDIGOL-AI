/// <reference types="bun" />
/**
 * AP-T03, UX-511: the team's statistics draw every chart inside the evidence card, with a question as title, how it is read in a sentence
 * and what it says with the team's own figures; on a phone they go in parts, and a chart without data is not there.
 */
import { afterEach, describe, expect, test } from "bun:test";
import { renderToStaticMarkup } from "react-dom/server";
import { setLocale } from "@/lib/i18n";
import type { StatsProfile, TeamBody } from "@/lib/api/v1/types_stats";
import preview from "@/components/analytics/stats/fixtures/c13_preview.json";
import { CARD_COLUMNS } from "@/components/analytics/stats/layout";
import { TeamSections } from "./TeamStatsHub";

afterEach(() => setLocale("es"));

const profile = preview as unknown as StatsProfile;
const entity = profile.entities[0]!;
const body = entity.team as TeamBody;

describe("the team's charts in the reader's language", () => {
  test("each chart is an evidence card with its reading sentence and how it is read", () => {
    setLocale("es");
    const html = renderToStaticMarkup(<TeamSections entity={entity} body={body} />);
    for (const id of ["performance", "pulse", "intervals", "survival", "halves", "radar"])
      expect(html).toContain(`data-testid="stats-${id}"`);
    expect(html).toContain("data-evidence=");
    expect(html).toContain('data-review="completa"');
    // the one word that asks for its definition: the expected goals (UX-511)
    expect(html.match(/¿Qué significa\?/g)).toHaveLength(1);
    expect(html.indexOf("¿Qué significa?")).toBeGreaterThan(html.indexOf('data-testid="stats-xg"'));
    expect(html).toContain(body.team.name);
    expect(html).toContain("¿En qué minutos marca más que su liga?");
    // how each one is read, in a sentence and not axis by axis (UX-505)
    expect(html).toContain("La línea punteada es la media de su liga en cada minuto");
    expect(html).not.toContain("Horizontal: minuto del partido. Vertical: goles");
    expect(html).not.toMatch(/>p\d{2}</);
    expect(html).not.toMatch(/bootstrap|Kaplan|pulso-v/i);
  });

  test("on top, how it did in the matches chosen; its best and its weakest are the first chart's (AP-E03, UX-511)", () => {
    setLocale("es");
    const first = body.figures.find((f) => typeof f.percentile === "number")!;
    const spread = {
      ...body,
      figures: [
        { ...first, key: "xg_for", percentile: 90 },
        { ...first, key: "xg_against", percentile: 90, better: "menos" },
        ...body.figures,
      ],
    } as TeamBody;
    const html = renderToStaticMarkup(<TeamSections entity={entity} body={spread} />);
    const at = html.indexOf('data-testid="stats-summary"');
    const chart = html.indexOf('data-testid="stats-performance"');
    expect(at).toBeGreaterThan(-1);
    expect(at).toBeLessThan(chart);
    const { matches, wins, draws, losses, goals_for, goals_against } = body.record;
    expect(html.slice(at, chart)).toContain(
      `En ${matches} partidos: ${wins} ganados, ${draws} empatados y ${losses} perdidos; ${goals_for} goles a favor y ${goals_against} en contra.`,
    );
    // said once: the summary no longer repeats what the chart under it says
    expect(html.slice(at, chart)).not.toContain("90\u00a0%");
    expect(html.slice(chart)).toContain("mejor que el 90\u00a0%");
    expect(html.slice(chart)).toContain("peor que el 90\u00a0%");
  });

  test("on a phone the charts go in parts, the first one open; at the desk, all of them", () => {
    setLocale("es");
    const html = renderToStaticMarkup(<TeamSections entity={entity} body={body} />);
    const parts = html.slice(html.indexOf('data-testid="stats-views"'));
    for (const said of [
      "Frente a su liga",
      "Lo que se repite",
      "Cuándo marca",
      "El primer gol",
      "Perfil",
    ])
      expect(parts).toContain(said);
    // only the parts that are not open are hidden, and only under the desk's width
    expect(html).toContain("max-lg:hidden");
    // at the desk, one under another in two columns and none cut in two: by rows, a short card left a hole beside a tall one (UX-580)
    expect(parts).toContain(
      `class="${CARD_COLUMNS.replaceAll("&", "&amp;").replaceAll(">", "&gt;")}"`,
    );
    expect(parts).not.toContain("lg:grid-cols-2");
    expect(html).not.toMatch(/class="(?:[^"]* )?hidden(?: [^"]*)?"[^>]*data-testid="stats-/);
  });

  test("a chart with no figures is not there, nor a part without charts (UX-511)", () => {
    setLocale("es");
    const empty = {
      ...body,
      pulse_for: { missing_reason: "sin_datos" },
      intervals: { missing_reason: "muestra_insuficiente", sample: 2, min_sample: 8 },
      series: body.series.map((p) => ({ ...p, xg_for_avg5: null, xg_against_avg5: null })),
    } as unknown as TeamBody;
    const html = renderToStaticMarkup(<TeamSections entity={entity} body={empty} />);
    expect(html).not.toContain('data-testid="stats-intervals"');
    expect(html).not.toContain('data-testid="stats-pulse"');
    expect(html).not.toContain('data-testid="stats-xg"');
    expect(html).not.toContain("2 de 8");
    expect(html).not.toContain("Sin datos");
    expect(html).not.toContain("<polygon");
  });

  test("what repeats: the sentence is of the matches chosen, and the table has no favourite where no house said one (UX-559)", () => {
    setLocale("es");
    const row = (key: string, hits: number, n: number, deviation_pts: number) => ({
      ...body.trends.items[0]!,
      key,
      hits,
      n,
      pct: (100 * hits) / n,
      league_pct: 30,
      deviation_pts,
    });
    const team = {
      ...body,
      record: { ...body.record, matches: 10 },
      trends: {
        ...body.trends,
        items: [row("btts", 7, 10, 40), row("corners_over_9_5", 1, 1, 70)],
      },
      matrix: [
        { context: "all", matches: 10, rows: [row("btts", 7, 10, 40)] },
        { context: "home", matches: 5, rows: [row("btts", 5, 5, 70)] },
        { context: "favorite", matches: 0, rows: [] },
      ],
    } as unknown as TeamBody;
    const html = renderToStaticMarkup(<TeamSections entity={entity} body={team} />);
    const card = html.slice(html.indexOf('data-testid="stats-trends"'));
    expect(card).toContain("«Ambos marcan», en el ");
    expect(card).toContain("70\u00a0%");
    expect(card).toContain(" de sus 10 partidos");
    expect(card).not.toMatch(/de sus [15] partidos/);
    expect(card).toContain("En casa y fuera");
    expect(card).not.toContain("córners o más");
  });

  test("English reads in English", () => {
    setLocale("en");
    const html = renderToStaticMarkup(<TeamSections entity={entity} body={body} />);
    expect(html).toContain("In which minutes does it score more than its league?");
    expect(html).toContain("What does it mean?");
  });
});

/// <reference types="bun" />
/**
 * «Solo fútbol» and the pause, page by page (PM-14-07, FE-011): what the walk of every page with the mode on found still drawn on
 * 24-dic-2026 - the houses of the best prices in the Resumen, the odds of reference, «Valor» and «Pick» under the forecast, the «Pick»
 * mark of a row, the ways into the price pages - and a rule so that the next one is caught here and not by a reader.
 */
import { afterEach, describe, expect, test } from "bun:test";
import { readdirSync, readFileSync, statSync } from "node:fs";
import { join } from "node:path";
import type { QueryClient } from "@tanstack/react-query";
import type { MatchReading } from "@/lib/api/v1/types_reading";
import { setPricesOff } from "@/lib/display";
import { setLocale, t } from "@/lib/i18n";
import { AnalysisTab, PriorReading } from "@/product/match/AnalysisTab";
import type { ForecastLoad } from "@/product/match/forecast";
import { ForecastView } from "@/product/match/ForecastBlock";
import { phaseCtx, renderPage } from "@/product/match/phaseFixtures";
import { SummaryTab } from "@/product/match/SummaryTab";
import type { MatchItem } from "@/product/matches/model";
import { MatchRow } from "@/product/matches/MatchRow";
import { factText } from "@/product/reading/text";
import { t as tw } from "./wellbeingText";

setLocale("es");
afterEach(() => setPricesOff(false));

const inTheMode = (client: QueryClient) =>
  client.setQueryData(["auth", "me"], {
    id: 1,
    role: "USER",
    wellbeing: { available: true, active: true },
  });
/** What a reader reads: the words of the page, without its tags. */
const words = (html: string) => html.replace(/<[^>]+>/g, " ").replace(/\s+/g, " ");
/** The forecast says what it is not; that sentence is no price. */
const NOTE = t("match.forecast.subtitle");
const MONEY = /cuotas?\b|\bprecios?\b|\bparlay|\bpicks?\b|casas de apuestas/i;

const shares = { Home: 0.52, Draw: 0.26, Away: 0.22 };
const forecastEnvelope = {
  status: "ok",
  data: {
    fixture_id: 1,
    status_group: "scheduled",
    forecast: {
      status: "ok",
      reason: null,
      data: [
        {
          market: "1X2",
          line: "0.00",
          family: "RESULT",
          calibration: "CALIBRATED",
          basis: "champion",
          known_at: "2026-12-24T09:00:00Z",
          outcomes: Object.entries(shares).map(([selection, p]) => ({
            selection,
            probability: p.toFixed(4),
            low: null,
            high: null,
            likely: selection === "Home",
          })),
        },
      ],
    },
  },
};
const forecastLoad = {
  status: "success",
  envelope: forecastEnvelope,
} as unknown as ForecastLoad;
const rowWithPick = {
  group: "scheduled",
  live: null,
  match: {
    home: { name: "Junior" },
    away: { name: "Millonarios" },
    has_pick: true,
    forecast: { home: "0.52", draw: "0.26", away: "0.22", calibration: "CALIBRATED" },
  },
} as unknown as MatchItem;

describe("the Resumen of a match", () => {
  const TITLES = {
    scheduled: "Mejores cuotas",
    live: "Cuotas en vivo",
    finished: "Las cuotas antes del partido",
  } as const;
  for (const phase of ["scheduled", "live", "finished"] as const)
    test(`${phase}: the block of prices is there for everyone else and not in the mode, houses and all`, async () => {
      const page = <SummaryTab ctx={phaseCtx(phase)} />;
      expect(words(await renderPage(page))).toContain(TITLES[phase]);
      const mine = words(await renderPage(page, inTheMode)).replace(NOTE, "");
      expect(mine).not.toContain(TITLES[phase]);
      expect(mine).not.toMatch(MONEY);
    });
});

describe("the Análisis of a match (UX-456)", () => {
  const say = (text: string, ...refs: string[]) => ({ text, refs });
  const fact = (
    code: string,
    params: MatchReading["sections"][number]["facts"][number]["params"],
  ) => ({
    code,
    params,
    ref: "packet:x",
  });
  const chronicle = [
    { key: "summary" as const, sentences: [say("Cordillera recibe a Altiplano.", "P:fixture")] },
    { key: "home" as const, sentences: [say("Cordillera no pierde en casa.", "P:form.home")] },
    { key: "away" as const, sentences: [say("Altiplano ganó dos.", "P:form.away")] },
    {
      key: "markets" as const,
      sentences: [say("En sus partidos hubo más de 2,5 goles siete veces.", "P:markets.OU")],
    },
    {
      key: "outlook" as const,
      sentences: [say("Lo más probable es que gane Cordillera: 5 de cada 10.", "P:forecast.1X2")],
    },
    { key: "risks" as const, sentences: [say("Su portero es duda.", "E:12")] },
  ];
  const likely = fact("likely", {
    market: "1X2",
    outcome: "home",
    team: "Cordillera",
    probability: 0.52,
    calibrated: true,
  });
  const reading = (narrative: boolean): MatchReading => ({
    fixture_id: 9001,
    version: "reading-v1",
    complete: true,
    data_at: "2026-10-12T10:30:00Z",
    forecast_at: "2026-10-12T09:00:00Z",
    sections: [
      { key: "summary", facts: [fact("match_intro", { competition: "Liga de prueba" })] },
      { key: "market", facts: [fact("market_unpriced", {})] },
      {
        key: "risks",
        facts: [
          fact("not_checked", { blocks: ["market", "absences"] }),
          fact("lineups_unconfirmed", {}),
        ],
      },
      { key: "conclusion", facts: [likely] },
    ],
    narrative: narrative
      ? {
          version: "user-narrative-v4",
          written_at: "2026-10-12T10:40:00Z",
          data_at: "2026-10-12T10:30:00Z",
          es: chronicle,
          en: chronicle,
          sources: [],
        }
      : null,
  });
  const envelope = (data: unknown) => ({ status: "ok", data, reason: null, meta: {} });
  const seeded = (narrative: boolean, mode: boolean) => (client: QueryClient) => {
    if (mode) inTheMode(client);
    client.setQueryData(["v1", "match-reading", "9001", "user"], envelope(reading(narrative)));
    client.setQueryData(["v1", "match-forecast", "9001", "user"], forecastEnvelope);
    client.setQueryData(
      ["v1", "match-postmatch", "9001", "user"],
      envelope({ published: [], saved: [] }),
    );
  };

  // once it is over what was written before is one tap away (UX-505): drawn here as it opens
  const pages = {
    scheduled: <AnalysisTab ctx={phaseCtx("scheduled")} />,
    live: <AnalysisTab ctx={phaseCtx("live")} />,
    finished: <PriorReading ctx={phaseCtx("finished")} />,
    postponed: <AnalysisTab ctx={phaseCtx("postponed")} />,
  } as const;
  for (const [phase, page] of Object.entries(pages))
    test(`${phase}: the whole chronicle and the forecast in words, without its markets or a word on the picks`, async () => {
      const theirs = words(await renderPage(page, seeded(true, false)));
      expect(theirs).toContain("Mercados a mirar");
      expect(theirs).toMatch(MONEY);
      const html = await renderPage(page, seeded(true, true));
      const mine = words(html);
      for (const kept of [
        "Cordillera recibe a Altiplano.",
        "Cordillera no pierde en casa.",
        "Altiplano ganó dos.",
        "Lo más probable es que gane Cordillera: 5 de cada 10",
        "Su portero es duda.",
        "Es lo más probable, no una recomendación.",
      ])
        expect(mine).toContain(kept);
      expect(mine).not.toContain("Mercados a mirar");
      expect(mine).not.toMatch(MONEY);
      expect(mine).not.toMatch(/\bmercados?\b/i);
      expect(html).not.toContain('data-testid="reading-section-market"');
      expect(html).not.toContain('data-testid="analysis-block"');
    });

  test("without a chronicle, the facts lose the odds and keep the rest of their sentence", async () => {
    const page = <AnalysisTab ctx={phaseCtx("scheduled")} />;
    const theirs = words(await renderPage(page, seeded(false, false)));
    expect(theirs).toContain("Todavía no hay cuotas para este partido.");
    expect(theirs).toContain("No pudimos comprobar: las cuotas y las bajas.");
    const mine = words(await renderPage(page, seeded(false, true)));
    expect(mine).toContain("No pudimos comprobar: las bajas.");
    expect(mine).toContain("Las alineaciones aún no están confirmadas.");
    expect(mine).not.toMatch(MONEY);
    // and what is left of a sentence only about the odds is nothing
    expect(factText(fact("not_checked", { blocks: [] }))).toBeNull();
  });

  test("after the match: what happened and the forecast against it, in one column; no pick, saved or published", async () => {
    const page = <AnalysisTab ctx={phaseCtx("finished")} />;
    const theirs = await renderPage(page, seeded(true, false));
    for (const block of ["reasons", "saved", "track"])
      expect(theirs).toContain(`data-block="${block}"`);
    const mine = await renderPage(page, seeded(true, true));
    expect([...mine.matchAll(/data-block="(\w+)"/g)].map((m) => m[1])).toEqual([
      "forecast",
      "news",
      "knowledge",
    ]);
    expect(mine).toContain('data-testid="expected-table"');
    expect(words(mine)).toContain("Qué probabilidad le daba PrediGol antes del partido.");
    expect(words(mine)).not.toMatch(/casas|picks?\b/i);
  });

  test("the Resumen offers the way to it again", async () => {
    const mine = await renderPage(<SummaryTab ctx={phaseCtx("scheduled")} />, seeded(true, true));
    expect(mine).toContain('data-testid="reading-see-all"');
    expect(words(mine)).toContain("Ver la crónica completa");
  });
});

describe("the forecast and the rows of Partidos", () => {
  test("«Lo que recomendamos son los picks» leaves with the pick; the forecast stays", async () => {
    const view = (
      <ForecastView load={forecastLoad} home="Junior" away="Millonarios" preview={false} />
    );
    expect(words(await renderPage(view))).toContain("Lo que recomendamos son los picks");
    const mine = await renderPage(view, inTheMode);
    expect(words(mine)).not.toMatch(/picks?\b/i);
    expect(words(mine)).toContain("Es lo más probable, no una recomendación.");
    expect(mine).toContain('data-testid="forecast-markets"');
  });

  test("a row keeps the percent of its forecast and loses the «Pick» mark", async () => {
    const row = <MatchRow item={rowWithPick} />;
    expect(await renderPage(row)).toContain('data-testid="match-pick"');
    const mine = await renderPage(row, inTheMode);
    expect(mine).not.toContain('data-testid="match-pick"');
    expect(words(mine)).toContain("%");
  });
});

describe("the pause", () => {
  test("a day is one day, and what cannot be undone is said before it is asked for", () => {
    expect(tw("wellbeing.start", { count: 1 })).toBe("Pausar 1 día");
    expect(tw("wellbeing.start", { count: 30 })).toBe("Pausar 30 días");
    const settings = readFileSync(
      join(import.meta.dir, "..", "profile", "WellbeingSettings.tsx"),
      "utf8",
    );
    // the only call that starts a pause is the button of the question, never the first tap
    expect(settings.match(/pause_days: (?!0)\w[\w.]*/g)).toEqual(["pause_days: asked.days"]);
  });
});

describe("the ways into a page of prices", () => {
  const SRC = join(import.meta.dir, "..", "..");
  /** The pages that ARE prices (the frame says so instead of them), the console, and what is not drawn while the mode is on. */
  const CLOSED =
    /^(product\/(odds|picks|parlays|records|transparency|shared|wellbeing)\/|product\/forecasts\/NoPicksLine|product\/match\/MarketsTab|routes?\/|routeTree|live\/|mock\/|admin\/)/;
  /**
   * Words that explain PrediGol, the same for everyone: a link of theirs opens the page that says the mode is on. The search's list of
   * pages comes from nav.ts, already without them (search/pages.test.tsx).
   */
  const EXPLAINS =
    /^(product\/(help|guides|updates|welcome|membership)\/|lib\/|components\/layout\/nav\.ts$|components\/system\/search\/pages\.ts$)/;
  const WAY = /["'`]\/(odds|picks|my-picks|parlays|transparency)(\/[a-z]+)?["'`]/;

  function sources(dir: string, out: string[] = []): string[] {
    for (const name of readdirSync(dir)) {
      const path = join(dir, name);
      if (statSync(path).isDirectory()) sources(path, out);
      else if (/\.tsx?$/.test(name) && !/\.test\.tsx?$/.test(name)) out.push(path);
    }
    return out;
  }

  test("a page of football that offers one asks first whether this reader sees prices", () => {
    const offenders = sources(SRC)
      .map((f) => [f.slice(SRC.length + 1).replaceAll("\\", "/"), readFileSync(f, "utf8")] as const)
      .filter(([name, text]) => WAY.test(text) && !CLOSED.test(name) && !EXPLAINS.test(name))
      .filter(([, text]) => !/useNoPrices\(\)|useTransparencyOpen\(\)/.test(text))
      .map(([name]) => name);
    expect(offenders).toEqual([]);
  });
});

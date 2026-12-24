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
import { setPricesOff } from "@/lib/display";
import { setLocale, t } from "@/lib/i18n";
import type { ForecastLoad } from "@/product/match/forecast";
import { ForecastView } from "@/product/match/ForecastBlock";
import { phaseCtx, renderPage } from "@/product/match/phaseFixtures";
import { SummaryTab } from "@/product/match/SummaryTab";
import type { MatchItem } from "@/product/matches/model";
import { RowMarks } from "@/product/matches/RowMarks";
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
const forecastLoad = {
  status: "success",
  envelope: {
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
  },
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
    finished: "Cuotas de referencia",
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

describe("the forecast and the rows of Partidos", () => {
  test("«Pronóstico · Valor · Pick» leaves with the pick; the forecast stays", async () => {
    const view = (
      <ForecastView load={forecastLoad} home="Junior" away="Millonarios" preview={false} />
    );
    expect(await renderPage(view)).toContain('data-testid="explain-steps"');
    const mine = await renderPage(view, inTheMode);
    expect(mine).not.toContain('data-testid="explain-steps"');
    expect(mine).toContain('data-testid="forecast-markets"');
  });

  test("a row keeps the percent of its forecast and loses the «Pick» mark", async () => {
    const row = <RowMarks item={rowWithPick} />;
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
    /^(product\/(odds|picks|parlays|records|transparency|shared|wellbeing)\/|product\/match\/(MarketsTab|PostmatchTab)|routes?\/|routeTree|live\/|mock\/|admin\/)/;
  /** Words that explain PrediGol, the same for everyone: a link of theirs opens the page that says the mode is on. */
  const EXPLAINS =
    /^(product\/(help|guides|updates|welcome|membership)\/|lib\/|components\/layout\/nav\.ts$)/;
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

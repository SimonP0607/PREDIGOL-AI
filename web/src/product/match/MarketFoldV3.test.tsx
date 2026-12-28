/// <reference types="bun" />
/**
 * AP-P08 (FBI_MARKETS_V3): «Mercados» as a bookmaker lays them out - the families in a fixed order, a market's selections in
 * rows with the bookmaker and the age of the best price, the price chosen the same way as ever (Mi parlay is not touched),
 * one line of what PrediGol says under the market, no «Seguir» on a row - and what the old layout keeps when the switch is off.
 */
import { afterEach, describe, expect, test } from "bun:test";
import { renderToStaticMarkup } from "react-dom/server";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { setLocale } from "@/lib/i18n";
import type { MarketMarks, SelectionMarks } from "@/lib/api/v1/types_stats";
import type { MarketCatalogMarket } from "@/lib/api/v1/types_market_catalog";
import { catalogView, type MarketView, type MarketsView } from "./marketCatalog";
import { familyViews } from "./marketFamilies";
import { markLine, marksOf } from "./marketMarks";
import { BooksTable } from "./MarketFold";
import { MarketFoldV3, MarksLine } from "./MarketFoldV3";
import { groupMarkets } from "./marketGroups";
import { lookupReasonOf, NO_CATALOG_PARLAY, selectionId } from "./catalogParlay";

setLocale("es");
afterEach(() => setLocale("es"));

const SIDES = { home: "Valencia", away: "Real Madrid" };
const AT = new Date(Date.now() - 12 * 60_000).toISOString();

function sel(selection: string, line: string, odds: string, bookmaker = "Bet365") {
  return {
    selection,
    line,
    best_odds: odds,
    bookmaker_id: 1,
    bookmaker,
    captured_at: AT,
    bookmakers: 2,
    books: [{ bookmaker_id: 1, bookmaker, odds, captured_at: AT, bet_id: 45 }],
  };
}

const CORNERS = {
  key: "corners_over_under.FT.match",
  code: "corners_over_under",
  period: "FT",
  subject: "match",
  kind: "over_under",
  has_line: true,
  category: "corners",
  bet_ids: [45],
  provider_name: "Corners Over Under",
  market_key: null,
  bookmakers: 2,
  selections: [
    sel("Over", "8.5", "1.45", "Pinnacle"),
    sel("Under", "8.5", "2.70"),
    sel("Over", "9.5", "1.90", "Pinnacle"),
    sel("Under", "9.5", "1.95"),
    sel("Over", "10.5", "2.50"),
    sel("Under", "10.5", "1.50"),
  ],
} as unknown as MarketCatalogMarket;

const probability = (pct: number, calibration: "calibrada" | "sin_calibrar" = "calibrada") => ({
  value: pct / 100,
  pct,
  interval_pct: { low: pct - 5, high: pct + 5 },
  calibration,
  as_of: AT,
  evaluation: "x",
  evaluation_version: 1,
  origin: "champion",
});

function marks(
  over: Partial<SelectionMarks> & { selection: string; line: number },
): SelectionMarks {
  return {
    best_odds: 1.9,
    bookmaker: "Bet365",
    model: { missing_reason: "sin_datos" } as never,
    implied: { missing_reason: "sin_datos" } as never,
    history: { missing_reason: "sin_datos" } as never,
    parlay: { allowed: false, reason: "market_not_settleable" } as never,
    ...over,
  } as SelectionMarks;
}

const IMPLIED = (pct: number) => ({
  value: pct / 100,
  pct,
  books: 5,
  as_of: AT,
  method: "proporcional_media_casas" as const,
});
const HISTORY = (hits: number, n: number) => ({
  hits,
  n,
  pct: Math.round((100 * hits) / n),
  wilson_low: 30,
  wilson_high: 80,
  window: "u10_contexto" as const,
  rule_key: "r",
});

const CORNERS_MARKS = {
  key: CORNERS.key,
  unit: "CORNERS_OU",
  category: "corners",
  kind: "over_under",
  period: "FT",
  subject: "match",
  state: "evaluable",
  state_reason: "",
  rule_key: "r",
  model_origin: "champion",
  distribution: null,
  selections: [
    marks({
      selection: "Over",
      line: 9.5,
      model: probability(57),
      implied: IMPLIED(51),
      history: HISTORY(7, 20),
    }),
    marks({ selection: "Under", line: 9.5, model: probability(43), implied: IMPLIED(49) }),
    marks({ selection: "Over", line: 8.5, model: probability(70), implied: IMPLIED(66) }),
  ],
} as unknown as MarketMarks;

const view = (): MarketView => catalogView(CORNERS, SIDES);

function client(withMarks: boolean, items: MarketMarks[] = [CORNERS_MARKS]): QueryClient {
  const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  if (withMarks) {
    qc.setQueryData(["v1", "match-market-probs", "7", false], {
      status: "ok",
      reason: null,
      meta: {},
      data: { markets: { items } },
    });
  }
  return qc;
}

/** A card with one market alone. */
const one = (v: MarketView) => ({ views: [v], title: v.title, fixtureId: "7", sides: SIDES });

function fold(
  withMarks = false,
  choose = undefined as undefined,
  lookupReason: string | null = null,
) {
  return renderToStaticMarkup(
    <QueryClientProvider client={client(withMarks)}>
      <MarketFoldV3
        {...one(view())}
        chooseFor={() => choose}
        reasonFor={() => lookupReason}
        defaultOpen
      />
    </QueryClientProvider>,
  );
}

describe("the families", () => {
  test("Populares, Goles, Por tiempos, Córners, Tarjetas, Tiros and Más, whatever order the catalogue came in", () => {
    const given: MarketsView[] = ["shots", "result", "featured", "cards", "goals", "corners"];
    expect(familyViews(given)).toEqual([
      "featured",
      "goals",
      "corners",
      "cards",
      "shots",
      "result",
    ]);
    expect(familyViews(["goals_half", "featured"])).toEqual(["featured", "goals_half"]);
  });
});

describe("what PrediGol says under a market", () => {
  test("the main line's selection PrediGol rates highest, with the houses and the history", () => {
    const line = markLine(view(), [CORNERS_MARKS], (s, l) => `${s} ${l}`);
    expect(line?.selection).toContain("Over");
    expect(line).toMatchObject({
      model: 57,
      houses: 51,
      history: { hits: 7, n: 20 },
      preliminary: false,
    });
  });

  test("an uncalibrated model figure is a preliminary estimate", () => {
    const m = {
      ...CORNERS_MARKS,
      selections: [marks({ selection: "Over", line: 9.5, model: probability(57, "sin_calibrar") })],
    } as unknown as MarketMarks;
    expect(markLine(view(), [m], (s) => s)?.preliminary).toBe(true);
  });

  test("a market the model does not cover says what the houses say, and nothing of PrediGol", () => {
    const m = {
      ...CORNERS_MARKS,
      selections: [marks({ selection: "Over", line: 9.5, implied: IMPLIED(51) })],
    } as unknown as MarketMarks;
    const line = markLine(view(), [m], (s) => s);
    expect(line?.model).toBeNull();
    expect(line?.preliminary).toBe(false);
    expect(line?.houses).toBe(51);
  });

  test("UX-533: where nobody gives a chance, the history is of the option that pays least, not of the first one", () => {
    // seen on 27-dic in the exact scores of Crystal Palace – Arsenal: «0-0: pasó en 0 de los últimos 20 partidos»
    const shown = view();
    const [over, under] = shown.rows[shown.main]!.cells.map((c) => Number(c?.odds));
    const cheap = over! < under! ? "Over" : "Under";
    for (const order of [
      ["Over", "Under"],
      ["Under", "Over"],
    ]) {
      const m = {
        ...CORNERS_MARKS,
        selections: order.map((selection, i) =>
          marks({ selection, line: 9.5, history: HISTORY(i, 20) }),
        ),
      } as unknown as MarketMarks;
      expect(markLine(shown, [m], (s) => s)?.selection).toBe(cheap);
    }
  });

  test("with no figure at all, no line; with no marks for the market, none either", () => {
    const empty = {
      ...CORNERS_MARKS,
      selections: [marks({ selection: "Over", line: 9.5 })],
    } as unknown as MarketMarks;
    expect(markLine(view(), [empty], (s) => s)).toBeNull();
    expect(marksOf(view(), [])).toBeNull();
  });

  test("it is said in one line, and «Pronóstico preliminar» only when it applies", () => {
    const ok = renderToStaticMarkup(
      <MarksLine
        line={{
          selection: "Más de 9,5",
          model: 57,
          preliminary: false,
          houses: 51,
          history: { hits: 7, n: 20 },
        }}
      />,
    );
    // PrediGol's own figure is beside the price (UX-502): here, what the bookmakers give it and how often it came (UX-505)
    expect(ok).toContain("las casas le dan un 51\u00a0% · pasó en 7 de los últimos 20 partidos");
    expect(ok).not.toContain("57");
    expect(ok).not.toContain("Pronóstico preliminar");
    const prelim = renderToStaticMarkup(
      <MarksLine
        line={{ selection: "Sí", model: 49, preliminary: true, houses: null, history: null }}
      />,
    );
    expect(prelim).toContain("Pronóstico preliminar");
    expect(prelim).not.toContain("casas");
  });
});

describe("the market as rows", () => {
  test("selections in rows with their line, the bookmaker and the age; the main line only, the rest a tap away", () => {
    const html = fold();
    expect(html).toContain('data-testid="market-rows"');
    expect(html).toContain("Más de 9,5");
    expect(html).toContain("Menos de 9,5");
    expect(html).toContain("Pinnacle");
    expect(html).toContain("hace 12 min");
    expect(html).not.toContain("10,5");
    expect(html).toContain("Ver 2 líneas más");
    expect(html).toContain("Comparar casas");
  });

  test("no «Seguir» on the row, and no capture or version text", () => {
    const html = fold();
    expect(html).not.toContain("Seguir");
    expect(html).not.toMatch(/forecast-v|Consenso sin margen|sello/i);
  });

  test("the line under the market shows when the marks are there, and only then", () => {
    expect(fold(true)).toContain('data-testid="market-marks"');
    expect(fold(true)).toContain("las casas le dan un 51\u00a0%");
    expect(fold(false)).not.toContain('data-testid="market-marks"');
  });
});

describe("the probability beside every price (C-14 1.5.0, IA-571)", () => {
  test("a measured line carries it whatever the state of its market; the line that was not measured shows its price alone", () => {
    const measured = {
      ...CORNERS_MARKS,
      state: "en_calibracion",
      selections: [
        marks({ selection: "Over", line: 9.5, model: probability(52) }),
        marks({ selection: "Under", line: 9.5 }),
      ],
    } as unknown as MarketMarks;
    const html = renderToStaticMarkup(
      <QueryClientProvider client={client(true, [measured])}>
        <MarketFoldV3 {...one(view())} defaultOpen />
      </QueryClientProvider>,
    );
    expect(html.match(/data-testid="row-prob"/g)).toHaveLength(1);
    expect(html).toContain("52\u00a0%");
    expect(html).not.toContain("*");
    expect(html).toContain("Menos de 9,5");
  });
});

describe("a market only for consulting (AP-P09)", () => {
  test("every price shows, and the page says it is only for consulting, with the server's motive in words", () => {
    const html = fold(false, undefined, "sin_regla");
    expect(html).toContain("1,90");
    expect(html).toContain('data-testid="market-lookup"');
    expect(html).toContain("Solo para consultar");
    expect(html).toContain("No hay con qué comprobarlo");
  });

  test("with no motive known it still says so, in plain words", () => {
    const html = fold();
    expect(html).toContain("Solo para consultar");
    expect(html).toContain("Este mercado no entra en Mi parlay.");
  });

  test("the motive is the one the server gives for most of the market's selections", () => {
    const reasons = new Map([
      [selectionId(CORNERS.key, "Over", 9.5), "sin_cobertura"],
      [selectionId(CORNERS.key, "Under", 9.5), "sin_cobertura"],
      [selectionId(CORNERS.key, "Over", 8.5), "sin_regla"],
      [selectionId("other.FT.match", "Over", 1.5), "empezado"],
    ]);
    const cp = { ...NO_CATALOG_PARLAY, reasons };
    expect(lookupReasonOf(view(), cp)).toBe("sin_cobertura");
    expect(lookupReasonOf(view(), NO_CATALOG_PARLAY)).toBeNull();
  });

  test("a market the server takes shows no «solo consulta»", () => {
    const taken = { ...view(), catalogParlay: "stats" as const };
    const html = renderToStaticMarkup(
      <QueryClientProvider client={client(false)}>
        <MarketFoldV3 {...one(taken)} defaultOpen />
      </QueryClientProvider>,
    );
    expect(html).not.toContain('data-testid="market-lookup"');
    expect(html).toContain('data-testid="market-settles"');
  });
});

// ── each market once (UX-524) ──────────────────────────────────────────────────────────────────

/** The same bet for another team or another half. */
const other = (subject: string, period: string, over: string): MarketCatalogMarket => ({
  ...CORNERS,
  key: `corners_over_under.${period}.${subject}`,
  subject,
  period,
  selections: [sel("Over", over, "1.90"), sel("Under", over, "1.80")] as never,
});

function card(markets: MarketCatalogMarket[], start?: string, items?: MarketMarks[]) {
  const [group] = groupMarkets(markets.map((m) => catalogView(m, SIDES)));
  return renderToStaticMarkup(
    <QueryClientProvider client={client(items !== undefined, items)}>
      <MarketFoldV3
        views={group!.views}
        title={group!.title}
        fixtureId="7"
        sides={SIDES}
        start={start}
        defaultOpen
      />
    </QueryClientProvider>,
  );
}

const pressed = (html: string) =>
  [...html.matchAll(/aria-pressed="true"[^>]*>([^<]+)</g)].map((m) => m[1]);

describe("the same bet of each team and each half in one card (UX-524)", () => {
  const all = [
    CORNERS,
    other("home", "FT", "5.5"),
    other("away", "FT", "4.5"),
    other("match", "1H", "3.5"),
  ];

  test("its name once, and inside whose corners and which half", () => {
    const html = card(all);
    expect(html.match(/Más\/menos córners/g)).toHaveLength(1);
    expect(html).toContain("Entre los dos");
    expect(html).toContain(">Valencia<");
    expect(html).toContain(">Real Madrid<");
    expect(html).toContain("1.er tiempo");
    expect(pressed(html)).toEqual(["Partido", "Entre los dos"]);
    expect(html).toContain("Más de 9,5");
    expect(html).not.toContain("Más de 5,5");
  });

  test("a link that names a team's market opens the card on it", () => {
    const html = card(all, "corners_over_under.FT.away");
    expect(pressed(html)).toEqual(["Partido", "Real Madrid"]);
    expect(html).toContain("Más de 4,5");
  });

  test("one market alone offers no choice, says its team, and its half when it is not the whole match", () => {
    const whole = card([CORNERS]);
    expect(whole).not.toContain('data-testid="market-parts"');
    expect(whole).not.toContain("90&#x27;");
    const half = card([other("home", "1H", "2.5")]);
    expect(half).toContain("Más/menos córners · Valencia (local)");
    expect(half).toContain("1.er tiempo");
  });
});

describe("the exact scores (UX-524)", () => {
  const scores = [
    ["0:0", "9.00"],
    ["1:0", "7.50"],
    ["2:0", "9.50"],
    ["2:1", "8.00"],
    ["3:0", "17.00"],
    ["1:1", "6.50"],
    ["0:1", "10.00"],
    ["0:6", "301.00"],
  ] as const;
  const EXACT = {
    ...CORNERS,
    key: "goals_exact_score.FT.match",
    code: "goals_exact_score",
    kind: "exact_score",
    has_line: false,
    category: "goals",
    selections: scores.map(([s, o]) => sel(s, "0", o)),
  } as unknown as MarketCatalogMarket;
  const said = {
    ...CORNERS_MARKS,
    key: EXACT.key,
    kind: "exact_score",
    selections: [
      marks({ selection: "1:1", line: 0, model: probability(12) }),
      marks({ selection: "0:6", line: 0, model: probability(0) }),
    ],
  } as unknown as MarketMarks;

  test("three columns by who wins, three scores of each, and the rest a tap away", () => {
    const html = card([EXACT], undefined, [said]);
    const grid = html.slice(html.indexOf('data-testid="score-grid"'));
    expect([...grid.matchAll(/<h4[^>]*>([^<]+)</g)].map((m) => m[1])).toEqual([
      "Gana Valencia",
      "Empate",
      "Gana Real Madrid",
    ]);
    expect(html).toContain("2-0");
    expect(html).not.toContain("3-0");
    expect(html).toContain("Ver 1 marcador más");
    expect(html).toContain("12\u00a0%");
  });

  test("a chance under half a point is not said to be none", () => {
    const html = card([EXACT], undefined, [said]);
    expect(html).toContain("&lt;1\u00a0%");
    expect(html).not.toContain(">0\u00a0%");
  });

  test("its houses are compared score by score, the best price first", () => {
    const v = catalogView(EXACT, SIDES);
    const html = renderToStaticMarkup(<BooksTable view={v} />);
    expect(html).toContain("Marcador");
    expect(html.match(/<th scope="col"/g)).toHaveLength(2);
    expect(html.match(/<option /g)).toHaveLength(scores.length);
    // a total keeps its two columns and its line
    const total = renderToStaticMarkup(<BooksTable view={view()} />);
    expect(total.match(/<th scope="col"/g)).toHaveLength(3);
    expect(total).toContain("Línea");
  });
});

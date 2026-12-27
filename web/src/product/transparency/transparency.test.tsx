/// <reference types="bun" />
/**
 * PLAN UX A12, «Cómo le va a PrediGol» rendered (UX-516): the page while nothing has been published - whether the percentages hold
 * up, how many options it went through and what was missing -, and with a history (units and the return only with their margin,
 * the small sample said, never a conclusion below 100). A block with nothing to show is not drawn, every figure goes with its
 * sample, no internal word reaches the reader, and never a streak, a star pick or a promise.
 */
import { describe, expect, test } from "bun:test";
import type { ReactNode } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import {
  createMemoryHistory,
  createRootRoute,
  createRouter,
  RouterProvider,
} from "@tanstack/react-router";
import { setLocale, t } from "@/lib/i18n";
import { setTimeZone } from "@/lib/time";
import type {
  PublishedPick,
  Transparency,
  TransparencyParlayTally,
  TransparencyPeriodTally,
  TransparencyTally,
} from "@/lib/api/v1/types_transparency";
import { HOW_STEPS } from "@/product/picks/explanation";
import { DECISION_STEPS, Rules } from "./MethodologyPage";
import { PickListView } from "./PickList";
import { SaidBlock } from "./Said";
import { geometry, unitTicks } from "./Insights";
import { activePart, transparencyParts } from "./indexParts";
import { TransparencyBody } from "./TransparencyPage";
import {
  checkedOf,
  countsText,
  dayText,
  leadBin,
  matchesOf,
  missingOf,
  resultTone,
  sampleNote,
  scoreText,
} from "./model";

const text = (html: string) => html.replace(/<[^>]+>/g, " ").replace(/\s+/g, " ");

async function render(node: ReactNode): Promise<string> {
  const router = createRouter({
    routeTree: createRootRoute({ component: () => node }),
    history: createMemoryHistory({ initialEntries: ["/"] }),
  });
  await router.load();
  return renderToStaticMarkup(<RouterProvider router={router} />);
}

const ZERO: TransparencyTally = {
  published: 0,
  pending: 0,
  won: 0,
  lost: 0,
  half_won: 0,
  half_lost: 0,
  push: 0,
  void: 0,
  settled: 0,
  units: null,
  roi: null,
  margin: null,
  conclusive: false,
};

function period(p: TransparencyPeriodTally["period"], over: Partial<TransparencyTally> = {}) {
  return {
    ...ZERO,
    ...over,
    period: p,
    since: p === "all" ? null : p === "7d" ? "2026-10-20" : "2026-09-27",
    until: "2026-10-26",
  };
}

function parlay(
  kind: TransparencyParlayTally["kind"],
  over: Partial<TransparencyTally> = {},
  partial = 0,
): TransparencyParlayTally {
  return { ...ZERO, ...over, kind, partial };
}

/** What production holds on 26 Oct 2026 (the A12 baseline). */
const TODAY: Transparency = {
  timezone: "America/Bogota",
  min_sample: 25,
  conclusive: 100,
  min_calibration: 300,
  min_bin: 30,
  calibration_days: 90,
  periods: [period("7d"), period("30d"), period("all")],
  parlays: [parlay("daily"), parlay("multiday")],
  days: {
    since: "2026-10-04",
    until: "2026-10-25",
    days: 22,
    with_picks: 0,
    without: 22,
    reasons: { no_qualified_candidates: 21, no_matches: 1 },
    measured: 37000,
    stops: { calibration: 13, market: 8 },
    items: [
      {
        day: "2026-10-25",
        reason: "no_qualified_candidates",
        matches: 199,
        measured: 4912,
        stop: "calibration",
      },
      { day: "2026-10-24", reason: "no_matches", matches: 0, measured: 0, stop: null },
      {
        day: "2026-10-23",
        reason: "no_qualified_candidates",
        matches: 1,
        measured: 1,
        stop: "market",
      },
    ],
  },
  markets: [],
  line_value: {
    version: "clv-v1",
    since: "2026-10-22",
    n: 0,
    mean: null,
    positive: null,
    minutes: null,
  },
  forecasts: [
    {
      market: "1X2",
      line: "0.00",
      state: "UNCALIBRATED",
      matches: 585,
      calibrated: 0,
      selection: null,
      bins: [],
      omitted: 0,
    },
    {
      market: "OU",
      line: "2.50",
      state: "CALIBRATED",
      matches: 585,
      calibrated: 569,
      selection: "Over",
      bins: [
        { low: "0.4", high: "0.5", predicted: "0.452", observed: "0.441", n: 220 },
        { low: "0.5", high: "0.6", predicted: "0.548", observed: "0.560", n: 250 },
      ],
      omitted: 99,
    },
    {
      market: "BTTS",
      line: "0.00",
      state: "UNCALIBRATED",
      matches: 585,
      calibrated: 0,
      selection: "Yes",
      bins: [],
      omitted: 0,
    },
  ],
  evaluation: {
    markets: 5,
    pairs: 11,
    passed_markets: 0,
    passed_pairs: 0,
    since: "2026-10-13",
    qualified: 0,
  },
  definitions: [
    { key: "roi", version: "flat-1u", since: "2026-10-04" },
    { key: "line_value", version: "clv-v1", since: "2026-10-22" },
  ],
  data_as_of: null,
};

const HISTORY: Transparency = {
  ...TODAY,
  periods: [
    period("7d", {
      published: 8,
      pending: 1,
      won: 2,
      lost: 1,
      half_won: 1,
      half_lost: 1,
      push: 1,
      void: 1,
      settled: 6,
    }),
    period("30d", {
      published: 33,
      pending: 1,
      won: 15,
      lost: 13,
      settled: 31,
      units: "0.75",
      roi: "0.0242",
      margin: "0.1796",
    }),
    period("all", {
      published: 140,
      won: 70,
      lost: 60,
      settled: 130,
      units: "5.20",
      roi: "0.0400",
      margin: "0.0877",
      conclusive: true,
    }),
  ],
  parlays: [
    parlay("daily", { published: 4, pending: 1, won: 2, lost: 1, settled: 3 }, 1),
    parlay("multiday", { published: 1, void: 1 }),
  ],
  markets: [
    {
      ...ZERO,
      market: "OU",
      published: 100,
      won: 52,
      lost: 48,
      settled: 100,
      units: "-0.30",
      roi: "-0.0030",
      margin: "0.1000",
      conclusive: true,
    },
    { ...ZERO, market: "other", published: 11, won: 5, lost: 4, settled: 9 },
  ],
  line_value: {
    version: "clv-v1",
    since: "2026-10-22",
    n: 25,
    mean: "0.0260",
    positive: "0.8000",
    minutes: 176,
  },
  evaluation: { ...TODAY.evaluation, passed_markets: 1, passed_pairs: 1, qualified: 4 },
  data_as_of: "2026-10-26T04:00:00Z",
};

const NEVER = {
  es: /racha|estrella|garantiz|seguro que|ganar[áa]s|recupera|apuesta segura/i,
  en: /streak|star pick|guarantee|sure bet|you will win|recover your/i,
};

/** What no reader should meet on this page: the words of the inside. */
const INSIDE =
  /modelo|muestra|calibra|liquid|mercado|evaluaci|clv-v1|flat-1u|edge-gate|candidat|reconstru|backtest/i;

describe("«Cómo le va a PrediGol» while nothing has been published", () => {
  test("first whether the percentages hold up, then what it went through and what was missing; nothing empty", async () => {
    setLocale("es");
    setTimeZone("America/Bogota");
    const html = await render(<TransparencyBody data={TODAY} list={<p>lista</p>} />);
    const shown = text(html);
    expect(html).toContain('data-picks="none"');
    expect(html.indexOf('data-testid="transparency-said"')).toBeLessThan(
      html.indexOf('data-testid="transparency-picks"'),
    );
    for (const block of ["units", "markets", "parlays", "line-value", "days", "list", "index"])
      expect(html).not.toContain(`data-testid="transparency-${block}"`);
    expect(shown).not.toContain("lista");
    expect(shown).toContain("Todavía no hemos publicado ningún pick");
    expect(shown).toContain(
      "En los últimos 22 días revisamos 37.000 opciones de 200 partidos. Ninguna cumplió todo lo que pedimos",
    );
    const missing = text(html.slice(html.indexOf('data-testid="transparency-missing"')));
    expect(missing).toContain("Lo que más faltó cada día");
    expect(missing).toMatch(
      /El pronóstico no estaba comprobado 13 días Faltaba una cuota reciente de varias casas 8 días No hubo partidos de las ligas que seguimos 1 día/,
    );
    expect(shown).toContain(
      "Medimos 5 tipos de apuesta y en ninguno les ganan todavía nuestros pronósticos a las casas. Por eso no hay picks.",
    );
    expect(shown).toContain("Ver los 3 días");
    expect(shown).toContain("199 partidos · 4912 opciones");
    expect(shown).toContain("1 partido · 1 opción");
    expect(html).toContain('href="/transparency/methodology"');
    expect(shown).not.toMatch(/transparency\./);
    expect(shown).not.toMatch(NEVER.es);
    expect(shown.replace(/Calibración/g, "")).not.toMatch(INSIDE);
  });

  test("a kind of bet that already beats the bookmakers is said; without counts, only the plain statement", async () => {
    setLocale("es");
    const some = { ...TODAY, evaluation: { ...TODAY.evaluation, passed_markets: 1 } };
    expect(text(await render(<TransparencyBody data={some} />))).toContain(
      "De 5 tipos de apuesta que medimos, en 1 nuestros pronósticos ya les ganan a las casas. Solo de ahí puede salir un pick.",
    );
    const bare = {
      ...TODAY,
      days: { ...TODAY.days, measured: 0, stops: {}, items: [] },
      evaluation: { ...TODAY.evaluation, markets: 0 },
    };
    const html = await render(<TransparencyBody data={bare} />);
    expect(text(html)).toContain("Ninguna opción ha cumplido todo lo que pedimos");
    for (const id of ["transparency-missing", "transparency-day-list", "transparency-beat"])
      expect(html).not.toContain(`data-testid="${id}"`);
  });

  test("in English", async () => {
    setLocale("en");
    const shown = text(await render(<TransparencyBody data={TODAY} />));
    expect(shown).toContain("We have not published any pick yet");
    expect(shown).toContain("Over the last 22 days we checked 37,000 options from 200 matches.");
    expect(shown).toContain("The forecast had not been proven 13 days");
    expect(shown).not.toMatch(/transparency\./);
    expect(shown).not.toMatch(NEVER.en);
    setLocale("es");
  });
});

describe("«¿Se cumplen nuestros porcentajes?»", () => {
  const bin = (low: string, predicted: string, observed: string, n: number) => ({
    low,
    high: (Number(low) + 0.1).toFixed(1),
    predicted,
    observed,
    n,
  });

  test("each range with what was said, what happened and its cases; one of them as a sentence", async () => {
    setLocale("es");
    const html = await render(<SaidBlock data={TODAY} columns />);
    const goals = html.slice(html.indexOf('data-testid="said-OU"'));
    expect(text(goals)).toContain(
      "Cuando le dimos 55 % a «más de 2,5 goles», los hubo 56 de cada 100 veces.",
    );
    const table = text(goals.slice(goals.indexOf('data-testid="said-bins-OU"')));
    expect(table).toMatch(/Dijimos Pasó Casos/);
    expect(table).toMatch(/45 % 44 % 220 55 % 56 % 250/);
    expect(table).toContain("569 partidos terminados.");
    expect(table).toContain("No salen los grupos con menos de 30 casos.");
    // the bar is for the eyes: the figures beside it say it
    expect(goals).toMatch(/<td aria-hidden="true"[^>]*><div/);
    // a forecast that has not been proven gives no figure, and says it
    expect(html).toMatch(/data-testid="said-1X2" data-state="off"/);
    expect(text(html)).toContain(
      "Este pronóstico todavía no se publica: no lo hemos comprobado con suficientes partidos.",
    );
    expect(html).not.toContain('data-testid="said-bins-1X2"');
    expect(text(html)).toContain("La barra es lo que dijimos; la raya, lo que pasó.");
  });

  test("one forecast at a time without columns, the first of the page's order chosen", async () => {
    setLocale("es");
    const html = await render(<SaidBlock data={TODAY} />);
    expect(html).toContain('data-testid="said-which"');
    expect(html).toContain('data-testid="said-1X2"');
    expect(html).not.toContain('data-testid="said-OU"');
  });

  test("the picks join once a range of them has enough cases; a forecast without matches is not offered", () => {
    const data: Transparency = {
      ...TODAY,
      forecasts: TODAY.forecasts.map((f) => (f.market === "BTTS" ? { ...f, matches: 0 } : f)),
      picks_calibration: { n: 40, bins: [bin("0.5", "0.55", "0.54", 31)], omitted: 9 },
    };
    expect(checkedOf(data).map((c) => [c.key, c.state, c.count])).toEqual([
      ["1X2", "off", 0],
      ["OU", "ok", 569],
      ["picks", "ok", 40],
    ]);
    expect(checkedOf({ ...TODAY, picks_calibration: { n: 3, bins: [], omitted: 0 } })).toHaveLength(
      3,
    );
    const few = TODAY.forecasts.map((f) => (f.market === "OU" ? { ...f, bins: [] } : f));
    expect(checkedOf({ ...TODAY, forecasts: few })[1]?.state).toBe("small");
  });

  test("the sentence takes the fifties; without them, the range with most cases", () => {
    const a = bin("0.2", "0.25", "0.25", 900);
    const b = bin("0.5", "0.55", "0.54", 40);
    expect(leadBin([a, b])).toBe(b);
    expect(leadBin([bin("0.1", "0.15", "0.1", 40), a])).toBe(a);
    expect(leadBin([])).toBeNull();
  });
});

describe("«Cómo le va a PrediGol» with picks", () => {
  test("the picks first, with how they ended and their figures; units and the return only with their margin", async () => {
    setLocale("es");
    const html = await render(<TransparencyBody data={HISTORY} list={<p>lista</p>} />);
    const shown = text(html);
    expect(html).toContain('data-picks="some"');
    expect(shown).not.toContain("Todavía no hemos publicado ningún pick");
    const picks = text(
      html.slice(
        html.indexOf('data-testid="transparency-picks"'),
        html.indexOf('data-testid="transparency-columns"'),
      ),
    );
    // thirty days first: 33 picks, how they ended, and each figure with what stands behind it
    expect(picks).toMatch(/33 picks/);
    expect(picks).toContain("15 ganados · 13 perdidos · 1 por jugar");
    expect(picks).toMatch(/Acierto 54 % 15 de 28/);
    expect(picks).toMatch(/Unidades \+0,75 u/);
    expect(picks).toMatch(/Rentabilidad \+2,4 % ± 18 puntos/);
    expect(picks).toContain("Con menos de 100 picks terminados, la suerte todavía pesa mucho.");
    expect(shown).toContain("lista");
    expect(shown).not.toMatch(NEVER.es);
    expect(shown).not.toMatch(/transparency\./);
  });

  test("few picks: how they ended and why there are no units, said once", async () => {
    setLocale("es");
    const few = period("30d", { published: 7, pending: 1, won: 4, lost: 2, settled: 6 });
    const data = {
      ...HISTORY,
      periods: [few, few, { ...few, period: "all" as const }],
      markets: [{ ...ZERO, market: "other", published: 7 }],
      line_value: TODAY.line_value,
      parlays: TODAY.parlays,
    };
    const html = await render(<TransparencyBody data={data} />);
    expect(html).not.toContain('data-testid="transparency-roi"');
    expect(html).not.toContain('data-testid="transparency-units"');
    expect(
      text(html).match(/Con 6 picks terminados no damos unidades ni rentabilidad/g),
    ).toHaveLength(1);
    // «Otros» alone, a value nobody can average and parlays that were not: not drawn
    for (const block of ["markets", "line-value", "parlays"])
      expect(html).not.toContain(`data-testid="transparency-${block}"`);
  });

  test("a period without picks says so instead of a row of zeros", async () => {
    setLocale("es");
    const data = { ...HISTORY, periods: [HISTORY.periods[0]!, period("30d"), HISTORY.periods[2]!] };
    const html = await render(<TransparencyBody data={data} />);
    expect(html).toContain('data-testid="transparency-picks-none"');
    expect(text(html)).toContain("Ningún pick en estos días.");
    expect(html).not.toContain('data-testid="transparency-published"');
  });

  test("by kind of bet, the parlays there have been, the line value and the days without picks", async () => {
    setLocale("es");
    const html = await render(<TransparencyBody data={HISTORY} />);
    const shown = text(html);
    expect(html).toContain('data-testid="transparency-markets-table"');
    expect(shown).toContain("En «Otros», los que tienen menos de 25 picks terminados.");
    const daily = text(html.slice(html.indexOf('data-testid="transparency-parlay-daily"')));
    expect(daily).toMatch(
      /Parlay del día 4 2 ganados · 1 perdido · 1 por jugar 1 ganado con una selección devuelta o anulada\./,
    );
    expect(text(html.slice(html.indexOf('data-testid="transparency-parlay-multiday"')))).toMatch(
      /De varios días 1 1 anulado/,
    );
    expect(shown).toMatch(/Valor de línea .*En promedio \+2,6 % 25 picks/);
    expect(shown).toContain("La cuota justa se toma unos 176 minutos antes de empezar.");
    expect(shown).toContain("22 de los últimos 22 días.");
    expect(shown).toContain("Contado hasta el");
  });

  test("a stretch with picks every day has nothing missing to list", async () => {
    setLocale("es");
    const days = {
      ...TODAY.days,
      with_picks: 22,
      without: 0,
      reasons: {},
      stops: {},
      items: [],
      measured: 0,
    };
    const html = await render(<TransparencyBody data={{ ...HISTORY, days }} />);
    expect(text(html)).toContain("En los últimos 22 días hubo picks todos los días.");
    expect(html).not.toContain('data-testid="transparency-missing"');
  });

  test("in English, the same page and the same guards", async () => {
    setLocale("en");
    const shown = text(await render(<TransparencyBody data={HISTORY} />));
    expect(shown).toContain("Our picks");
    expect(shown).toContain("+2.4% ± 18 points");
    expect(shown).toContain("With fewer than 100 finished picks, luck still weighs a lot.");
    expect(shown).toContain("Daily parlay");
    expect(shown).not.toMatch(/transparency\./);
    expect(shown).not.toMatch(NEVER.en);
    setLocale("es");
  });
});

describe("«Cómo se decide un pick»", () => {
  test("how PrediGol counts: each rule in plain words with its day, and never the server's version", async () => {
    setLocale("es");
    const data: Transparency = {
      ...TODAY,
      definitions: [
        ...TODAY.definitions,
        { key: "sample", version: "se-v1", since: "2026-10-26" },
        { key: "calibration", version: "calibration-v2", since: "2026-10-23" },
        { key: "later" as never, version: "x", since: "2026-12-01" },
      ],
    };
    const html = await render(<Rules data={data} />);
    const shown = text(html);
    expect(shown).toContain("Rentabilidad Desde el 4 oct 2026");
    expect(shown).toContain("Con menos de 25 terminados no damos unidades ni rentabilidad.");
    expect(shown).toContain("en los últimos 90 días.");
    expect(html).not.toContain("rule-later");
    expect(shown).not.toMatch(/-v1|flat-1u|transparency\./);
    expect(await render(<Rules data={{ ...TODAY, definitions: [] }} />)).toBe("");
  });

  test("its steps are the ones a pick's own explanation lists, in the same order", () => {
    expect([...DECISION_STEPS]).toEqual([...HOW_STEPS]);
    setLocale("es");
    for (const step of DECISION_STEPS)
      expect(t(`transparency.how.steps.${step}`)).not.toContain("transparency.");
  });
});

const PICK: PublishedPick = {
  day: "2026-11-05",
  kickoff_at: "2026-11-05T20:00:00Z",
  published_at: "2026-11-05T14:00:00Z",
  competition: "Liga Ejemplo",
  country: "Colombia",
  home: "Equipo A",
  away: "Equipo B",
  market: "OU",
  selection: "Over",
  line: "2.50",
  odds: "2.000",
  p_model: "0.550000",
  p_market: "0.500000",
  result: "WIN",
  units: "1.0000",
  score_home: 2,
  score_away: 1,
};

describe("the published picks one by one", () => {
  const noop = () => undefined;

  test("each pick with its odds, what each side gave it and how it ended, in three lines", async () => {
    setLocale("es");
    setTimeZone("America/Bogota");
    const items: PublishedPick[] = [
      PICK,
      {
        ...PICK,
        home: "Equipo C",
        away: "Equipo D",
        market: "1X2",
        selection: "Home",
        line: "0.00",
        odds: "3.000",
        result: "LOSS",
        units: "-1.0000",
        score_home: 0,
        score_away: 1,
      },
      {
        ...PICK,
        home: "Equipo E",
        away: "Equipo F",
        result: "PENDING",
        units: null,
        score_home: null,
        score_away: null,
      },
    ];
    const html = await render(
      <PickListView items={items} total={36} hasMore loadingMore={false} onMore={noop} />,
    );
    const shown = text(html);
    expect(html.match(/data-testid="published-pick"/g)).toHaveLength(3);
    for (const r of ["WIN", "LOSS", "PENDING"]) expect(html).toContain(`data-result="${r}"`);
    expect(shown).toContain("Equipo A – Equipo B 2–1 Ganado");
    expect(shown).toContain("Más de 2,5 goles a 2,00 +1,00 u");
    expect(shown).toContain("PrediGol 55 % · casas 50 %");
    expect(shown).toContain("Liga Ejemplo");
    expect(shown).toContain("Gana Equipo C a 3,00 −1,00 u");
    expect(shown).toContain("Perdido");
    expect(shown).toContain("Equipo E – Equipo F Pendiente");
    expect(shown).toContain("3 de 36");
    // the system's button: 44 px to a finger (tap-y)
    expect(html).toMatch(/data-testid="transparency-list-more"[^>]*tap-y/);
    expect(shown).not.toMatch(/transparency\.|records\.status/);
    expect(shown).not.toMatch(NEVER.es);
  });

  test("the last page has no «ver más»; without picks there is no list", async () => {
    setLocale("es");
    const last = await render(
      <PickListView items={[PICK]} total={1} hasMore={false} loadingMore={false} onMore={noop} />,
    );
    expect(last).not.toContain('data-testid="transparency-list-more"');
    const none = await render(
      <PickListView items={[]} total={0} hasMore={false} loadingMore={false} onMore={noop} />,
    );
    expect(none).toBe("");
  });

  test("in English", async () => {
    setLocale("en");
    const shown = text(
      await render(
        <PickListView items={[PICK]} total={9} hasMore loadingMore={false} onMore={noop} />,
      ),
    );
    expect(shown).toContain("One by one");
    expect(shown).toContain("Over 2.5 goals at 2.00");
    expect(shown).toContain("PrediGol 55% · bookmakers 50%");
    expect(shown).toContain("1 of 9");
    expect(shown).toContain("See more picks");
    expect(shown).not.toMatch(/transparency\.|records\.status/);
    setLocale("es");
  });

  test("the tone of a result and the score", () => {
    expect(["WIN", "HALF_WIN"].map((r) => resultTone(r as PublishedPick["result"]))).toEqual([
      "positive",
      "positive",
    ]);
    expect(["LOSS", "HALF_LOSS"].map((r) => resultTone(r as PublishedPick["result"]))).toEqual([
      "negative",
      "negative",
    ]);
    expect(
      ["PUSH", "VOID", "PENDING"].map((r) => resultTone(r as PublishedPick["result"])),
    ).toEqual(["neutral", "neutral", "neutral"]);
    expect(scoreText(2, 1)).toBe("2–1");
    expect(scoreText(null, null)).toBeNull();
    expect(scoreText(0, null)).toBeNull();
  });
});

describe("the page's words", () => {
  test("a day is never moved by the reader's time zone", () => {
    setLocale("es");
    setTimeZone("America/Bogota");
    expect(dayText("2026-10-04")).toBe("4 oct 2026");
    setTimeZone("Asia/Tokyo");
    expect(dayText("2026-10-04")).toBe("4 oct 2026");
    setTimeZone("America/Bogota");
  });

  test("what was missing: the commonest first, a tie to the earlier filter, and the reason of a day with nothing measured", () => {
    expect(missingOf({ ...TODAY.days, stops: { market: 3, calibration: 3, ev: 5 } })).toEqual([
      ["stops.ev", 5],
      ["stops.market", 3],
      ["stops.calibration", 3],
      ["reasons.no_matches", 1],
    ]);
    expect(missingOf({ ...TODAY.days, stops: {}, items: [] })).toEqual([]);
    expect(matchesOf(TODAY.days)).toBe(200);
  });

  test("how a tally ended, only what there is", () => {
    setLocale("es");
    expect(countsText({ ...ZERO, published: 4, won: 1, half_won: 1, push: 2 })).toBe(
      "1\u00a0ganado · 1\u00a0medio\u00a0ganado · 2\u00a0devueltos",
    );
    expect(countsText(ZERO)).toBe("");
  });

  test("the sample's note", () => {
    setLocale("es");
    expect(sampleNote(ZERO, 100)).toBeNull();
    expect(sampleNote({ ...ZERO, published: 3, pending: 3 }, 100)).toBeNull();
    expect(sampleNote({ ...ZERO, published: 1, won: 1, settled: 1 }, 100)).toContain(
      "Con 1 pick terminado",
    );
    const big = {
      ...ZERO,
      published: 200,
      settled: 150,
      units: "1",
      roi: "0.0066",
      margin: "0.0816",
      conclusive: true,
    };
    expect(sampleNote(big, 100)).toBeNull();
    expect(sampleNote({ ...big, conclusive: false }, 100)).toContain("Con menos de 100");
  });
});

describe("«Unidades, día a día» (UX-144, BE-044)", () => {
  const SERIES = [
    { day: "2026-10-11", settled: 10, units: "1.20" },
    { day: "2026-10-18", settled: 18, units: "-1.10" },
    { day: "2026-11-09", settled: 42, units: "3.10" },
  ];

  test("the axis keeps the zero and whole units; the points spread by date, the lowest one found", () => {
    expect(unitTicks(-1.1, 3.1)).toEqual([-2, 0, 2, 4]);
    expect(unitTicks(0.2, 0.8)).toEqual([0, 1]);
    const g = geometry(SERIES)!;
    expect(g.lowest).toBe(1);
    expect(g.points[0]!.x).toBeLessThan(g.points[1]!.x);
    // a week then three: the second gap is wider than the first
    expect(g.points[2]!.x - g.points[1]!.x).toBeGreaterThan(g.points[1]!.x - g.points[0]!.x);
    expect(geometry([])).toBeNull();
  });

  test("the chart with its words and its table; without points, or with an older API, nothing", async () => {
    setLocale("es");
    const html = await render(<TransparencyBody data={{ ...HISTORY, series: SERIES }} />);
    expect(html).toContain('data-testid="transparency-units-chart"');
    expect(html).toContain('data-testid="transparency-units-table"');
    expect(text(html)).toContain("Van +3,10 u");
    expect(text(html)).toContain("Lo más bajo: −1,10 u, el 18 oct 2026");
    for (const data of [HISTORY, { ...HISTORY, series: [] }])
      expect(await render(<TransparencyBody data={data} />)).not.toContain(
        'data-testid="transparency-units"',
      );
  });
});

describe("the page's index on a phone and a tablet (UX-253; canvas sheet T08, decision C-05)", () => {
  const noop = () => undefined;
  const strip = (html: string) =>
    /<nav [^>]*data-testid="transparency-index"[\s\S]*?<\/nav>/.exec(html)?.[0] ?? "";
  /** The strip's links as [the part's id, the words on the chip]. */
  const links = (html: string): [string, string][] =>
    [...strip(html).matchAll(/<a [^>]*href="#([^"]+)"[^>]*>([\s\S]*?)<\/a>/g)].map((m) => [
      m[1] ?? "",
      text(m[2] ?? "").trim(),
    ]);
  const list = (
    <PickListView items={[PICK]} total={1} hasMore={false} loadingMore={false} onMore={noop} />
  );

  test("names the page's parts in the order a phone reads them, and every link has its part", async () => {
    setLocale("es");
    const html = await render(<TransparencyBody data={HISTORY} list={list} />);
    expect(links(html)).toEqual([
      ["transparency-picks", "Resumen"],
      ["transparency-said", "Porcentajes"],
      ["transparency-list", "Uno a uno"],
      ["transparency-days", "Días sin picks"],
    ]);
    // each link leads somewhere, and the chips follow the page: a tap never jumps backwards past the next chip
    const at = links(html).map(([id]) => html.indexOf(` id="${id}"`));
    expect(at.every((i) => i > 0)).toBe(true);
    expect([...at].sort((a, b) => a - b)).toEqual(at);
    // the strip is the first thing of the body, above the summary
    expect(html.indexOf('data-testid="transparency-index"')).toBeLessThan(
      html.indexOf('data-testid="transparency-picks"'),
    );
    expect(strip(html)).toContain('aria-label="Partes de esta página"');
  });

  test("with nothing published the page is two blocks: no index", async () => {
    expect(await render(<TransparencyBody data={TODAY} list={list} />)).not.toContain(
      'data-testid="transparency-index"',
    );
  });

  test("the first part is the one marked before any scroll, and at a desk the strip is not drawn", async () => {
    setLocale("es");
    const html = await render(<TransparencyBody data={HISTORY} list={list} />);
    const marked = [...strip(html).matchAll(/<a [^>]*aria-current="true"[^>]*>/g)];
    expect(marked.length).toBe(1);
    expect(marked[0]?.[0]).toContain('href="#transparency-picks"');
    const nav = /<nav [^>]*data-testid="transparency-index"[^>]*>/.exec(html)?.[0] ?? "";
    // below 1024 px only (the desk keeps the page as it was), stuck under the top bar
    expect(nav).toMatch(/class="[^"]*\blg:hidden\b/);
    expect(nav).toMatch(/class="[^"]*\bsticky\b/);
    // a strip that scrolls sideways carries its arrows' wrapper (the layout guard, AP-Q04)
    expect(strip(html)).toContain('data-strip-arrows=""');
  });

  test("a part reached by a link stops clear of the top bar and of the strip", async () => {
    const html = await render(<TransparencyBody data={HISTORY} list={list} />);
    for (const [id] of links(html)) {
      const tag = new RegExp(`<[a-z]+ [^>]*id="${id}"[^>]*>`).exec(html)?.[0] ?? "";
      expect(tag).toContain("scroll-mt-");
    }
  });

  test("in English, and without the list", async () => {
    setLocale("en");
    const html = await render(<TransparencyBody data={HISTORY} list={list} />);
    expect(links(html).map(([, label]) => label)).toEqual([
      "Summary",
      "Percentages",
      "One by one",
      "Days without picks",
    ]);
    setLocale("es");
    expect(transparencyParts({ list: false }).map((p) => p.id)).toEqual([
      "transparency-picks",
      "transparency-said",
      "transparency-days",
    ]);
  });

  test("the part being read is the lowest one whose top has passed the line under the strip", () => {
    const tops = (a: number, b: number, c: number) =>
      [
        ["a", a],
        ["b", b],
        ["c", c],
      ] as const;
    // at the top of the page nothing has passed the line: the first
    expect(activePart(tops(140, 900, 2400), 120)).toBe("a");
    // the second part's title reaches the line
    expect(activePart(tops(-700, 120, 1600), 120)).toBe("b");
    expect(activePart(tops(-700, 121, 1600), 120)).toBe("a");
    // far down the page: the last one that passed, whatever the order they are given in
    expect(activePart(tops(-3000, -2200, -40), 120)).toBe("c");
    expect(
      activePart(
        [
          ["c", -40],
          ["a", -3000],
          ["b", -2200],
        ],
        120,
      ),
    ).toBe("c");
    expect(activePart([], 120)).toBeNull();
  });
});

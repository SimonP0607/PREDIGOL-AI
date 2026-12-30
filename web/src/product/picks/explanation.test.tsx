/// <reference types="bun" />
/**
 * «¿Por qué este pick?» (plan UX, B3; UX-510): the five layers written from the API's values with the reader's templates, the
 * conclusion and why it has value first and in view, the state in words with its reason, a pick of the day's state when it was chosen,
 * the review only while it is applied, and the notice «no garantiza · +18» closing every explanation.
 */
import { afterAll, describe, expect, test } from "bun:test";
import type { ReactNode } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import {
  createMemoryHistory,
  createRootRoute,
  createRouter,
  RouterProvider,
} from "@tanstack/react-router";
import type { PickExplanation } from "@/lib/api/v1/types_explanation";
import { setLocale } from "@/lib/i18n";
import {
  HOW_STEPS,
  LAYERS,
  conclusionText,
  contextEmptyText,
  cardReasons,
  chosenEv,
  contextLines,
  dayText,
  factSubject,
  howText,
  marketLines,
  riskLines,
  serverHighlight,
  serverReason,
} from "./explanation";
import { PickExplanationView, WhyPickButton } from "./WhyPick";
import { leaning } from "./factSubject";

function explanation(over: Partial<PickExplanation> = {}): PickExplanation {
  return {
    pick_id: 41,
    version: "pick-explanation-v1",
    match: {
      fixture_id: 7,
      kickoff_at: "2031-06-16T15:00:00Z",
      status_group: "scheduled",
      competition: {
        id: 1,
        name: "Liga BetPlay",
        country: "Colombia",
        logo_url: null,
        flag_url: null,
      },
      home: { id: 10, name: "Millonarios", logo_url: null },
      away: { id: 11, name: "Santa Fe", logo_url: null },
      score_home: null,
      score_away: null,
      status_short: "NS",
      phase: "scheduled",
    },
    market_key: "1X2",
    selection: "Home",
    line: "0",
    started: false,
    user_status: "RECOMMENDED",
    status_reason: "value",
    context_pending: true,
    day: null,
    reading_shown: true,
    reading_complete: true,
    reading_at: "2031-06-16T11:50:00Z",
    context: [
      {
        code: "form",
        params: {
          side: "home",
          team: "Millonarios",
          n: 5,
          sequence: "WWDLW",
          ppg: 2.0,
          goals_for: 1.8,
          goals_against: 0.6,
        },
        ref: "packet:form.home",
      },
    ],
    narrative: null,
    market: {
      p_model: "0.5000",
      p_low: "0.4500",
      p_high: "0.5500",
      p_market: "0.4300",
      published_odds: "2.300",
      published_bookmaker: "Betplay",
      published_at: "2031-06-15T12:05:00Z",
      odds_now: "2.250",
      bookmaker_now: "Wplay",
      price_at: "2031-06-16T11:30:00Z",
      value_now: true,
    },
    risks: [{ code: "lineups_unconfirmed", params: {}, ref: "packet:lineups" }],
    review: null,
    ...over,
  };
}

const view = (e: PickExplanation) => renderToStaticMarkup(<PickExplanationView e={e} />);

/** Layer 5's link to Transparencia is a router link: rendered inside a router. */
async function inRouter(node: ReactNode): Promise<string> {
  const router = createRouter({
    routeTree: createRootRoute({ component: () => node }),
    history: createMemoryHistory({ initialEntries: ["/"] }),
  });
  await router.load();
  return renderToStaticMarkup(<RouterProvider router={router} />);
}

/** Intl writes «50 %» with a no-break space: compared as plain spaces. */
const plain = (s: string) => s.replace(/[\u00a0\u202f]/g, " ");

afterAll(() => setLocale("es"));

describe("what PrediGol does not have of a match is no reason for a pick nor against it (IA-532, IA-533)", () => {
  const GAPS =
    "De este partido PrediGol no tiene noticias verificadas ni la lista de bajas de cada equipo: no puede saberse quién falta.";
  const NO_RESULTS =
    "PrediGol no tiene resultados recientes de Millonarios en las competiciones que sigue: no puede decirse cómo llega.";
  const told = (risks: Array<{ text: string; refs: string[] }>, away?: string) => ({
    version: "user-narrative-v3",
    written_at: "2031-06-16T11:55:00Z",
    data_at: "2031-06-16T11:50:00Z",
    es: [
      { key: "summary" as const, sentences: [{ text: "Partido de copa.", refs: ["P:fixture"] }] },
      { key: "home" as const, sentences: [{ text: NO_RESULTS, refs: ["P:results.home"] }] },
      ...(away
        ? [{ key: "away" as const, sentences: [{ text: away, refs: ["P:results.away.5"] }] }]
        : []),
      { key: "risks" as const, sentences: risks },
    ],
    en: [],
    sources: [],
  });
  const gaps = { text: GAPS, refs: ["P:missing"] };
  const rumour = { text: "Hay un rumor sin confirmar.", refs: ["E:3"] };

  test("the card says how often it fails, and not that the news are missing", () => {
    setLocale("es");
    const e = explanation({ context: [], risks: [], narrative: told([gaps]) });
    expect(cardReasons(e)).toEqual({
      why: null,
      against: {
        text: "Un pick así falla unas 5 de cada 10 veces.",
        subject: null,
      },
      empty: "No hay nada que destacar de este partido.",
    });
  });

  test("the chronicle's own risk and the other side's facts stay", () => {
    setLocale("es");
    const e = explanation({
      context: [],
      risks: [],
      narrative: told([rumour, gaps], "Nacional perdió sus dos últimos partidos."),
    });
    expect(cardReasons(e).why?.text).toBe("Nacional perdió sus dos últimos partidos.");
    expect(cardReasons(e).against?.text).toBe("Hay un rumor sin confirmar.");
  });

  test("the counts of the markets to watch are no reason, for nor against (UX-418, IA-538)", () => {
    setLocale("es");
    const chronicle = told([rumour], "Nacional perdió sus dos últimos partidos.");
    const text = "Más de 2,5 goles: pasó en 9 de los últimos 10.";
    const markets = { key: "markets" as const, sentences: [{ text, refs: ["P:markets.goals"] }] };
    const e = explanation({
      context: [],
      risks: [],
      narrative: { ...chronicle, es: [...chronicle.es, markets] },
    });
    const said = JSON.stringify([cardReasons(e), riskLines(e)]);
    expect(said).toContain("Hay un rumor sin confirmar.");
    expect(said).not.toContain("2,5 goles");
  });

  test("the page of the pick tells it, after the risks, and never in the place of the reading's", () => {
    setLocale("es");
    expect(riskLines(explanation({ narrative: told([rumour, gaps]) })).slice(-2)).toEqual([
      "Hay un rumor sin confirmar.",
      GAPS,
    ]);
    const read = riskLines(explanation());
    expect(riskLines(explanation({ narrative: told([gaps]) }))).toEqual([...read, GAPS]);
  });
});

describe("the five layers' lines", () => {
  test("the conclusion is one sentence over PrediGol's probability and the market's", () => {
    setLocale("es");
    expect(plain(conclusionText(explanation()))).toBe(
      "PrediGol le da un 50 % a «Gana Millonarios»; las casas, un 43 %.",
    );
    const alone = explanation({ market: { ...explanation().market, p_market: null } });
    expect(plain(conclusionText(alone))).toBe("PrediGol le da un 50 % a «Gana Millonarios».");
    setLocale("en");
    expect(conclusionText(explanation())).toContain("the bookmakers, 43%");
  });

  test("the context is the chronicle when there is one, otherwise the reading's facts, and says why it is empty", () => {
    setLocale("es");
    expect(contextLines(explanation())).toEqual([
      "Millonarios ganó 3, empató 1 y perdió 1 de sus últimos 5 partidos: 1,8 goles a favor y 0,6 en contra por partido.",
    ]);
    const narrated = explanation({
      narrative: {
        version: "user-narrative-v3",
        written_at: "2031-06-16T11:55:00Z",
        data_at: "2031-06-16T11:50:00Z",
        es: [
          {
            key: "summary",
            sentences: [{ text: "Partido de la jornada 9.", refs: ["P:fixture"] }],
          },
          {
            key: "home",
            sentences: [{ text: "Millonarios llega cuarto.", refs: ["P:stakes.home"] }],
          },
          {
            key: "away",
            sentences: [{ text: "Nacional lleva tres sin ganar.", refs: ["P:streak.away"] }],
          },
          {
            key: "risks",
            sentences: [{ text: "Hay un rumor sin confirmar.", refs: ["E:3"] }],
          },
        ],
        en: [
          {
            key: "home",
            sentences: [{ text: "Millonarios are fourth.", refs: ["P:stakes.home"] }],
          },
        ],
        sources: [],
      },
    });
    expect(contextLines(narrated)).toEqual([
      "Millonarios llega cuarto.",
      "Nacional lleva tres sin ganar.",
    ]);
    expect(riskLines(narrated)).toContain("Hay un rumor sin confirmar.");
    setLocale("en");
    expect(contextLines(narrated)).toEqual(["Millonarios are fourth."]);
    setLocale("es");
    expect(contextEmptyText(explanation({ context: [], reading_shown: false }))).toBe(
      "Ahora no podemos mostrar los datos de este partido.",
    );
    expect(contextEmptyText(explanation({ context: [], reading_complete: false }))).toBe(
      "Todavía estamos reuniendo los datos de este partido.",
    );
  });

  test("«Escrito con IA» is said only of what an AI wrote, never of a text the code puts together (IA-635)", () => {
    setLocale("es");
    const narrative = {
      version: "idea-words-v1",
      written_at: "2031-06-16T11:55:00Z",
      data_at: "2031-06-16T11:50:00Z",
      es: [
        {
          key: "away" as const,
          sentences: [{ text: "Vemos a Nacional superior.", refs: ["P:form.away"] }],
        },
      ],
      en: [],
      sources: [],
    };
    expect(view(explanation({ narrative }))).toContain("Escrito con IA");
    const basic = view(explanation({ narrative: { ...narrative, level: "basic" } }));
    expect(basic).toContain("Vemos a Nacional superior.");
    expect(basic).not.toContain("Escrito con IA");
    expect(view(explanation())).not.toContain("Escrito con IA");
  });

  test("why it has value: what its odds should be for PrediGol, what it paid when it was chosen and what it pays now", () => {
    setLocale("es");
    expect(marketLines(explanation())).toEqual([
      "Para PrediGol su cuota debería ser 2,00. Cuando lo elegimos pagaba 2,30 en Betplay.",
      "La mejor cuota de ahora es 2,25, en Wplay: todavía paga más de lo que vale.",
    ]);
    const market = explanation().market;
    const less = marketLines(
      explanation({
        market: { ...market, odds_now: "1.95", bookmaker_now: null, value_now: false },
      }),
    );
    expect(less[1]).toBe("La mejor cuota de ahora es 1,95: ya no paga más de lo que vale.");
    // without odds now nothing is said of what they pay
    const gone = marketLines(
      explanation({ market: { ...market, value_now: false, odds_now: null } }),
    );
    expect(gone.slice(1)).toEqual(["Ahora no tenemos una cuota reciente."]);
    const started = marketLines(
      explanation({ started: true, market: { ...market, odds_now: null, value_now: null } }),
    );
    expect(started).toEqual([
      "Para PrediGol su cuota debería ser 2,00. Cuando lo elegimos pagaba 2,30 en Betplay.",
      "El partido ya empezó: esto no se vuelve a calcular.",
    ]);
    // the expected value, by the glossary's own sum: 0,50 × 2,30 − 1
    expect(chosenEv(explanation())).toBeCloseTo(0.15, 6);
  });

  test("the risks: how often it fails, the model's doubt, then the reading's", () => {
    setLocale("es");
    const lines = riskLines(explanation());
    expect(lines[0]).toBe("Un pick así falla unas 5 de cada 10 veces.");
    expect(plain(lines[1] ?? "")).toBe(
      "PrediGol no está del todo seguro: la probabilidad podría estar entre el 45 % y el 55 %.",
    );
    expect(lines.length).toBe(3);
    const noInterval = riskLines(explanation({ market: { ...explanation().market, p_low: null } }));
    expect(noInterval.some((l) => l.includes("no está del todo seguro"))).toBe(false);
  });

  test("how it was decided says what this pick passed - never more", () => {
    setLocale("es");
    expect(howText(explanation())).toBe(
      "Tiene valor con la cuota de ahora, pero no está entre los picks del día: esos pasan los cinco pasos.",
    );
    expect(howText(explanation({ market: { ...explanation().market, value_now: false } }))).toBe(
      "Tenía valor cuando lo elegimos; con la cuota de ahora, ya no.",
    );
    expect(howText(explanation({ started: true }))).toStartWith("Tenía valor cuando lo elegimos.");
    const day = {
      day: "2031-06-16",
      rank: 2,
      stage: "T-6h" as const,
      selected_at: "2031-06-16T09:00:00Z",
      odds: "2.200",
      bookmaker: "Betplay",
      user_status: "CAUTION" as const,
      status_reason: "downgraded" as const,
      context_pending: false,
    };
    expect(howText(explanation({ day }))).toBe("Este pick pasó los cinco pasos.");
    expect(dayText(explanation({ day }))).toMatch(
      /^Pick del día: lo elegimos a las .+, cuando pagaba 2,20\.$/,
    );
    const evaluation = explanation({
      user_status: "EVALUATION",
      status_reason: "evaluation",
      context_pending: false,
      day: { ...day, user_status: "EVALUATION", status_reason: "evaluation" },
    });
    expect(howText(evaluation)).toStartWith("Su modelo todavía no ha superado al mercado");
    expect(dayText(evaluation)).toStartWith("En la selección de evaluación del día");
    expect(HOW_STEPS).toEqual(["model", "value", "risk", "context", "one"]);
  });
});

describe("the explanation's sheet", () => {
  test("the state in words; the sentence and why it has value in view; the other layers folded, in order; the notice last", () => {
    setLocale("es");
    const html = view(explanation());
    expect(html).toContain('data-testid="why-status"');
    expect(html).toContain("Recomendado");
    expect(html).toContain("Sin revisar sus noticias");
    expect(html).toContain("Todavía no cuenta las noticias del partido.");
    const order = LAYERS.map((l) => html.indexOf(`data-testid="why-layer-${l}"`));
    expect(order.every((i) => i >= 0)).toBe(true);
    expect([...order].sort((a, b) => a - b)).toEqual(order);
    expect(html).toMatch(/<details[^>]*open=""[^>]*data-testid="why-layer-market"/);
    expect(html).toContain('data-testid="why-ev"');
    for (const folded of ["context", "risks", "how"])
      expect(html).not.toMatch(
        new RegExp(`<details[^>]*open=""[^>]*data-testid="why-layer-${folded}"`),
      );
    expect(html).toContain('data-testid="disclaimer"');
    expect(html.indexOf('data-testid="disclaimer"')).toBeGreaterThan(order[order.length - 1] ?? 0);
    expect(html).not.toContain('data-testid="why-review"');
    expect(html).not.toContain('data-testid="why-how-more"');
  });

  test("opened from a card, it starts with the reason that card gives; without one, with the two figures (UX-510)", () => {
    setLocale("es");
    const lead = "Millonarios ganó cinco de cinco.";
    const html = renderToStaticMarkup(<PickExplanationView e={explanation()} lead={lead} />);
    const said = /data-testid="why-conclusion">([^<]*)</.exec(html)?.[1];
    expect(said).toBe(lead);
    expect(view(explanation())).toContain("PrediGol le da un");
  });

  test("layer 5 links to «Cómo le va a PrediGol» only when that page is open to the reader", async () => {
    setLocale("es");
    const open = await inRouter(<PickExplanationView e={explanation()} transparency />);
    const link = /<a [^>]*data-testid="why-how-more"[^>]*>/.exec(open)?.[0] ?? "";
    expect(link).toContain('href="/transparency"');
    const closed = await inRouter(<PickExplanationView e={explanation()} transparency={false} />);
    expect(closed).not.toContain('data-testid="why-how-more"');
  });

  test("a pick of the day shows its state when it was chosen when it differs, and the review only while applied", () => {
    setLocale("es");
    const day = {
      day: "2031-06-16",
      rank: 1,
      stage: "T-6h" as const,
      selected_at: "2031-06-16T09:00:00Z",
      odds: "2.200",
      bookmaker: "Betplay",
      user_status: "CAUTION" as const,
      status_reason: "downgraded" as const,
      context_pending: false,
    };
    const html = view(
      explanation({
        day,
        user_status: "NOT_RECOMMENDED",
        status_reason: "rejected",
        context_pending: false,
        review: { decision: "REJECT", positives: [], risks: ["Baja clave confirmada"] },
      }),
    );
    expect(html).toContain('data-testid="why-day"');
    expect(html).toContain('data-testid="why-day-status"');
    expect(html).toContain("Cautela");
    expect(html).toContain("No recomendado");
    expect(html).toContain('data-testid="why-review"');
    expect(html).toContain("Baja clave confirmada");
    const same = view(
      explanation({ day: { ...day, user_status: "RECOMMENDED", context_pending: true } }),
    );
    expect(same).not.toContain('data-testid="why-day-status"');
  });

  test("C-02 1.1: the server's reason leads the conclusion and its highlight shows with source and hour; without them nothing changes", () => {
    setLocale("es");
    const plain = explanation();
    expect(serverReason(plain)).toBeNull();
    expect(serverHighlight(plain)).toBeNull();
    expect(view(plain)).not.toContain('data-testid="why-highlight"');

    const server = explanation({
      intelligence: {
        reader_reason: {
          text_es:
            "PrediGol estima un 44 % para esta selección; el mercado, sin su margen, un 39 %.",
          text_en:
            "PrediGol estimates 44% for this selection; the market, without its margin, 39%.",
        },
        highlight: {
          text_es:
            "La mejor cuota disponible, 2,50, paga más que la cuota justa de la estimación, 2,30.",
          text_en:
            "The best available price, 2.50, pays more than the fair price of the estimate, 2.30.",
          source: { name: "Cuotas de 6 casas de apuestas" },
          as_of: "2026-11-24T18:00:00Z",
        },
      },
    });
    expect(serverReason(server)).toContain("PrediGol estima un 44 %");
    const html = view(server);
    expect(html).toContain("PrediGol estima un 44 %");
    expect(html).not.toContain(conclusionText(server));
    expect(html).toContain('data-testid="why-highlight"');
    expect(html).toContain("Lo que más pesa");
    expect(html).toContain("Cuotas de 6 casas de apuestas");
    setLocale("en");
    expect(serverReason(server)).toContain("PrediGol estimates 44%");
    expect(serverHighlight(server)?.text).toContain("The best available price");
    setLocale("es");
  });

  test("C-02 1.1: a reason that is missing, or a rumour, is never drawn: the figures' own conclusion stays", () => {
    setLocale("es");
    const missing = explanation({
      intelligence: {
        reader_reason: { missing_reason: "sin_datos" },
        highlight: { missing_reason: "sin_datos" },
      },
    });
    expect(serverReason(missing)).toBeNull();
    expect(serverHighlight(missing)).toBeNull();
    expect(view(missing)).toContain(conclusionText(missing));
    const rumour = explanation({
      intelligence: {
        reader_reason: {
          text_es: "Según un rumor, el delantero no juega.",
          text_en: "A rumour says he will not play.",
        },
      },
    });
    expect(serverReason(rumour)).toBeNull();
    expect(view(rumour)).toContain(conclusionText(rumour));
  });

  test("the button is the sheet's own trigger: it says it opens a dialog and asks nothing until it does", () => {
    setLocale("es");
    const html = renderToStaticMarkup(<WhyPickButton pickId={41} testId="why-pick" />);
    expect(html).toMatch(/<button[^>]*aria-haspopup="dialog"/);
    expect(html).toContain('aria-expanded="false"');
    expect(html).toContain('data-testid="why-pick"');
    expect(html).not.toContain('data-testid="why-sheet"');
  });

  test("English", () => {
    setLocale("en");
    const html = view(explanation());
    expect(html).toContain("Recommended");
    expect(html).toContain("News not reviewed yet");
    expect(html).toContain("How we decided");
  });
});

describe("the reasons on a pick's card (level one)", () => {
  test("the favourable line prefers a fact about the team the pick backs, labelled as the chosen team's", () => {
    setLocale("es");
    const e = explanation({
      context: [
        {
          code: "rest_days",
          params: { side: "away", team: "Santa Fe", days: 3 },
          ref: "packet:rest.away",
        },
        ...explanation().context,
      ],
    });
    const r = cardReasons(e);
    expect(r.why?.subject).toBe("chosen");
    expect(r.why?.text).toStartWith("Millonarios ganó 3, empató 1 y perdió 1");
    expect(r.empty).toBeNull();
  });

  test("a fact about the other side is labelled the rival's, so it is not read as the reason for the pick", () => {
    setLocale("es");
    const e = explanation({
      context: [
        {
          code: "streak_winless",
          params: { side: "away", team: "Santa Fe", n: 4 },
          ref: "packet:streak.away",
        },
      ],
    });
    expect(cardReasons(e).why).toEqual({
      text: "Santa Fe lleva 4 partidos sin ganar.",
      subject: "rival",
    });
    expect(factSubject({ market_key: "OU", selection: "Over" }, e.context[0]!)).toBeNull();
    expect(factSubject({ market_key: "1X2", selection: "Draw" }, e.context[0]!)).toBeNull();
  });

  test("a run of the backed side without a win is never the reason for the pick: it is what weighs against it", () => {
    setLocale("es");
    const winless = {
      code: "streak_winless",
      params: { side: "home", team: "Millonarios", n: 6 },
      ref: "packet:streak.home",
    };
    const e = explanation({ context: [winless], risks: [] });
    const r = cardReasons(e);
    expect(r.why).toBeNull();
    expect(r.empty).toBe("No tenemos un dato a favor de este pick: solo lo que pesa en contra.");
    expect(r.against).toEqual({
      text: "Millonarios lleva 6 partidos sin ganar.",
      subject: "chosen",
    });
    // with a neutral fact beside it, that one is the reason and the run still weighs against
    const withRest = explanation({
      context: [
        winless,
        { code: "rest_days", params: { team: "Millonarios", days: 5 }, ref: "packet:rest" },
      ],
      risks: [],
    });
    const both = cardReasons(withRest);
    expect(both.why?.text).toContain("5");
    expect(both.against?.text).toBe("Millonarios lleva 6 partidos sin ganar.");
  });

  test("a sentence of the chronicle that rests on a fact against the pick is not its reason (it cites the fact's reference)", () => {
    setLocale("es");
    const winless = {
      code: "streak_winless",
      params: { side: "home", team: "Millonarios", n: 6 },
      ref: "packet:streak.home",
    };
    const narrative = (sentences: Array<{ text: string; refs: string[] }>) => ({
      version: "user-narrative-v3",
      written_at: "2031-06-16T11:55:00Z",
      data_at: "2031-06-16T11:50:00Z",
      es: [{ key: "home" as const, sentences }],
      en: [],
      sources: [],
    });
    const contrary = {
      text: "Millonarios no gana en sus últimos seis partidos.",
      refs: ["P:streak.home"],
    };
    const safe = { text: "Millonarios llega con cinco días de descanso.", refs: ["P:rest.home"] };
    const both = cardReasons(
      explanation({ context: [winless], risks: [], narrative: narrative([contrary, safe]) }),
    );
    expect(both.why?.text).toBe(safe.text);
    expect(both.against?.text).toBe("Millonarios lleva 6 partidos sin ganar.");
    const only = cardReasons(
      explanation({ context: [winless], risks: [], narrative: narrative([contrary]) }),
    );
    expect(only.why).toBeNull();
    expect(only.empty).toBe("No tenemos un dato a favor de este pick: solo lo que pesa en contra.");
    // the same sentence about the rival's run (which favours the pick) is kept
    const rivalWinless = { ...winless, params: { ...winless.params, side: "away" } };
    const kept = cardReasons(
      explanation({ context: [rivalWinless], risks: [], narrative: narrative([contrary]) }),
    );
    expect(kept.why?.text).toBe(contrary.text);
  });

  test("a run of the backed side without a loss, or of the rival without a win, are reasons in favour", () => {
    setLocale("es");
    const unbeaten = explanation({
      context: [
        { code: "rest_days", params: { team: "Santa Fe", days: 9 }, ref: "packet:rest" },
        {
          code: "streak_unbeaten",
          params: { side: "home", team: "Millonarios", n: 5 },
          ref: "packet:streak.home",
        },
      ],
    });
    expect(cardReasons(unbeaten).why?.subject).toBe("chosen");
    expect(cardReasons(unbeaten).why?.text).toContain("sin perder");
    // the rival's unbeaten run is not a reason for the backed side
    const rivalRun = explanation({
      context: [
        {
          code: "streak_unbeaten",
          params: { side: "away", team: "Santa Fe", n: 7 },
          ref: "packet:streak.away",
        },
      ],
      risks: [],
    });
    expect(cardReasons(rivalRun).why).toBeNull();
    expect(cardReasons(rivalRun).against?.subject).toBe("rival");
  });

  test("without a reading's fact the card says why there is none, and still shows how often such a pick fails", () => {
    setLocale("es");
    const e = explanation({ context: [], risks: [], reading_complete: false });
    const r = cardReasons(e);
    expect(r.why).toBeNull();
    expect(r.empty).toBe("Todavía estamos reuniendo los datos de este partido.");
    expect(r.against?.text).toContain("de cada 10 veces");
  });

  test("the reading's own risk comes before the base rate", () => {
    setLocale("es");
    const r = cardReasons(explanation());
    expect(r.against?.text).not.toContain("de cada 10");
    expect(r.against?.text.length).toBeGreaterThan(0);
  });
});

describe("a form window without a win or a loss is read as a run (UX-272)", () => {
  const narrative = (sentences: Array<{ text: string; refs: string[] }>) => ({
    version: "user-narrative-v3",
    written_at: "2031-06-16T11:55:00Z",
    data_at: "2031-06-16T11:50:00Z",
    es: [{ key: "home" as const, sentences }],
    en: [],
    sources: [],
  });
  const form = (side: "home" | "away", sequence: string) => ({
    code: "form",
    params: {
      side,
      team: side === "home" ? "Millonarios" : "Santa Fe",
      sequence,
      n: sequence.length,
    },
    ref: `packet:form.${side}`,
  });

  test("leaning follows the sequence of the fact, never a guess", () => {
    expect(leaning("form", "chosen", { sequence: "LLDDDD" })).toBe("against");
    expect(leaning("form", "rival", { sequence: "LLDDDD" })).toBe("for");
    expect(leaning("form", "chosen", { sequence: "WWDDD" })).toBe("for");
    expect(leaning("form", "chosen", { sequence: "WLDDD" })).toBeNull();
    expect(leaning("form", "chosen", { sequence: "LLD" })).toBeNull();
    expect(leaning("form", "chosen", {})).toBeNull();
    expect(leaning("form", null, { sequence: "LLDDDD" })).toBeNull();
  });

  test("a sentence that rests on the form of a side that has not won is not the reason for backing it", () => {
    setLocale("es");
    const e = explanation({
      context: [form("home", "LLDDDD")],
      risks: [],
      narrative: narrative([
        { text: "Millonarios no gana en sus últimos seis partidos.", refs: ["P:form.home"] },
      ]),
    });
    const r = cardReasons(e);
    expect(r.why).toBeNull();
    expect(r.against?.subject).toBe("chosen");
  });

  test("a mixed window stays neutral and can be the reason", () => {
    setLocale("es");
    const r = cardReasons(explanation({ context: [form("home", "WLDDWL")], risks: [] }));
    expect(r.why?.subject).toBe("chosen");
    expect(r.against).not.toBeNull();
  });
});

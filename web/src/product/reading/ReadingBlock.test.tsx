/// <reference types="bun" />
/**
 * ANÁLISIS PREDIGOL (plan UX, A9): the structured reading with every state shown - a skeleton while it loads, the error with
 * its retry, the owner having turned it off (said), a partial reading without the match's context - and the conclusion's
 * caveat - and the chronicle of A11/UX-025 (a paragraph for each side, the sources). The Resumen's one reading (plan Partidos y
 * Match Center, R2): the chronicle's first stretch, or the structured reading as a short running text - never both.
 */
import { afterEach, describe, expect, test } from "bun:test";
import { renderToStaticMarkup } from "react-dom/server";
import { setLocale } from "@/lib/i18n";
import type { Envelope } from "@/lib/api/v1/types";
import type { MatchReading } from "@/lib/api/v1/types_reading";
import { NarrativeLabel, ReadingLeadView, ReadingView, shortLead } from "./ReadingBlock";
import type { ReadingLoad } from "./useReading";

setLocale("es");
afterEach(() => setLocale("es"));

function envelope(
  data: MatchReading | null,
  status: Envelope<null>["status"] = "ok",
): Envelope<MatchReading | null> {
  return {
    status,
    data,
    reason: status === "ok" ? null : "off",
    meta: { generated_at: "2026-10-25T12:00:00Z", api_version: "v1" },
  } as Envelope<MatchReading | null>;
}

const READING: MatchReading = {
  fixture_id: 7,
  version: "reading-v1",
  complete: true,
  data_at: "2026-10-25T10:30:00Z",
  forecast_at: "2026-10-25T09:00:00Z",
  sections: [
    {
      key: "summary",
      facts: [
        { code: "match_intro", params: { competition: "Liga BetPlay" }, ref: "packet:fixture" },
        {
          code: "expected_result",
          params: { outcome: "home", team: "Nacional", probability: 0.48, calibrated: false },
          ref: "forecast:1X2",
        },
      ],
    },
    { key: "market", facts: [{ code: "market_unpriced", params: {}, ref: "packet:market" }] },
    {
      key: "risks",
      facts: [
        { code: "lineups_unconfirmed", params: {}, ref: "packet:lineups" },
        { code: "rumours", params: { count: 2 }, ref: "packet:evidence" },
        { code: "no_external_info", params: {}, ref: "packet:evidence" },
        { code: "a_code_from_the_future", params: {}, ref: "packet:x" },
      ],
    },
    {
      key: "conclusion",
      facts: [
        {
          code: "likely",
          params: {
            market: "1X2",
            outcome: "home",
            team: "Nacional",
            probability: 0.48,
            calibrated: false,
          },
          ref: "forecast:1X2",
        },
      ],
    },
  ],
};

const ok = (data: MatchReading = READING): ReadingLoad => ({
  status: "success",
  envelope: envelope(data),
});

describe("the reading's states", () => {
  test("loading: a skeleton, never a blank", () => {
    const html = renderToStaticMarkup(<ReadingView load={{ status: "pending" }} />);
    expect(html).toContain('aria-busy="true"');
    expect(html).toContain("Análisis PrediGol");
  });

  test("an error: said, with its retry", () => {
    const html = renderToStaticMarkup(
      <ReadingView load={{ status: "error", error: new Error("boom"), retry: () => undefined }} />,
    );
    expect(html).toContain('role="alert"');
  });

  test("the owner turned it off: said, not hidden", () => {
    const html = renderToStaticMarkup(
      <ReadingView load={{ status: "success", envelope: envelope(null, "not_available") }} />,
    );
    expect(html).toContain('data-testid="reading-unavailable"');
    expect(html).toContain("El análisis de este partido no está disponible.");
  });

  test("the sections in order with their sentences, the data's time, the caveat - and an unknown code left out", () => {
    const html = renderToStaticMarkup(<ReadingView load={ok()} />);
    // one line says what it is made of and of when (UX-505)
    expect(html).toMatch(/data-testid="reading-label">Escrito con los datos de PrediGol de/);
    const order = ["summary", "market", "risks", "conclusion"].map((k) =>
      html.indexOf(`data-testid="reading-section-${k}"`),
    );
    expect(order.every((i) => i >= 0)).toBe(true);
    expect([...order].sort((a, b) => a - b)).toEqual(order);
    expect(html).toContain("Hay 2 rumores sin confirmar: no cuentan como hechos.");
    expect(html).not.toContain("a_code_from_the_future");
    expect(html).toContain('data-testid="reading-caveat"');
    expect(html).not.toContain("Sale de sus cuotas"); // the market had no price
    expect(html).not.toContain('data-testid="reading-partial"');
  });

  test("Contexto and Datos tell each side under its crest and name; a fact about the match stays above them (lámina P04)", () => {
    const reading: MatchReading = {
      ...READING,
      sections: [
        {
          key: "context",
          facts: [
            { code: "rest_days", params: { team: "Nacional", days: 4 }, ref: "packet:rest" },
            { code: "rest_days", params: { team: "Millonarios", days: 6 }, ref: "packet:rest" },
            { code: "lineups_unconfirmed", params: {}, ref: "packet:lineups" },
          ],
        },
        ...READING.sections.filter((x) => x.key === "risks"),
      ],
    };
    const html = renderToStaticMarkup(
      <ReadingView
        load={ok(reading)}
        teams={{
          home: "Nacional",
          away: "Millonarios",
          homeLogo: "https://media.api-sports.io/football/teams/7.png",
        }}
      />,
    );
    const home = html.indexOf('data-testid="reading-side-home"');
    const away = html.indexOf('data-testid="reading-side-away"');
    expect(home).toBeGreaterThan(-1);
    expect(away).toBeGreaterThan(home);
    expect(html).toContain('src="/media/football/teams/7.s.png"');
    // the fact that names no team is above the side cards
    expect(html.indexOf('data-code="lineups_unconfirmed"')).toBeLessThan(home);
    expect(html).toContain("border-warning/30"); // «Riesgos» in its own box
  });

  test("the market, the risks and the conclusion are cards two by two at the desk, and one with nothing to say is left out (UX-448)", () => {
    const cards = (sections: MatchReading["sections"]) =>
      [
        ...renderToStaticMarkup(<ReadingView load={ok({ ...READING, sections })} />).matchAll(
          /data-testid="reading-section-(\w+)" data-beside="(\w+)"/g,
        ),
      ].map((m) => `${m[1]} ${m[2]}`);
    expect(cards(READING.sections)).toEqual(["market true", "risks true", "conclusion false"]);
    const unknown = { code: "a_code_from_the_future", params: {}, ref: "x" };
    expect(
      cards(READING.sections.map((x) => (x.key === "risks" ? { ...x, facts: [unknown] } : x))),
    ).toEqual(["market true", "conclusion true"]);
  });

  test("without the teams' names the sections stay a plain list", () => {
    const reading: MatchReading = {
      ...READING,
      sections: [
        {
          key: "context",
          facts: [{ code: "rest_days", params: { team: "Nacional", days: 4 }, ref: "packet:rest" }],
        },
      ],
    };
    const html = renderToStaticMarkup(<ReadingView load={ok(reading)} />);
    expect(html).not.toContain("reading-side-home");
    expect(html).toContain("Nacional");
  });

  test("a match without its context: a partial reading that says so", () => {
    const html = renderToStaticMarkup(
      <ReadingView load={ok({ ...READING, complete: false, data_at: null })} />,
    );
    expect(html).toContain('data-testid="reading-partial"');
  });
});

const NARRATIVE: MatchReading["narrative"] = {
  version: "user-narrative-v3",
  written_at: "2026-10-25T10:40:00Z",
  data_at: "2026-10-25T10:30:00Z",
  es: [
    {
      key: "summary",
      sentences: [{ text: "Partido de la Liga BetPlay en Medellín.", refs: ["P:fixture"] }],
    },
    {
      key: "home",
      sentences: [
        { text: "Nacional viene de ganar 2-1 al Junior.", refs: ["P:results.home.1"] },
        { text: "Según Win Sports, su capitán es baja.", refs: ["E:11"] },
      ],
    },
    {
      key: "away",
      sentences: [{ text: "Millonarios empató 0-0 con el Cali.", refs: ["P:results.away.1"] }],
    },
    {
      key: "risks",
      sentences: [{ text: "Hay un rumor sin confirmar sobre el portero.", refs: ["E:12"] }],
    },
  ],
  en: [
    {
      key: "summary",
      sentences: [{ text: "A Liga BetPlay match in Medellín.", refs: ["P:fixture"] }],
    },
    {
      key: "home",
      sentences: [
        { text: "Nacional come off a 2-1 win over Junior.", refs: ["P:results.home.1"] },
        { text: "According to Win Sports, its captain is out.", refs: ["E:11"] },
      ],
    },
    {
      key: "away",
      sentences: [{ text: "Millonarios drew 0-0 with Cali.", refs: ["P:results.away.1"] }],
    },
    {
      key: "risks",
      sentences: [{ text: "There is an unconfirmed rumour about the goalkeeper.", refs: ["E:12"] }],
    },
  ],
  sources: [{ name: "Win Sports" }, { name: "rumores.example" }],
};
const TEAMS = { home: "Nacional", away: "Millonarios" };

describe("a chronicle that is still the same (UX-602)", () => {
  const label = (over: object = {}, lookedAt: string | null = "2026-10-27T19:59:00Z") =>
    renderToStaticMarkup(
      <NarrativeLabel narrative={{ ...NARRATIVE!, ...over }} lookedAt={lookedAt} />,
    ).replace(/[\u00a0\u202f]/g, " ");

  test("says when the match was last looked at, after the hour of its data", () => {
    expect(label()).toMatch(/PrediGol del 25 oct.*\. .*Revisado el 27 oct.*: sigue igual/);
    expect(label({ level: "basic" })).toContain("Revisado el 27 oct");
    const now = new Date().toISOString();
    expect(label({}, now)).toContain("Revisado hoy, ");
  });

  test("nothing within the hour, while the next one is written, or for one kept from before the match", () => {
    for (const html of [
      label({}, "2026-10-25T11:00:00Z"),
      label({}, null),
      label({ refreshing: true }),
      label({ kept_from_before_kickoff: true }),
    ])
      expect(html).not.toContain("sigue igual");
  });

  test("the Resumen says it too, where a reader sees the chronicle first", () => {
    const lead = (lookedAt: string) =>
      renderToStaticMarkup(
        <ReadingLeadView
          load={ok({ ...READING, narrative: NARRATIVE!, data_at: lookedAt })}
          compact
        />,
      );
    expect(lead("2026-10-27T19:59:00Z")).toContain("sigue igual");
    expect(lead(NARRATIVE!.data_at)).not.toContain("sigue igual");
  });
});

describe("the chronicle (A11, UX-025)", () => {
  test("shown first, labelled as written with AI and checked, with the time of its data", () => {
    const html = renderToStaticMarkup(
      <ReadingView load={ok({ ...READING, narrative: NARRATIVE })} teams={TEAMS} />,
    );
    expect(html).toContain('data-testid="reading-narrative"');
    expect(html).toContain("Escrito con IA y comprobado con los datos de PrediGol de");
    expect(html).not.toContain("Escrito con los datos de PrediGol");
    expect(html.split("Escrito con")).toHaveLength(2);
    // a score never ends a line in half (UX-421)
    expect(html).toContain(
      'Nacional viene de ganar <span class="whitespace-nowrap">2-1</span> al Junior.',
    );
    expect(html).toContain('data-refs="P:results.home.1"');
    const chronicle = html.slice(
      html.indexOf('data-testid="reading-narrative"'),
      html.indexOf('data-testid="reading-section-market"'),
    );
    expect(chronicle).not.toContain('data-testid="reading-fact"'); // the chronicle is not the facts
  });

  test("a flowing paragraph for each side under its team's name, in order, then the head-to-head and the risks", () => {
    const html = renderToStaticMarkup(
      <ReadingView load={ok({ ...READING, narrative: NARRATIVE })} teams={TEAMS} />,
    );
    const order = ["summary", "home", "away", "risks"].map((k) =>
      html.indexOf(`data-testid="narrative-section-${k}"`),
    );
    expect(order.every((i) => i >= 0)).toBe(true);
    expect([...order].sort((a, b) => a - b)).toEqual(order);
    expect(html).not.toContain('data-testid="narrative-section-h2h"'); // the match had nothing to say there
    expect(html).not.toContain("<details"); // nothing folds: it is read as a text
    const home = html.slice(
      html.indexOf('data-testid="narrative-section-home"'),
      html.indexOf('data-testid="narrative-section-away"'),
    );
    expect(home.match(/<p /g)?.length).toBe(1); // one paragraph, two sentences
    expect(home.match(/data-testid="narrative-sentence"/g)?.length).toBe(2);
    expect(home).toContain(">Nacional</h3>");
    expect(html).toContain(">Millonarios</h3>");
    expect(html).toContain("Qué puede salir mal");
  });

  test("the markets to watch go before the risks, under their own heading (UX-418)", () => {
    const COUNT =
      "En 9 de los últimos 10 partidos de Nacional y en 7 de los últimos 10 de Millonarios hubo más de 2,5 goles.";
    const es = [
      ...NARRATIVE.es,
      { key: "markets" as const, sentences: [{ text: COUNT, refs: ["P:markets.goals"] }] },
    ];
    const html = renderToStaticMarkup(
      <ReadingView load={ok({ ...READING, narrative: { ...NARRATIVE, es } })} teams={TEAMS} />,
    );
    const at = (k: string) => html.indexOf(`data-testid="narrative-section-${k}"`);
    expect(at("away")).toBeLessThan(at("markets"));
    expect(at("markets")).toBeLessThan(at("risks"));
    expect(html).toContain(">Mercados a mirar</h3>");
    expect(html).toContain(COUNT);
  });

  test("each market has its paragraph, and the note that closes them its own (UX-418, IA-538)", () => {
    const [GOALS, BTTS] = ["P:markets.goals", "P:markets.btts"];
    const say = (text: string, ...refs: string[]) => ({ text, refs });
    const sentences = [
      say("Más de 2,5 goles: pasó en 7 de los últimos 10.", GOALS),
      say("Cuando llegaban así pasó en 62 de cada 100.", GOALS),
      say("Marcan los dos equipos: pasó en 6 de los últimos 10.", BTTS),
      say("Son recuentos de partidos ya jugados.", GOALS, BTTS),
    ];
    const es = [...NARRATIVE.es, { key: "markets" as const, sentences }];
    const html = renderToStaticMarkup(
      <ReadingView load={ok({ ...READING, narrative: { ...NARRATIVE, es } })} teams={TEAMS} />,
    );
    const from = html.indexOf('data-testid="narrative-section-markets"');
    const block = html.slice(from, html.indexOf("</section>", from));
    expect(block.match(/<p /g)).toHaveLength(3);
    expect(block.indexOf("62 de cada 100")).toBeLessThan(block.indexOf("</p>"));
  });

  test("what may be expected goes between the markets and the risks, a paragraph a market, and it is the only one that says the forecast (UX-447, UX-505)", () => {
    const say = (text: string, ...refs: string[]) => ({ text, refs });
    const [RESULT, GOALS] = ["P:forecast.1X2", "P:forecast.OU"];
    const outlook = {
      key: "outlook" as const,
      sentences: [
        say("El desenlace más probable se da algo más de 4 de cada 10 veces.", RESULT),
        say("En goles no se decanta.", GOALS),
        say("Es una expectativa con los datos de hoy, no una promesa.", RESULT, GOALS),
      ],
    };
    const markets = { key: "markets" as const, sentences: [say("Pasó en 7 de 10.", "P:m")] };
    const page = (es: typeof NARRATIVE.es, level?: "basic") =>
      renderToStaticMarkup(
        <ReadingView
          load={ok({ ...READING, narrative: { ...NARRATIVE, es, ...(level ? { level } : {}) } })}
          teams={TEAMS}
        />,
      );
    const html = page([...NARRATIVE.es, outlook, markets]);
    const at = (k: string) => html.indexOf(`data-testid="narrative-section-${k}"`);
    expect(at("markets")).toBeLessThan(at("outlook"));
    expect(at("outlook")).toBeLessThan(at("risks"));
    expect(html).toContain(">Qué puede esperarse</h3>");
    const block = html.slice(at("outlook"), html.indexOf("</section>", at("outlook")));
    expect(block.match(/<p /g)).toHaveLength(3);
    // it says the forecast in words: «Conclusión de PrediGol» would say it again, and with another rounding
    expect(html).not.toContain('data-testid="reading-section-conclusion"');
    expect(page([...NARRATIVE.es, markets])).toContain('data-testid="reading-section-conclusion"');
    // and once, at the foot of the page, that it is not a recommendation
    for (const seen of [html, page([...NARRATIVE.es, outlook], "basic"), page(NARRATIVE.es)]) {
      expect(seen.split("Es lo más probable, no una recomendación.")).toHaveLength(2);
      expect(seen.split('data-testid="reading-caveat"')).toHaveLength(2);
      expect(seen).not.toContain("van aparte");
    }
  });

  test("at the desk what is read against each other goes side by side, and what is alone keeps a readable line (UX-448)", () => {
    const say = (text: string, ...refs: string[]) => ({ text, refs });
    const markets = {
      key: "markets" as const,
      sentences: [say("Goles.", "g"), say("Marcan los dos.", "b"), say("Son recuentos.", "g", "b")],
    };
    const outlook = { key: "outlook" as const, sentences: [say("Lo más probable.", "r")] };
    const page = (es: typeof NARRATIVE.es) =>
      renderToStaticMarkup(
        <ReadingView load={ok({ ...READING, narrative: { ...NARRATIVE, es } })} teams={TEAMS} />,
      );
    const beside = (html: string) =>
      [...html.matchAll(/data-testid="narrative-section-(\w+)" data-beside="true"/g)].map(
        (m) => m[1],
      );
    expect(beside(page([...NARRATIVE.es, markets, outlook]))).toEqual([
      "home",
      "away",
      "markets",
      "outlook",
    ]);
    // the markets with nothing beside them share their own row, and the note goes under both
    const alone = page([...NARRATIVE.es, markets]);
    expect(beside(alone)).toEqual(["home", "away"]);
    const block = alone.slice(alone.indexOf('data-testid="narrative-section-markets"'));
    expect(block.slice(0, block.indexOf("</section>"))).toContain("@3xl:grid-cols-2");
    // one side with nothing to say: the other takes the row
    expect(beside(page(NARRATIVE.es.filter((x) => x.key !== "away")))).toEqual([]);
  });

  test("each part has its mark: a side's crest, both for their history, and an icon for the rest (UX-448, lámina P04)", () => {
    const say = (text: string, ...refs: string[]) => ({ text, refs });
    const es = [
      ...NARRATIVE.es,
      { key: "h2h" as const, sentences: [say("Nacional ganó 3 de los últimos 5.", "P:h2h")] },
      { key: "markets" as const, sentences: [say("Pasó en 7 de 10.", "P:markets.goals")] },
      { key: "outlook" as const, sentences: [say("Lo más probable.", "P:forecast.1X2")] },
    ];
    const teams = {
      ...TEAMS,
      homeLogo: "https://media.api-sports.io/football/teams/7.png",
      awayLogo: "https://media.api-sports.io/football/teams/8.png",
    };
    const html = renderToStaticMarkup(
      <ReadingView load={ok({ ...READING, narrative: { ...NARRATIVE, es } })} teams={teams} />,
    );
    const head = (id: string) => {
      const from = html.indexOf(`data-testid="${id}"`);
      expect(from).toBeGreaterThan(-1);
      return html.slice(from, html.indexOf("</h3>", from));
    };
    const [HOME, AWAY] = ["/media/football/teams/7.png", "/media/football/teams/8.png"];
    const crests = (id: string) => [HOME, AWAY].filter((src) => head(id).includes(`src="${src}"`));
    expect(crests("narrative-section-home")).toEqual([HOME]);
    expect(crests("narrative-section-away")).toEqual([AWAY]);
    expect(crests("narrative-section-h2h")).toEqual([HOME, AWAY]);
    for (const [id, icon] of [
      ["narrative-section-markets", "chart-column"],
      ["narrative-section-outlook", "telescope"],
      ["narrative-section-risks", "triangle-alert"],
      ["reading-section-market", "trending-up"],
    ] as const)
      expect(head(id)).toContain(`lucide-${icon}`);
    // it is decoration: the heading beside it says it in words
    for (const id of ["narrative-section-home", "narrative-section-markets"])
      expect(head(id)).toMatch(/<span aria-hidden="true"[^>]*><(span|img|div)/);
  });

  test("a side's text turns paragraph where it turns to something else, never after one sentence (UX-448)", () => {
    const say = (text: string, ...refs: string[]) => ({ text, refs });
    const page = (sentences: Array<{ text: string; refs: string[] }>) => {
      const es = [NARRATIVE.es[0]!, { key: "home" as const, sentences }];
      const html = renderToStaticMarkup(
        <ReadingView load={ok({ ...READING, narrative: { ...NARRATIVE, es } })} teams={TEAMS} />,
      );
      const from = html.indexOf('data-testid="narrative-section-home"');
      return [...html.slice(from, html.indexOf("</section>", from)).matchAll(/<p .*?<\/p>/g)].map(
        ([p]) => p.match(/data-refs="[^"]*"/g)?.length,
      );
    };
    const [won, last, atHome] = [
      say("Suma 4 victorias.", "P:form.home"),
      say("Perdió el último.", "P:results.home.1"),
      say("En casa no pierde.", "P:dossier.teams.home"),
    ];
    const out = say("No cuenta con dos.", "P:absences.home.1", "P:absences.home.2");
    const scorer = say("Lleva 7 goles.", "P:dossier.players.home");
    const table = say("Ha sumado 10 puntos de 15.", "P:table_form.home.faced");
    const news = say("Según Win Sports, vuelve su capitán.", "E:11");
    // how it arrives, who plays, and the table
    expect(page([won, last, atHome, out, scorer, table])).toEqual([3, 2, 1]);
    // one sentence is not a paragraph of its own: the next one goes with it
    expect(page([won, last, scorer, table])).toEqual([2, 2]);
    // the news tell who plays, as the absences do (UX-458)
    expect(page([won, last, news, out])).toEqual([2, 2]);
    expect(page([won, scorer, atHome, news, last, table])).toEqual([2, 2, 2]);
    // what rests on none of the three goes on with the one before
    expect(page([won, last, say("Lloverá.", "P:weather"), out])).toEqual([3, 1]);
  });

  test("a paragraph that only says what PrediGol does not have is not called a risk (UX-417)", () => {
    const GAPS = {
      text: "De este partido PrediGol no tiene noticias verificadas todavía.",
      refs: ["P:missing"],
    };
    const RUMOUR = { text: "Hay un rumor sin confirmar.", refs: ["E:12"] };
    const page = (sentences: Array<{ text: string; refs: string[] }>) => {
      const es = [...NARRATIVE.es.slice(0, 3), { key: "risks" as const, sentences }];
      const narrative = { ...NARRATIVE, level: "basic" as const, es };
      return renderToStaticMarkup(
        <ReadingView load={ok({ ...READING, narrative })} teams={TEAMS} />,
      );
    };
    expect(page([GAPS])).toContain(">Lo que falta por saber</h3>");
    expect(page([GAPS])).not.toContain("Qué puede salir mal</h3>");
    expect(page([RUMOUR, GAPS])).toContain(">Qué puede salir mal</h3>");
    expect(page([RUMOUR, GAPS])).not.toContain("Lo que falta por saber");
    // what can go wrong and what is not known are two paragraphs (UX-458)
    const told = (html: string) => {
      const from = html.indexOf('data-testid="narrative-section-risks"');
      return html.slice(from, html.indexOf("</section>", from)).match(/<p /g)?.length;
    };
    expect(told(page([RUMOUR, RUMOUR, GAPS]))).toBe(2);
    expect(told(page([GAPS, GAPS]))).toBe(1);
  });

  test("without the teams' names the two sides are still told apart", () => {
    const html = renderToStaticMarkup(
      <ReadingView load={ok({ ...READING, narrative: NARRATIVE })} />,
    );
    expect(html).toContain(">Local</h3>");
    expect(html).toContain(">Visitante</h3>");
  });

  test("the outlets of its news, once; what the bookmakers say and the conclusion keep their own sections", () => {
    const html = renderToStaticMarkup(
      <ReadingView load={ok({ ...READING, narrative: NARRATIVE })} teams={TEAMS} />,
    );
    expect(html).toContain("Fuentes: Win Sports, rumores.example.");
    // the forecast and the market keep their own sections, written from the reading's templates, after the chronicle
    const chronicle = html.indexOf('data-testid="reading-narrative"');
    const conclusion = html.indexOf('data-testid="reading-section-conclusion"');
    expect(conclusion).toBeGreaterThan(chronicle);
    expect(html).toContain('data-testid="reading-caveat"');
    // an outlet known by its address goes without «www.», as in Noticias, and once (UX-458)
    const sources = ["www.fotomac.com.tr", "ajansspor.com", "fotomac.com.tr"].map((name) => ({
      name,
    }));
    const addresses = renderToStaticMarkup(
      <ReadingView load={ok({ ...READING, narrative: { ...NARRATIVE!, sources } })} />,
    );
    expect(addresses).toContain("Fuentes: fotomac.com.tr, ajansspor.com.");
    const noSources = renderToStaticMarkup(
      <ReadingView load={ok({ ...READING, narrative: { ...NARRATIVE!, sources: [] } })} />,
    );
    expect(noSources).not.toContain('data-testid="narrative-sources"');
  });

  test("in the page's language", () => {
    setLocale("en");
    const html = renderToStaticMarkup(
      <ReadingView load={ok({ ...READING, narrative: NARRATIVE })} teams={TEAMS} />,
    );
    expect(html).toContain("Written with AI and checked against PrediGol&#x27;s data");
    expect(html).toContain(
      'Nacional come off a <span class="whitespace-nowrap">2-1</span> win over Junior.',
    );
    expect(html).toContain("What could go wrong");
    expect(html).toContain("Sources: Win Sports, rumores.example.");
    expect(html).not.toContain("viene de ganar");
  });

  test("IA-343: the data summary the code wrote is shown as such - its own label, no AI, no spark", () => {
    const basic = {
      ...NARRATIVE!,
      version: "user-narrative-v0",
      level: "basic" as const,
      sources: [],
    };
    const html = renderToStaticMarkup(
      <ReadingView load={ok({ ...READING, narrative: basic })} teams={TEAMS} />,
    );
    expect(html).toContain('data-testid="reading-narrative"');
    expect(html).toContain('data-level="basic"');
    expect(html).toContain("Escrito con los datos de PrediGol de");
    expect(html).not.toMatch(/con IA|lucide-sparkles/);
  });

  test("a match without data enough for a story: said above the facts, never as a chronicle", () => {
    const html = renderToStaticMarkup(
      <ReadingView load={ok({ ...READING, narrative: null, narrative_state: "insufficient" })} />,
    );
    expect(html).toContain('data-testid="reading-insufficient"');
    expect(html).toContain("Todavía no hay datos suficientes para contar este partido.");
    expect(html).not.toContain('data-testid="reading-narrative"');
    expect(html).toContain("Escrito con los datos de PrediGol de");
    expect(html.indexOf('data-testid="reading-insufficient"')).toBeLessThan(
      html.indexOf('data-testid="reading-fact"'),
    );
    const pending = renderToStaticMarkup(
      <ReadingView load={ok({ ...READING, narrative: null, narrative_state: "pending" })} />,
    );
    expect(pending).not.toContain('data-testid="reading-insufficient"');
    // UX-325: once the match has started or been played there is nothing to wait for - no «Todavía»
    const played = renderToStaticMarkup(
      <ReadingView
        load={ok({ ...READING, narrative: null, narrative_state: "insufficient" })}
        played
      />,
    );
    expect(played).toContain("No hay datos suficientes para contar este partido.");
    expect(played).not.toContain("Todavía no hay datos suficientes");
  });

  test("without a chronicle - or with null - the facts, as A9 shows them", () => {
    for (const reading of [{ ...READING, narrative: null }, READING]) {
      const html = renderToStaticMarkup(<ReadingView load={ok(reading)} />);
      expect(html).not.toContain('data-testid="reading-narrative"');
      expect(html).toContain("Escrito con los datos de PrediGol de");
      expect(html).toContain('data-testid="reading-fact"');
    }
  });
});

describe("once the match is over (UX-275)", () => {
  test("the reading has no way to the Postpartido of its own: the Análisis holds it all", () => {
    expect(renderToStaticMarkup(<ReadingView load={ok()} />)).not.toContain(
      'data-testid="reading-to-postmatch"',
    );
  });
});

const EXPECTED = READING.sections[0]!.facts[1]!;
const PICK = {
  market: "1X2",
  selection: "Home",
  line: 0,
  home: "Nacional",
  away: "Millonarios",
};
const STREAK = {
  code: "streak_unbeaten",
  params: { team: "Nacional", n: 5 },
  ref: "packet:form",
};
const WITH_DERIVED: MatchReading = {
  ...READING,
  sections: [
    ...READING.sections,
    {
      key: "key_points",
      facts: [
        EXPECTED,
        { code: "value_pick", params: { ...PICK, p_model: 0.52, p_market: 0.45 }, ref: "pick:7" },
        STREAK,
      ],
    },
    {
      key: "value",
      facts: [
        { code: "value_pick", params: { ...PICK, p_model: 0.52, p_market: 0.45 }, ref: "pick:7" },
        {
          code: "value_price",
          params: { ...PICK, odds: 2.31, fair_market: 2.21, fair_model: 1.91, taken: false },
          ref: "pick:7",
        },
      ],
    },
    { key: "factors", facts: [STREAK] },
  ],
};

describe("the derived sections (UX-011)", () => {
  test("the full analysis is the six sections: the derived ones repeat them and are read in the Resumen", () => {
    for (const reading of [WITH_DERIVED, { ...WITH_DERIVED, narrative: NARRATIVE }]) {
      const html = renderToStaticMarkup(<ReadingView load={ok(reading)} />);
      for (const key of ["key_points", "value", "factors"])
        expect(html).not.toContain(`reading-section-${key}`);
      expect(html).not.toContain("Puntos clave");
      expect(html).not.toContain("Por qué hay valor");
    }
    const html = renderToStaticMarkup(<ReadingView load={ok(WITH_DERIVED)} />);
    expect(html).toContain('data-testid="reading-section-conclusion"');
    expect(html).not.toContain("PrediGol le da 52 %");
  });
});

const plain = (html: string) => html.replace(/[\u00a0\u202f]/g, " ");
const times = (html: string, needle: string) => html.split(needle).length - 1;

const ARRIVING: MatchReading = {
  ...WITH_DERIVED,
  sections: [
    ...WITH_DERIVED.sections.filter((s) => s.key !== "key_points" && s.key !== "conclusion"),
    {
      key: "conclusion",
      facts: [
        ...READING.sections.find((s) => s.key === "conclusion")!.facts,
        {
          code: "likely",
          params: {
            market: "OU",
            outcome: "over",
            line: "2.5",
            probability: 0.57,
            calibrated: true,
          },
          ref: "forecast:OU",
        },
      ],
    },
    {
      key: "context",
      facts: [
        {
          code: "stakes_pressure",
          params: { side: "home", team: "Nacional", pressure: "title" },
          ref: "packet:stakes.home",
        },
        {
          code: "rest_days",
          params: { side: "home", team: "Nacional", days: 4, matches_14d: 3 },
          ref: "packet:schedule.home",
        },
      ],
    },
    {
      key: "data",
      facts: [
        STREAK,
        {
          code: "key_absences",
          params: { side: "away", team: "Millonarios", count: 2, players: ["Castro", "Pérez"] },
          ref: "packet:absences.away",
        },
      ],
    },
    {
      key: "key_points",
      facts: [
        EXPECTED,
        { code: "value_pick", params: { ...PICK, p_model: 0.52, p_market: 0.45 }, ref: "pick:7" },
        STREAK,
        {
          code: "key_absences",
          params: { side: "away", team: "Millonarios", count: 2, players: ["Castro", "Pérez"] },
          ref: "packet:absences.away",
        },
      ],
    },
  ],
};

describe("the Resumen's one reading (plan Partidos y Match Center, R2)", () => {
  test("the structured reading as short paragraphs, in the order it is read, each sentence once", () => {
    const html = plain(renderToStaticMarkup(<ReadingLeadView load={ok(ARRIVING)} />));
    const keys = [...html.matchAll(/data-testid="reading-lead-([a-z]+)"/g)].map((m) => m[1]);
    expect(keys).toEqual(["summary", "arrival", "news", "risks", "conclusion"]);
    // the result PrediGol expects is said once: the conclusion keeps only what the summary did not say
    const conclusion = html.slice(html.indexOf('data-testid="reading-lead-conclusion"'));
    const refs = [
      ...conclusion.matchAll(/data-testid="reading-fact" data-code="[a-z_]+" data-ref="([^"]+)"/g),
    ].map((m) => m[1]);
    expect(refs).toEqual(["forecast:OU"]);
    // running text: paragraphs, never section headings nor lists
    expect(html).not.toContain("<h3");
    expect(html).not.toContain("<li");
    expect(html).not.toContain("Puntos clave");
    expect(html).toContain("Partido de Liga BetPlay.");
    expect(times(html, "PrediGol ve como resultado más probable la victoria de Nacional")).toBe(1);
    expect(times(html, "Nacional suma 5 partidos sin perder.")).toBe(1);
    // the key absences are the news, said once
    const news = html.slice(html.indexOf('data-testid="reading-lead-news"'));
    expect(news).toContain('data-code="key_absences"');
    expect(times(html, 'data-code="key_absences"')).toBe(1);
    // what the calendar says is Profundizar's
    expect(html).not.toContain('data-code="rest_days"');
    // the pick's own sentences belong to its card under the reading
    expect(html).not.toContain('data-code="value_pick"');
    expect(html).not.toContain('data-code="value_price"');
    expect(html).toContain('data-testid="reading-caveat"');
    expect(html).toContain("Escrito con los datos de PrediGol de");
  });

  test("«Qué puede salir mal» with the two main risks, inside the text", () => {
    const html = plain(renderToStaticMarkup(<ReadingLeadView load={ok()} />));
    const risks = html.slice(html.indexOf('data-testid="reading-lead-risks"'));
    expect(risks).toContain("Qué puede salir mal:");
    expect(risks).toContain("Las alineaciones aún no están confirmadas.");
    expect(risks).toContain("Hay 2 rumores sin confirmar");
    expect(html).not.toContain("No encontramos información externa"); // only the first two
  });

  test("without a conclusion (or one that only repeats the summary), no conclusion and no caveat", () => {
    const noConclusion: MatchReading = {
      ...READING,
      sections: READING.sections.filter((s) => s.key !== "conclusion"),
    };
    expect(renderToStaticMarkup(<ReadingLeadView load={ok()} />)).not.toContain(
      'data-testid="reading-lead-conclusion"',
    );
    const html = renderToStaticMarkup(<ReadingLeadView load={ok(noConclusion)} />);
    expect(html).not.toContain('data-testid="reading-lead-conclusion"');
    expect(html).not.toContain('data-testid="reading-caveat"');
  });

  test("with a chronicle: its first stretch and the time of its data - never the facts as well", () => {
    const html = renderToStaticMarkup(
      <ReadingLeadView load={ok({ ...ARRIVING, narrative: NARRATIVE })} />,
    );
    expect(html).toContain('data-kind="narrative"');
    expect(html).toContain('data-testid="reading-narrative-lead" data-section="summary"');
    expect(html).toContain("Partido de la Liga BetPlay en Medellín.");
    expect(html).toContain("Escrito con IA y comprobado con los datos de PrediGol de");
    // only the first stretch: the sides' paragraphs and the risks are read in Análisis
    expect(html).not.toContain("Nacional viene de ganar 2-1 al Junior.");
    expect(html).not.toContain("Hay un rumor sin confirmar sobre el portero.");
    expect(html).not.toContain('data-testid="reading-fact"');
    expect(html).not.toContain("Escrito con los datos de PrediGol");
  });

  test("the lead is short: whole sentences up to some 230 letters, two at the least (UX-505)", () => {
    const say = (text: string) => ({ text, refs: ["P:x"] });
    const long = (n: number) => say(`${"a".repeat(n - 1)}.`);
    const kept = (...lengths: number[]) => shortLead(lengths.map(long)).map((x) => x.text.length);
    expect(kept(60)).toEqual([60]);
    expect(kept(60, 70, 80, 90)).toEqual([60, 70, 80]);
    expect(kept(200, 190, 60)).toEqual([200, 190]);
    expect(kept(300, 40)).toEqual([300, 40]);
  });

  test("a chronicle without a lead starts at its first section; in the page's language", () => {
    const narrative = { ...NARRATIVE!, es: NARRATIVE!.es.slice(1), en: NARRATIVE!.en.slice(1) };
    const html = renderToStaticMarkup(<ReadingLeadView load={ok({ ...READING, narrative })} />);
    expect(html).toContain('data-section="home"');
    expect(html).toContain(
      'Nacional viene de ganar <span class="whitespace-nowrap">2-1</span> al Junior.',
    );
    setLocale("en");
    const en = renderToStaticMarkup(
      <ReadingLeadView load={ok({ ...READING, narrative: NARRATIVE })} />,
    );
    expect(en).toContain("A Liga BetPlay match in Medellín.");
    expect(en).not.toContain("Partido de la Liga BetPlay en Medellín.");
  });

  test("without a chronicle - or with null - the facts", () => {
    for (const reading of [{ ...READING, narrative: null }, READING]) {
      const html = renderToStaticMarkup(<ReadingLeadView load={ok(reading)} />);
      expect(html).toContain('data-kind="facts"');
      expect(html).toContain('data-testid="reading-fact"');
      expect(html).not.toContain("reading-narrative-lead");
    }
  });

  test("its states: a skeleton, an error with its retry, the owner having turned it off (said), a partial reading", () => {
    expect(renderToStaticMarkup(<ReadingLeadView load={{ status: "pending" }} />)).toContain(
      'aria-busy="true"',
    );
    const error = renderToStaticMarkup(
      <ReadingLeadView load={{ status: "error", error: new Error("x"), retry: () => undefined }} />,
    );
    expect(error).toContain('data-kind="error"');
    const off = renderToStaticMarkup(
      <ReadingLeadView load={{ status: "success", envelope: envelope(null, "not_available") }} />,
    );
    expect(off).toContain("El análisis de este partido no está disponible.");
    const partial = renderToStaticMarkup(
      <ReadingLeadView load={ok({ ...READING, complete: false })} />,
    );
    expect(partial).toContain('data-testid="reading-partial"');
  });

  test("in English", () => {
    setLocale("en");
    const html = plain(renderToStaticMarkup(<ReadingLeadView load={ok(ARRIVING)} />));
    expect(html).toContain("What could go wrong:");
    expect(html).toContain("Written from PrediGol&#x27;s data");
    expect(html).not.toContain("Qué puede salir mal");
  });
});

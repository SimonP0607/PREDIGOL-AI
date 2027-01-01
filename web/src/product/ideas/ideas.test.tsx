/// <reference types="bun" />
/**
 * The picks that come out of a match's reading (C-19, UX-581; the owner's axis 7 of 28 Dec 2026): one number, the least odds, why - with
 * what goes against it apart -, the ten questions, each step of its life, and what came true after the match. A field without value is not
 * drawn. What the old answer cannot say of them is not asked.
 */
import { describe, expect, test } from "bun:test";
import { setLocale } from "@/lib/i18n";
import type { IdeaPick, IdeaPicks } from "@/lib/api/v1/types_idea_picks";
import type { PickCard } from "@/lib/api/v1/types_product";
import { live } from "@/lib/api/v1/queries";
import { formatDateTime, formatKickoff } from "@/lib/time";
import { renderPage } from "@/product/match/phaseFixtures";
import { MatchPickSlide } from "@/product/match/MatchPickSlide";
import { UpcomingPicksView } from "@/product/match/PicksTab";
import { SelectionsTable } from "@/product/picks/SelectionsTable";
import { WhyPickButton, WhyPickLink } from "@/product/picks/WhyPick";
import { selectionAlone } from "@/product/shared/markets";
import { SaveToggle } from "@/product/odds/SelectablePrice";
import { pickableOfCard } from "@/product/records/pickable";
import partido from "./fixtures/partido.json";
import sinPick from "./fixtures/sin_pick.json";
import { IdeaAtReadingView } from "./IdeaAtReading";
import { FIRST_IDEA_PICK, isIdeaPick, tablePickId } from "./ideaId";
import { IdeasApartView } from "./IdeasApart";
import { IdeaPickPage } from "./IdeaPickPage";
import { IdeaAnswer, IdeaView } from "./IdeaView";
import {
  ideaPick,
  layersOf,
  listedAs,
  nothingAgainst,
  resultOf,
  sentences,
  standing,
} from "./model";

setLocale("es");

const MATCH = partido as unknown as IdeaPicks;
const NONE = sinPick as unknown as IdeaPicks;
const NO = { missing_reason: "sin_datos" };
const [WIN, CORNERS] = MATCH.picks.items as [IdeaPick, IdeaPick];
const with_ = (over: Partial<IdeaPick>): IdeaPick => ({ ...WIN, ...over });
const step = (event: IdeaPick["life"][number]["event"], es: string): IdeaPick["life"][number] => ({
  at: "2026-12-29T17:20:00Z",
  event,
  moved_by: "cuota",
  text: { es, en: es },
  pct: 55,
  odds: 1.6,
});
const WITHDRAWN = with_({
  stands: "retirado",
  life: [...WIN.life, step("retirado", "La mejor cuota bajó a 1,60 y lo justo es 1,82.")],
});

/** What the page says, a space where there was markup. */
const words = (html: string): string =>
  html
    .split("<")
    .map((piece) => piece.slice(piece.indexOf(">") + 1))
    .join(" ")
    .replaceAll("&nbsp;", " ")
    .replace(/[\s\u00a0]+/g, " ")
    .trim();
const page = async (pick: IdeaPick, match: IdeaPicks | null = MATCH) =>
  renderPage(<IdeaView pick={pick} match={match} />);

describe("the page of a pick of a reading", () => {
  test("what was chosen, from what idea, and one number beside the bookmakers'", async () => {
    const html = await page(WIN);
    const text = words(html);
    expect(text).toContain(
      "Puerto Azul es superior Gana Puerto Azul En las casas se llama «Resultado final (1X2)». 1,86 en Casa Uno",
    );
    expect(text).toContain("PrediGol 55 % Las casas 55 %");
    expect(text).toContain("8 casas la cotizan");
    expect(text).toContain("Cuota mínima 1,82");
    expect(text).toContain("A la espera de la alineación");
    expect(text).toContain("Fuertes");
    expect(text).not.toContain("más que las casas");
    expect(html).toContain('href="/matches/9101"');
    // the owner's evaluation has no gold card
    expect(html).not.toContain("surface-gold");
  });

  test("how it stands now is a line under it, and says when it no longer pays its least odds", async () => {
    expect(words(await page(WIN))).toContain(
      "Ahora: 55 % , y la mejor cuota es 1,84, en Casa Dos. Sigue valiendo la pena.",
    );
    const short = words(await page(CORNERS));
    expect(short).toContain("la mejor cuota es 1,71, en Casa Tres.");
    expect(short).toContain("Está por debajo de la mínima: ya no vale la pena.");
  });

  test("its sentences in their order, and what goes against it in its own box", async () => {
    const html = await page(WIN);
    const text = words(html);
    const at = (piece: string) => text.indexOf(piece);
    expect(at("Vemos a Puerto Azul superior")).toBeGreaterThan(-1);
    expect(at("Vemos a Puerto Azul superior")).toBeLessThan(at("Además, Puerto Azul crea"));
    expect(at("Además, Puerto Azul crea")).toBeLessThan(at("En contra: Puerto Azul ganó"));
    expect(at("En contra: Puerto Azul ganó")).toBeLessThan(at("Falta la alineación oficial"));
    expect(html).toMatch(/idea-against" data-clear="false"/);
    expect(sentences(WIN, "idea", "reason")).toHaveLength(3);
    expect(layersOf(WIN)).toEqual(["llegada", "estadistica", "noticias"]);
  });

  test("«nothing against it» is good news and not a warning; a risk is one, with no reason against it", async () => {
    const saying = (es: string, refs: string[]) =>
      with_({
        against: { items: [], ...NO },
        text: WIN.text.map((s) => (s.role === "against" ? { ...s, es, en: es, refs } : s)),
      });
    const clear = saying("En contra no encontramos nada: miramos cómo llegan y las noticias.", []);
    expect(nothingAgainst(clear)).toBe(true);
    expect(await page(clear)).toMatch(/idea-against" data-clear="true"/);
    const risk = saying("El riesgo: Puerto Azul juega a 1.200 km de su estadio.", ["P:trip"]);
    expect(nothingAgainst(risk)).toBe(false);
    expect(nothingAgainst(WIN)).toBe(false);
  });

  test("what the bookmakers call it, and what to choose there when they say it another way", () => {
    const listed = (
      es: string,
      selection: Pick<IdeaPick["selection"], "market_key" | "selection" | "line">,
    ) => listedAs(with_({ selection: { ...WIN.selection, ...selection, label: { es, en: es } } }));
    expect(listedAs(WIN)).toBe("En las casas se llama «Resultado final (1X2)».");
    expect(listedAs(CORNERS)).toBe("En las casas se llama «Más/menos córners».");
    expect(
      listed("Puerto Azul gana por dos goles o más", {
        market_key: "AH",
        selection: "Away",
        line: -1.5,
      }),
    ).toBe("En las casas se llama «Hándicap asiático»: Puerto Azul −1,5.");
    for (const [es, selection, choice] of [
      ["marcan los dos equipos", "Yes", "Sí"],
      ["no marcan los dos equipos", "No", "No"],
    ] as const)
      expect(listed(es, { market_key: "BTTS", selection, line: 0 })).toBe(
        `En las casas se llama «Ambos marcan»: ${choice}.`,
      );
    expect(listed("más de 2,5 goles", { market_key: "OU", selection: "Over", line: 2.5 })).toBe(
      "En las casas se llama «Más/Menos goles».",
    );
    expect(
      listed("Puerto Azul saca más córners", {
        market_key: ["corners_1x2", "FT", "match"].join("."),
        selection: "Away",
        line: 0,
      }),
    ).toBe("En las casas se llama «Más córners (1X2)».");
  });

  test("the ten questions, in their order and in both languages, closed until they are asked", async () => {
    const html = await page(WIN);
    const keys = [...html.matchAll(/data-question="(\w+)"/g)].map((m) => m[1]);
    expect(keys).toEqual(WIN.answers.map((a) => a.key));
    expect(keys).toHaveLength(10);
    expect(html).not.toContain('data-testid="idea-answer"');
    expect(words(html)).toContain("10 ¿Qué falta por saber?");
    setLocale("en");
    try {
      const text = words(await page(WIN));
      expect(text).toContain("What goes against it?");
      expect(text).toContain("We see Puerto Azul as the better side");
      expect(text).not.toContain("¿");
    } finally {
      setLocale("es");
    }
  });

  test("«¿Cuándo lo miramos?» says its hours in the reader's own clock", async () => {
    const when = WIN.answers.find((a) => a.key === "when") as IdeaPick["answers"][number];
    const text = words(await renderPage(<IdeaAnswer pick={WIN} question={when} />));
    expect(text).toContain(`Publicado ${formatDateTime(WIN.times.given_at)}`);
    expect(text).toContain(`La cuota ${formatDateTime(WIN.times.price_at)}`);
    const other = WIN.answers.find((a) => a.key === "risk") as IdeaPick["answers"][number];
    expect(await renderPage(<IdeaAnswer pick={WIN} question={other} />)).not.toContain(
      "idea-times",
    );
  });

  test("a piece of news leads to its page while the match still has it", async () => {
    const news = WIN.answers.find((a) => a.key === "news") as IdeaPick["answers"][number];
    const { items: told } = WIN.news;
    const [first] = told;
    const said = (items: { id: string }[]) =>
      renderPage(<IdeaAnswer pick={WIN} question={news} />, (c) =>
        c.setQueryData(live.matchNews("9101").queryKey, {
          status: "ok",
          data: { items },
        } as never),
      );
    expect(await said([{ id: first?.id ?? "" }])).toContain(`href="/news/item/9101/${first?.id}"`);
    const gone = await said([{ id: "another" }]);
    expect(gone).not.toContain("href=");
    expect(words(gone)).toContain("Lucas Prado, arquero titular de Costa Verde");
  });

  test("by its number, whatever its day: its match's answer brings the others too", async () => {
    const asked = (permissions: string[]) =>
      renderPage(<IdeaPickPage id={WIN.id} />, (c) => {
        c.setQueryData(["auth", "me"], { id: 1, permissions });
        c.setQueryData(live.ideaPick(WIN.id).queryKey, { status: "ok", data: MATCH } as never);
      }).then(words);
    const owner = await asked(["admin"]);
    expect(owner).toContain("Gana Puerto Azul");
    expect(owner).toContain("Otro pick de este partido Más de 9,5 córners");
    expect(await asked([])).toContain("No encontramos este pick");
  });

  test("the other lines go inside it, and the other pick of the match is named with a warning", async () => {
    const html = await page(WIN);
    const text = words(html);
    expect(text).toContain("Más prudente Puerto Azul, y si empatan se devuelve 71 % 1,43");
    expect(text).toContain("Más arriesgada Puerto Azul gana por dos o más 29 % 3,30");
    expect(text).toContain("Otro pick de este partido Más de 9,5 córners");
    expect(text).toContain("juntos en un parlay no son apuestas separadas");
    expect(html).toContain(`href="/picks/${CORNERS.id}"`);
    // without the match's answer the warning stays, and no number of a pick is shown
    const alone = words(await page(WIN, null));
    expect(alone).toContain("juntos en un parlay no son apuestas separadas");
    expect(alone).not.toContain(String(CORNERS.id));
  });

  test("a step whose sentence starts with its own word does not say it twice", async () => {
    const text = words(await page(WIN));
    expect(text).toContain("Su historia Publicado, a la espera de la alineación oficial.");
    expect(words(await page(WITHDRAWN))).toContain("Retirado La mejor cuota bajó a 1,60");
  });

  test("withdrawn, it says why and not how it stands now; changed, it leads to the one in its place", async () => {
    const gone = await page(WITHDRAWN);
    expect(words(gone)).toContain("Este pick se retiró. La mejor cuota bajó a 1,60");
    expect(gone).not.toContain('data-testid="idea-now"');
    expect(words(gone)).toContain(formatKickoff("2026-12-29T17:20:00Z"));
    const changed = await page(
      with_({ stands: "cambiado", replaced_by: CORNERS.id, life: [step("cambiado", "Cambió.")] }),
    );
    expect(words(changed)).toContain("Ver el que lo reemplaza");
    expect(changed).toContain(`href="/picks/${CORNERS.id}"`);
    expect([WIN, WITHDRAWN].map(standing)).toEqual([true, false]);
  });

  test("after the match, first what came true, with what cannot be known said as such", async () => {
    const over = with_({
      now: NO,
      result: { result: "win", profit_units: 0.86, score: "0–2", settled_at: NO },
      reasons: WIN.reasons.map((r, i) => ({
        ...r,
        came_true: i === 0 ? true : i === 1 ? false : NO,
      })),
      closing_value_pct: 2.3,
    });
    const html = await page(over);
    const text = words(html);
    expect(text).toContain("Ganado");
    expect(text).toContain("Costa Verde 0–2 Puerto Azul");
    expect(text.indexOf("Qué se cumplió")).toBeLessThan(text.indexOf("¿Por qué este pick?"));
    expect([...html.matchAll(/data-came="(\w+)"/g)].map((m) => m[1])).toEqual([
      "yes",
      "no",
      "unknown",
      "unknown",
    ]);
    expect(text).toContain("El partido no lo dice");
    expect(text).toContain("Lo que iba en contra");
    expect(text).toContain("Frente a la última cuota +2,3 %");
    expect(resultOf(over)?.status).toBe("WIN");
    expect(resultOf(WIN)).toBeNull();
  });

  test("a field without value is not drawn, nor its reason", async () => {
    const { strength: _s, layers_for: _f, layers_against: _a, ...rest } = WIN;
    const { second_odds: _o, ...selection } = WIN.selection;
    const bare: IdeaPick = {
      ...rest,
      selection: { ...selection, houses: NO },
      now: NO,
      answers: [],
      risks: { items: [], ...NO },
      news: { items: [], ...NO },
      alternatives: { items: [], ...NO },
      related: { items: [], ...NO },
      closing_value_pct: NO,
    };
    const html = await page(bare);
    const text = words(html);
    for (const id of ["idea-now", "idea-ten", "idea-lines", "idea-related", "idea-owner"])
      expect(html).not.toContain(`data-testid="${id}"`);
    expect(text).toContain("Probabilidad 55 %");
    expect(text).not.toContain("Las casas");
    for (const odd of ["sin_datos", "undefined", "null", "NaN", "[object"])
      expect(html).not.toContain(odd);
  });
});

describe("the end of the chronicle", () => {
  test("its picks still standing: the selection, its first sentence, its number and from what odds", async () => {
    const html = await renderPage(<IdeaAtReadingView data={MATCH} />);
    const text = words(html);
    expect(text).toContain("Los picks de esta lectura");
    expect(text).toContain("Gana Puerto Azul 1,86 Vemos a Puerto Azul superior");
    expect(text).toContain("55 % · Vale desde 1,82");
    expect(html).toContain('aria-label="Ver por qué: Gana Puerto Azul"');
    // the rest of its justification is on its page
    expect(text).not.toContain("En contra:");
  });

  test("without one, what the reading said of the ideas with something behind them", async () => {
    const text = words(await renderPage(<IdeaAtReadingView data={NONE} />));
    expect(text).toContain("No hay pick en este partido");
    expect(text).toContain(
      "Real Altiplano es superior. Lectura clara, sin pick: la mejor cuota es 1,72",
    );
    expect(text).toContain("Miramos 8 ideas del partido.");
    expect(text).not.toContain("Partido cerrado");
  });

  test("a withdrawn one is said with why; no answer, nothing", async () => {
    const gone = { ...MATCH, picks: { items: [WITHDRAWN] } };
    const text = words(await renderPage(<IdeaAtReadingView data={gone} />));
    expect(text).toContain("Se retiró antes del partido La mejor cuota bajó a 1,60");
    const empty: IdeaPicks = { ...NONE, reading: NO };
    expect(words(await renderPage(<IdeaAtReadingView data={empty} />))).toBe("");
  });
});

describe("what the owner's list does not hold", () => {
  test("the changed and the withdrawn, and the ones under study, each counted and folded", async () => {
    const data: IdeaPicks = {
      ...MATCH,
      picks: { items: [WIN, WITHDRAWN] },
      studied: { items: [CORNERS] },
    };
    const text = words(await renderPage(<IdeasApartView data={data} />));
    expect(text).toContain("Cambiados y retirados · 1");
    expect(text).toContain("En estudio · 1 Pagan más de 3,00");
    expect(words(await renderPage(<IdeasApartView data={MATCH} />))).toBe("");
    expect(ideaPick(data, CORNERS.id)?.id).toBe(CORNERS.id);
    expect(ideaPick(data, 7)).toBeNull();
  });
});

describe("where the picks were already drawn", () => {
  const old = (over: Partial<PickCard>): PickCard =>
    ({
      pick_id: WIN.id,
      fixture_id: 9101,
      kickoff_at: "2031-06-16T15:00:00Z",
      competition: { id: 1, name: "Liga Andina", country: null, logo_url: null, flag_url: null },
      home: { id: 701, name: "Costa Verde", logo_url: null },
      away: { id: 702, name: "Puerto Azul", logo_url: null },
      market_key: "1X2",
      selection: "Away",
      line: "0",
      status: "shadow",
      best_odds: "1.86",
      bookmaker: "Casa Uno",
      price_at: null,
      p_model: "0.5512",
      p_market: "0.4900",
      ev: "0.0230",
      freshness: "fresh",
      value_now: true,
      value_reason: null,
      user_status: "EVALUATION",
      status_reason: "evaluation",
      context_pending: false,
      why: { verdict: "explicable", es: "Vemos a Puerto Azul superior.", en: "x", has_full: true },
      ...over,
    }) as PickCard;

  test("they are told apart by their number, from 1.000.000.000.000 on", () => {
    expect(isIdeaPick(FIRST_IDEA_PICK)).toBe(true);
    expect([9_999_999, null, undefined].map(isIdeaPick)).toEqual([false, false, false]);
  });

  test("the distance to the bookmakers is not said of them, and is said of the others", async () => {
    expect(words(await renderPage(<MatchPickSlide pick={old({})} />))).not.toContain(
      "más que las casas",
    );
    expect(words(await renderPage(<MatchPickSlide pick={old({ pick_id: 81 })} />))).toContain(
      "6 puntos más que las casas",
    );
  });

  test("in their match they go by their reasons, with the way to their page, and what goes against them is led once", async () => {
    const full = {
      data_at: null,
      sentences: [
        { side: "for" as const, es: "Vemos a Puerto Azul superior.", en: "x" },
        { side: "against" as const, es: "En contra: ganó solo 1 de 8 fuera.", en: "x" },
      ],
    };
    const band = (...picks: PickCard[]) =>
      renderPage(
        <UpcomingPicksView
          band
          load={{ status: "success", picks, shadow: true, top: [] }}
          renderPick={(p, _r, _s, _f, below) => <MatchPickSlide pick={p} below={below} />}
        />,
      );
    const why = { verdict: "explicable" as const, es: "x", en: "x", has_full: true, full };
    const html = await band(old({ why }), old({ why, pick_id: CORNERS.id }));
    const text = words(html);
    expect(text).toContain("Los de mejores razones primero.");
    expect(text).toContain("En contra: ganó solo 1 de 8 fuera.");
    expect(text).not.toContain("Qué puede salir mal");
    expect(html).toContain(`href="/picks/${WIN.id}"`);
    const usual = words(await band(old({ why, pick_id: 81 }), old({ why, pick_id: 82 })));
    expect(usual).toContain("Los de más valor primero.");
    expect(usual).toContain("Qué puede salir mal");
  });

  test("«¿Por qué este pick?» goes to their page: the old explanation has no answer for them", async () => {
    for (const node of [
      <WhyPickButton key="b" pickId={WIN.id} />,
      <WhyPickLink key="l" pickId={WIN.id} fixtureId={9101} why={old({}).why} />,
    ]) {
      const html = await renderPage(node);
      expect(html).toContain(`href="/picks/${WIN.id}"`);
      expect(html).not.toContain("<button");
    }
    expect(await renderPage(<WhyPickButton pickId={81} />)).toContain("<button");
  });

  test("«Guardar» keeps their selection without a number the picks' table does not have, and no corners", async () => {
    expect([WIN.id, 81, null, undefined].map(tablePickId)).toEqual([null, 81, null, null]);
    const corners = old({
      market_key: "corners_over_under.FT.match",
      selection: "Over",
      line: "9.5",
    });
    expect(await renderPage(<SaveToggle sel={pickableOfCard(corners)} label="x" />)).toBe("");
  });

  test("a line of a list says what is counted, and their one number where the others say their value", async () => {
    const corners = { market_key: "corners_over_under.FT.match", selection: "Over", line: "9.5" };
    expect(selectionAlone(corners)).toBe("Más de 9,5 córners");
    expect(selectionAlone({ market_key: "OU", selection: "Over", line: "2.5" })).toBe(
      "Más de 2,5 goles",
    );
    expect(selectionAlone({ ...corners, market_key: "corners_over_under.1H.match" })).toContain(
      "córners",
    );
    const text = words(await renderPage(<SelectionsTable picks={[old(corners)]} shadow />));
    expect(text).toContain("Más de 9,5 córners");
    expect(text).toContain("Prob.");
    expect(text).toContain("55 %");
    expect(text).not.toContain("+2 %");
    expect(words(await renderPage(<SelectionsTable picks={[old({ pick_id: 81 })]} />))).toContain(
      "+2 %",
    );
  });
});

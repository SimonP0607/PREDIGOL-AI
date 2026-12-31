/// <reference types="bun" />
/**
 * The forecasts of Picks (UX-617): each match says its likeliest result, how often one like it comes true and, once over, whether it did; a big day
 * opens with a few and a short one is read whole; what is left goes before what is over; and it never passes for a recommendation.
 */
import { afterEach, describe, expect, test } from "bun:test";
import type { ComponentProps } from "react";
import { setLocale } from "@/lib/i18n";
import { renderPage } from "@/product/match/phaseFixtures";
import { DayForecastsBody } from "./DayForecasts";
import { BINS, item, record } from "./fixtures";
import { ForecastCheck } from "./ForecastCheck";
import { dayForecasts } from "./model";

setLocale("es");
afterEach(() => setLocale("es"));

const TODAY = "2026-12-31";
const settled = { isPending: false, isError: false, error: null, refetch: () => undefined };
type Body = ComponentProps<typeof DayForecastsBody>;

const draw = (matches: ReturnType<typeof item>[], over: Partial<Body> = {}) =>
  renderPage(
    <DayForecastsBody
      query={settled as unknown as Body["query"]}
      all={dayForecasts(matches, BINS)}
      mine={null}
      day={TODAY}
      today={TODAY}
      {...over}
    />,
  );
const text = (html: string) =>
  html
    .replace(/<[^>]+>/g, " ")
    .replace(/&nbsp;|\s+/g, " ")
    .trim();
const rows = (html: string) => html.match(/data-testid="forecast-row"/g)?.length ?? 0;
/** What a card holds, by its testid. */
const card = (html: string, id: string) => {
  const from = html.indexOf(`data-testid="${id}"`);
  return from < 0 ? "" : html.slice(from, html.indexOf("</section>", from));
};
const many = (n: number, over: Parameters<typeof item>[2] = {}) =>
  Array.from({ length: n }, (_, i) => item(100 + i, i % 2 ? "60/25/15" : "36/33/31", over));

describe("a match", () => {
  test("its likeliest result, the three as a bar and how often one like it comes true; whole for a screen reader", async () => {
    const html = await draw([item(1, "20/25/55")]);
    expect(html).toContain('href="/matches/1"');
    expect(html.match(/data-top="true"/g)).toHaveLength(1);
    const said = text(html);
    expect(said).toContain("55 % gana");
    expect(said).toContain("pasa 54 de 100");
    expect(said).toContain("Local 1 20 %, Empate 25 %, Visita 1 55 %");
    expect(said).not.toMatch(/recomendad[oa]|apuesta segura/i);
  });

  test("a draw is said as a draw, and with the record closed nothing is said of how often", async () => {
    const html = await renderPage(
      <DayForecastsBody
        query={settled as unknown as Body["query"]}
        all={dayForecasts([item(1, "30/40/30")], [])}
        mine={null}
        day={TODAY}
        today={TODAY}
      />,
    );
    expect(text(html)).toContain("40 % empate");
    expect(text(html)).not.toContain("de 100");
  });

  test("while it is played it says that the number is of before; over, its goals and whether it came true", async () => {
    const live = text(await draw([item(1, "60/25/15", { group: "live" })]));
    expect(live).toContain("antes del inicio");
    expect(live).not.toContain("de 100");
    const right = await draw([item(1, "60/25/15", { group: "finished", score: [3, 1] })]);
    expect(right).toContain('data-testid="forecast-hit" data-hit="true"');
    expect(text(right)).toMatch(/Local 1 3 .*Visita 1 1 /);
    expect(text(right)).toContain("acertó");
    const wrong = await draw([item(1, "60/25/15", { group: "finished", score: [0, 0] })]);
    expect(wrong).toContain('data-hit="false"');
    expect(text(wrong)).toContain("falló");
    // it began, and nobody has said how it ended
    const stuck = text(await draw([item(1, "60/25/15", { group: "awaiting" })]));
    expect(stuck).toContain("Pendiente de resultado");
    expect(stuck).not.toContain("de 100");
    expect(stuck).not.toContain("Por jugar");
  });

  test("the match of a pick carries its mark", async () => {
    expect(await draw([item(1, "60/25/15", { pick: true })])).toContain('data-testid="match-pick"');
    expect(await draw([item(1, "60/25/15")])).not.toContain('data-testid="match-pick"');
  });
});

describe("a day", () => {
  test("a short one is read whole, by the hour, with nothing to choose", async () => {
    const html = await draw(many(8));
    expect(rows(html)).toBe(8);
    expect(html).not.toContain('data-testid="forecasts-view"');
    expect(text(html)).toContain("Por hora");
  });

  test("a big one opens with the clearest and the most even, and says how many there are", async () => {
    const html = await draw(many(40));
    expect(rows(card(html, "forecasts-clear"))).toBe(5);
    expect(rows(card(html, "forecasts-even"))).toBe(3);
    expect(rows(html)).toBe(8);
    expect(text(html)).toContain("Los 40 de hoy");
    expect(text(card(html, "forecasts-clear"))).toContain("Ver los 20");
    // of another day, without «de hoy»
    const other = text(await draw(many(40), { day: "2027-01-02" }));
    expect(other).toContain("Los 40");
    expect(other).not.toContain("de hoy");
  });

  test("the reader's own and the main leagues have their place only when they are some of them, not all", async () => {
    const plain = await draw(many(12));
    expect(plain).not.toContain("forecasts-view-mine");
    expect(plain).not.toContain("forecasts-view-main");
    const day = [...many(12), item(1, "60/25/15", { league: 39 })];
    const html = await draw(day, { mine: dayForecasts(day.slice(0, 2), BINS) });
    expect(html).toContain('data-testid="forecasts-view-mine"');
    expect(html).toContain('data-testid="forecasts-view-main"');
    expect(await draw(many(12, { league: 39 }))).not.toContain("forecasts-view-main");
    expect(await draw(many(12), { mine: [] })).not.toContain("forecasts-view-mine");
  });

  test("on its way nothing is said to be missing; in the middle of the day, what is left goes first and what it has come to over it", async () => {
    const over = many(10, { group: "finished", score: [1, 0] }).map((m, i) => ({
      ...m,
      match: { ...m.match, id: 500 + i },
    }));
    const html = await draw([...over, ...many(20)]);
    expect(html).not.toContain('data-testid="forecast-hit"');
    // five said at 60 % and five at 36 %: of ten, five were to be expected
    expect(text(html)).toContain("Lo más probable acertó en 10 de 10; esperábamos 5.");
    // two matches say nothing of how a day goes
    expect(text(await draw([...over.slice(0, 2), ...many(20)]))).not.toContain("acertó en");
  });

  test("at the end of the day: the few left, and the last ones over with what the day came to", async () => {
    const over = many(12, { group: "finished", score: [1, 0] }).map((m, i) => ({
      ...m,
      match: { ...m.match, id: 500 + i },
    }));
    const html = await draw([...over, item(1, "60/25/15"), item(2, "36/33/31")]);
    expect(rows(card(html, "forecasts-left"))).toBe(2);
    expect(rows(card(html, "forecasts-left-over"))).toBe(5);
    expect(card(html, "forecasts-left-over")).toContain('data-fixture-id="511"');
    expect(text(card(html, "forecasts-left-over"))).toContain("acertó en 12 de 12");
  });

  test("it always says that a forecast is not a recommendation", async () => {
    for (const html of [await draw(many(3)), await draw(many(30))])
      expect(text(html)).toContain("no es una recomendación");
  });

  test("a day without any says it as its day: today, gone by or to come; and a failure is told as one", async () => {
    expect(text(await draw([]))).toBe(
      "Lo más probable de cada partido Hoy no hay pronósticos Ningún partido de hoy tiene los datos para hacer uno.",
    );
    expect(text(await draw([], { day: "2026-12-29" }))).toContain("Ese día no tiene pronósticos");
    expect(text(await draw([], { day: "2027-01-03" }))).toContain(
      "Los pronósticos salen unos tres días antes de cada partido.",
    );
    const failed = await draw([], {
      query: { ...settled, isError: true, error: new Error("x") } as unknown as Body["query"],
    });
    expect(text(failed)).not.toContain("no hay pronósticos");
    expect(text(failed)).toContain("Reintentar");
    expect(await draw(many(3), { waiting: true })).toContain('aria-busy="true"');
  });
});

describe("«¿Se cumplen?»", () => {
  test("what was said and what happened, in the ranges a likeliest result can be in, and the way to the whole record", async () => {
    const said = text(await renderPage(<ForecastCheck data={record()} />));
    expect(said).toContain("últimos 90 días");
    expect(said).toContain("5728 partidos");
    expect(said).toContain("65 % 64 %");
    expect(said).not.toContain("25 %");
  });

  test("without a record there is no card", async () => {
    const none = { ...record(), forecasts: [] };
    expect(await renderPage(<ForecastCheck data={none as never} />)).toBe("");
  });
});

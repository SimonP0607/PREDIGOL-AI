/// <reference types="bun" />
/**
 * Plan PM, PM-08-02 (BE-122; lámina I03; UX-330): the block «Árbitro designado» draws only what the API marks visible and sends with
 * its numbers - a figure without them, a referee not named or not placed, and an answer `not_available` draw nothing - says each
 * figure's interval, sample and league, and always carries the contract's rule.
 */
import { afterAll, describe, expect, test } from "bun:test";
import { renderToStaticMarkup } from "react-dom/server";
import { setLocale } from "@/lib/i18n";
import type { Envelope } from "@/lib/api/v1/types";
import type { RefereeBlockOut, RefereeFigure } from "@/lib/api/v1/types_referees";
import { figureNumber, leagueSide, refereeToShow, shownFigures } from "./refereeFigures";
import { RefereeView } from "./RefereeBlock";

afterAll(() => setLocale("es"));

const RULE =
  "Solo su actuación profesional pública en los partidos que dirigió (tarjetas y penaltis), sin cruces con equipos.";

function figure(over: Partial<RefereeFigure> & Pick<RefereeFigure, "key" | "kind">): RefereeFigure {
  return {
    n: 23,
    value: over.kind === "rate" ? 3.905 : 0.217,
    interval95: over.kind === "rate" ? [3.146, 4.846] : [0.097, 0.418],
    league: { n: 409, value: over.kind === "rate" ? 4.178 : 0.24 },
    state: "medido",
    ...over,
  };
}

function block(over: Partial<RefereeBlockOut> = {}): RefereeBlockOut {
  return {
    version: "referee-block-v1",
    fixture_id: 7881,
    as_of: "2026-12-18T00:34:00Z",
    state: "construido",
    referee: { id: 12, name: "M. Oliver", country: "England" },
    matches: 23,
    figures: [
      figure({ key: "cards_per_match", kind: "rate" }),
      figure({ key: "red_card_share", kind: "share" }),
      figure({ key: "penalty_share", kind: "share", value: 0.304, interval95: [0.156, 0.509] }),
    ],
    visibility: { cards_per_match: "visible", red_card_share: "visible", penalty_share: "visible" },
    levels: {},
    rule: RULE,
    exposed: true,
    ...over,
  };
}

function answer(
  data: RefereeBlockOut,
  status: Envelope<RefereeBlockOut>["status"] = "ok",
  reason: string | null = null,
) {
  return { status, data, reason, meta: {} } as unknown as Envelope<RefereeBlockOut>;
}

describe("what may be drawn", () => {
  test("only an answer ok, with a referee named and placed and a figure to show", () => {
    expect(refereeToShow(answer(block()))?.figures).toHaveLength(3);
    expect(refereeToShow(undefined)).toBeNull();
    expect(refereeToShow(answer(block(), "not_available", "sin_cobertura"))).toBeNull();
    expect(refereeToShow(answer(block({ state: "sin_arbitro", referee: null })))).toBeNull();
    expect(refereeToShow(answer(block({ state: "sin_identidad" })))).toBeNull();
    expect(
      refereeToShow(answer(block({ referee: { id: 1, name: null, country: null } }))),
    ).toBeNull();
  });

  test("a figure the matrix does not grade B or better is never drawn, nor one without its numbers", () => {
    const b = block({
      visibility: {
        cards_per_match: "visible",
        red_card_share: "sin_cobertura",
        penalty_share: "visible",
      },
      figures: [
        figure({ key: "cards_per_match", kind: "rate" }),
        figure({
          key: "red_card_share",
          kind: "share",
          value: null,
          interval95: null,
          league: { n: 0, value: null },
        }),
        figure({
          key: "penalty_share",
          kind: "share",
          state: "sin_datos",
          value: null,
          interval95: null,
        }),
      ],
    });
    expect(shownFigures(b).map((f) => f.figure.key)).toEqual(["cards_per_match"]);
    const none = block({
      visibility: {
        cards_per_match: "sin_medir",
        red_card_share: "sin_medir",
        penalty_share: "sin_medir",
      },
    });
    expect(refereeToShow(answer(none))).toBeNull();
  });

  test("numbers in the reader's language, and where his league falls", () => {
    setLocale("es");
    expect(figureNumber("rate", 3.905)).toBe("3,9");
    expect(figureNumber("share", 0.217)).toMatch(/^22\s?%$/);
    const [cards] = shownFigures(block());
    expect(cards && leagueSide(cards)).toBe("inside");
    const [above] = shownFigures(
      block({
        figures: [figure({ key: "cards_per_match", kind: "rate", league: { n: 409, value: 5.6 } })],
      }),
    );
    expect(above && leagueSide(above)).toBe("above");
  });
});

describe("the block", () => {
  const draw = (b: ReturnType<typeof block>) => {
    const shown = refereeToShow(answer(b));
    if (!shown) throw new Error("nothing to show");
    const html = renderToStaticMarkup(<RefereeView block={shown.block} figures={shown.figures} />);
    return {
      html,
      text: html
        .replace(/<[^>]+>/g, " ")
        .replace(/[\u00a0\u202f]/g, " ")
        .replace(/\s+/g, " "),
    };
  };

  test("names the referee, his matches and each figure beside his league's, in a table (UX-505)", () => {
    setLocale("es");
    const { html, text } = draw(block());
    expect(text).toMatch(
      /Árbitro M\. Oliver Inglaterra 23 partidos dirigidos en los últimos 400 días/,
    );
    expect(text).toContain("Sus partidos Su liga");
    expect(text).toMatch(/Tarjetas por partido 3,9 4,2/);
    expect(text).toContain("Partidos con roja");
    expect(text).toContain("Partidos con penalti");
    expect(text).toContain("Amarillas y rojas de los dos equipos, sin mirar quiénes jugaban.");
    // the workshop's words stay in it: neither the interval, nor the sample, nor the method the API explains
    expect(text).not.toMatch(/Intervalo|Muestra|95 %|409/);
    expect(html).not.toContain(RULE);
    // gold is PrediGol's recommendation only
    expect(html).not.toContain("gold");
  });

  test("more or less than usual is said only where his league falls outside what his matches allow", () => {
    setLocale("es");
    expect(draw(block()).html).not.toContain('data-testid="referee-said"');
    const against = (value: number) =>
      draw(
        block({
          figures: [figure({ key: "cards_per_match", kind: "rate", league: { n: 409, value } })],
        }),
      ).text;
    expect(against(5.6)).toContain("Menos que en su liga");
    expect(against(1.1)).toContain("Más que en su liga");
  });

  test("a few matches: said, and nothing read into them", () => {
    setLocale("es");
    const { text } = draw(
      block({
        figures: [
          figure({
            key: "cards_per_match",
            kind: "rate",
            n: 7,
            state: "muestra_corta",
            league: { n: 409, value: 5.6 },
          }),
        ],
      }),
    );
    expect(text).toContain("Pocos partidos");
    expect(text).not.toContain("que en su liga");
  });

  test("in English", () => {
    setLocale("en");
    const { text } = draw(block());
    expect(text).toContain("23 matches refereed in the last 400 days");
    expect(text).toContain("Their matches Their league");
    setLocale("es");
  });
});

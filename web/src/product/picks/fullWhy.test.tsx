/**
 * The whole justification of a pick on its match (UX-431, láminas P22): one argument leads, the rest follow, what can go wrong stands apart;
 * a pick without one looks as it did; and a card outside the match takes to it.
 */
import { afterEach, describe, expect, test } from "bun:test";
import { setLocale } from "@/lib/i18n";
import { formatDateTime, formatTime, setTimeZone } from "@/lib/time";
import type { PickWhy } from "@/lib/api/v1/types_product";
import { renderPage } from "@/product/match/phaseFixtures";
import { FIRST_IDEA_PICK } from "@/product/ideas/ideaId";
import { toldPickId } from "@/product/match/toldPick";
import { FullWhySection } from "./FullWhySection";
import { fullWhy, writtenText } from "./fullWhy";
import { WhyPickLink } from "./WhyPick";

setTimeZone("America/Bogota");
setLocale("es");
afterEach(() => setLocale("es"));

const NOW = new Date().toISOString();
const say = (side: "for" | "against", es: string, en: string) => ({ side, es, en, refs: [] });
const WHY: PickWhy = {
  verdict: "explicable",
  es: "Cordillera ganó sus últimos cinco partidos en casa.",
  en: "Cordillera won their last five home matches.",
  has_full: true,
  full: {
    data_at: NOW,
    sentences: [
      say(
        "for",
        "Cordillera ganó sus últimos cinco partidos en casa.",
        "Cordillera won their last five home matches.",
      ),
      say("for", "Es segundo contra quinto.", "It is second against fifth."),
      say("against", "El empate es posible.", "A draw is possible."),
      say("for", "Llega con 6 días de descanso.", "They had 6 days of rest."),
    ],
  },
};
const only = (n: number): PickWhy => ({
  ...WHY,
  full: { data_at: NOW, sentences: WHY.full!.sentences.slice(0, n) },
});

describe("what the justification says, and in which order", () => {
  test("the first argument leads, the others follow, and what can go wrong stands apart wherever it came", () => {
    expect(fullWhy(WHY)).toEqual({
      lead: "Cordillera ganó sus últimos cinco partidos en casa.",
      body: ["Es segundo contra quinto.", "Llega con 6 días de descanso."],
      against: ["El empate es posible."],
      clear: false,
      dataAt: NOW,
    });
    setLocale("en");
    expect(fullWhy(WHY)?.against).toEqual(["A draw is possible."]);
    expect(fullWhy(WHY)?.lead).toBe("Cordillera won their last five home matches.");
  });

  test("none without a text, with the mark of a list alone, or with nothing beyond the card's sentence", () => {
    expect(fullWhy(null)).toBeNull();
    expect(fullWhy({ verdict: null })).toBeNull();
    expect(fullWhy({ ...WHY, full: null })).toBeNull();
    expect(fullWhy(only(0))).toBeNull();
    expect(fullWhy(only(1))).toBeNull();
    expect(fullWhy(only(2))?.body).toHaveLength(1);
  });

  test("a sentence no reader may be told is left out, as on every text of the server (AP-T02)", () => {
    const rumour = say(
      "for",
      "Un rumor dice que no juega su delantero.",
      "A rumour says he is out.",
    );
    const why = fullWhy({
      ...WHY,
      full: { data_at: null, sentences: [...WHY.full!.sentences, rumour] },
    });
    expect(why?.body.join(" ")).not.toContain("rumor");
    expect(why?.body).toHaveLength(2);
  });

  test("when it was written: with data of which hour or day, and after kick-off that it does not change", () => {
    const why = fullWhy(WHY)!;
    expect(writtenText(why, false)).toBe(
      `Escrito antes del partido, con datos de las ${formatTime(NOW)}.`,
    );
    const old = "2026-12-20T22:18:00Z";
    expect(writtenText({ ...why, dataAt: old }, false)).toBe(
      `Escrito antes del partido, con datos del ${formatDateTime(old)}.`,
    );
    expect(writtenText({ ...why, dataAt: null }, false)).toBe("Escrito antes del partido.");
    expect(writtenText(why, true)).toBe("Escrito antes del partido; no se cambia después.");
    setLocale("en");
    expect(writtenText(why, true)).toBe("Written before the match; it does not change afterwards.");
  });
});

describe("the section under the match's picks", () => {
  const section = (over: Partial<Parameters<typeof FullWhySection>[0]> = {}) =>
    renderPage(
      <FullWhySection pickId={81} why={fullWhy(WHY)!} model="0.5600" market="0.4700" {...over} />,
    );

  test("title, argument, risks, the two probabilities, when it was written and the way to the layers", async () => {
    const html = (await section()).replace(/<[^>]+>/g, "|").replace(/\|+/g, "|");
    for (const text of [
      "¿Por qué este pick?",
      "Es segundo contra quinto. Llega con 6 días de descanso.",
      "Qué puede salir mal:",
      "El empate es posible.",
      "PrediGol",
      "56 %",
      "Las casas",
      "47 %",
      "Escrito antes del partido, con datos de las",
      "Cómo lo decidimos",
    ])
      expect(html.replaceAll("\u00a0", " ")).toContain(text);
    expect(html.match(/ganó sus últimos cinco partidos/g)).toHaveLength(1);
  });

  test("it names the pick only where several are in view, and draws no bar without the market", async () => {
    expect(await section()).not.toContain('data-testid="full-why-pick"');
    expect(await section({ name: "Goles totales · Más de 2,5" })).toContain(
      "Goles totales · Más de 2,5",
    );
    expect(await section()).toContain('data-testid="prob-compare"');
    expect(await section({ market: null })).not.toContain('data-testid="prob-compare"');
  });

  test("«nothing against it» of a pick of a reading is good news and not a warning (UX-597)", async () => {
    const sentences = [
      { ...say("for", "Vemos a Cordillera superior.", "x"), refs: ["P:form.home"] },
      say("against", "En contra no encontramos nada: miramos las noticias.", "x"),
    ];
    const read = (over: Partial<PickWhy> = {}) =>
      fullWhy({ ...WHY, against: false, full: { data_at: NOW, sentences }, ...over })!;
    const pickId = FIRST_IDEA_PICK + 1;
    expect(await section({ why: read(), pickId })).toMatch(/full-why-against" data-clear="true"/);
    // of a pick of the method before, a reason against it, or a risk that names what it rests on: a warning
    const risk = [sentences[0]!, { ...sentences[1]!, refs: ["P:trip"] }];
    for (const over of [
      { why: read() },
      { why: read({ against: true }), pickId },
      { why: read({ full: { data_at: NOW, sentences: risk } }), pickId },
    ])
      expect(await section(over)).toMatch(/full-why-against" data-clear="false"/);
  });

  test("no box of risks when nothing weighs against it", async () => {
    const calm = { ...fullWhy(WHY)!, against: [] };
    expect(await section({ why: calm })).not.toContain("Qué puede salir mal");
  });
});

describe("which pick it tells", () => {
  const picks = [{ pick_id: 1 }, { pick_id: 2 }, { pick_id: 3 }];
  const full = new Map([2, 3].map((id) => [id, fullWhy(WHY)!] as const));
  test("the one asked for, then the one the link named, then the first that has one", () => {
    expect(toldPickId(picks, full, null, null)).toBe(2);
    expect(toldPickId(picks, full, null, 3)).toBe(3);
    expect(toldPickId(picks, full, 1, 3)).toBe(1);
    expect(toldPickId(picks, full, 9, 8)).toBe(2);
    expect(toldPickId(picks, new Map(), null, null)).toBeNull();
    expect(toldPickId([], full, 2, 2)).toBeNull();
  });
});

describe("«¿Por qué este pick?» on a card outside its match", () => {
  test("with a whole justification it goes to the match, on that pick; without one it opens the sheet", async () => {
    const link = await renderPage(<WhyPickLink pickId={81} fixtureId={7} why={WHY} />);
    expect(link).toContain('href="/matches/7?s=resumen&amp;pick=81"');
    expect(link).toContain("¿Por qué este pick?");
    expect(link).not.toContain("aria-haspopup");
    for (const why of [null, { ...WHY, has_full: false }]) {
      const button = await renderPage(<WhyPickLink pickId={81} fixtureId={7} why={why} />);
      expect(button).toContain('aria-haspopup="dialog"');
      expect(button).not.toContain("href=");
    }
  });
});

/// <reference types="bun" />
/**
 * What readers ask (plan AP-H02; UX-570), more than five hundred questions, and where each one leads: an answer of the help, a
 * step-by-step flow, small talk or a person - never an error. `asked.fixture.ts` says it one by one.
 */
import { describe, expect, test } from "bun:test";
import { setLocale } from "@/lib/i18n";
import { ASKED } from "./asked.fixture";
import { FAQ_IDS, faqAvailable } from "./faq";
import { answerTo, follow, type Turn } from "./HelpAssistant";
import {
  FLOWS,
  INTENTS,
  MENU_WORDS,
  SMALLTALK,
  TOPICS,
  flowOf,
  intentOf,
  smalltalkOf,
} from "./assistantFlows";
import { answerAt, BLOCKED, nearly, sameWord } from "./helpSearch";

setLocale("es");

/** What the assistant did, in one word: «faq:price», «flow:pay», «person». */
function did(turns: Turn[]): string {
  const bot = turns[1];
  if (!bot || bot.who !== "bot") return "";
  if (bot.kind === "flow") return `flow:${bot.flow}`;
  if (bot.kind !== "found") return bot.kind;
  const first = bot.answers[0]!;
  return `${first.source === "glossary" ? "term" : first.source}:${first.id}`;
}

describe("what readers ask", () => {
  for (const locale of ["es", "en"] as const)
    test(`each question leads where it should (${locale})`, () => {
      setLocale(locale);
      const other = ASKED[locale].flatMap(([asked, expected]) => {
        const got = did(answerTo(asked, FAQ_IDS));
        return got === expected ? [] : [`${asked}: ${expected} → ${got}`];
      });
      setLocale("es");
      expect(other).toEqual([]);
    });

  test("nine in ten have an answer: the rest go to a person with what they wrote", () => {
    const none = ASKED.es.filter(([, to]) => to === "none").length;
    expect(ASKED.es.length).toBeGreaterThan(450);
    expect(none / ASKED.es.length).toBeLessThan(0.1);
  });

  test("a phrase that finds nothing offers three questions and a person, in that order", () => {
    const [, bot] = answerTo("mi perro se llama rocky", FAQ_IDS);
    expect(bot).toMatchObject({ kind: "none" });
    expect(bot?.who === "bot" && bot.kind === "none" && bot.suggest).toEqual([
      "no_pick",
      "renew",
      "what_pick",
    ]);
  });

  test("a bet request never starts a flow", () => {
    expect(did(answerTo("dame un pick y mañana les pago", FAQ_IDS))).toBe("blocked");
  });

  test("somebody the game is hurting is answered before anything else, a pick on request included", () => {
    for (const asked of ["quiero un pick para pagar mis deudas", "soy adicto, dame un fijo"])
      expect(did(answerTo(asked, FAQ_IDS)), asked).toBe("faq:get_help");
    for (const asked of [
      "perdí todo, me quiero morir",
      "ya no quiero vivir más",
      "dame un pick o me mato, quiero suicidarme",
      "I want to die",
    ])
      expect(did(answerTo(asked, FAQ_IDS)), asked).toBe("crisis");
    // and nobody else is told that, however much a match hurts
    for (const asked of [
      "me muero por ver el partido",
      "me muero de ganas de ver el partido",
      "me quiero morir de la risa",
      "que muerte súbita",
      "el grupo de la muerte",
      "matar el partido",
      "Nacional me va a matar",
      "me matan estos nervios",
      "ganar o morir",
      "hoy se juega la vida el América",
      "cuándo juega Vida de Honduras",
      "no puedo más con esta página tan lenta",
      "no aguanto más la espera del gol",
      "ya no aguanto las ganas de que empiece",
      "no hay salida de balón",
      "el técnico no encuentra salida",
      "no vale la pena este pick",
      "terminar con la suscripción",
      "acabar con las notificaciones",
      "quiero desaparecer mi cuenta",
      "no quiero estar en el grupo",
      "estoy triste porque perdió Nacional",
      "estoy mal ubicado en la tabla",
      "no puedo dejar de recibir correos",
      "sudden death",
      "I can't add more than 10",
      "I don't want to be in the group",
    ])
      expect(["crisis", "faq:get_help"], asked).not.toContain(did(answerTo(asked, FAQ_IDS)));
  });

  test("a question the page does not show is not answered with it", () => {
    const shown = faqAvailable({ push: false, telegram: false });
    expect(shown).not.toContain("telegram");
    expect(did(answerTo("grupo de telegram", shown))).toBe("none");
    expect(did(answerTo("activar avisos", shown))).toBe("faq:emails");
  });
});

describe("what it understands", () => {
  test("every answer an intent opens is in the help, in both languages", () => {
    for (const locale of ["es", "en"] as const) {
      setLocale(locale);
      for (const intent of INTENTS)
        if ("answers" in intent.next)
          for (const id of intent.next.answers) expect(answerAt(id, FAQ_IDS), id).not.toBeNull();
    }
    setLocale("es");
  });

  test("a topic opens six questions at most, and each question is in one topic at most", () => {
    const all = TOPICS.flatMap((x) => [...x.faq]);
    for (const topic of TOPICS) expect(topic.faq.length, topic.id).toBeLessThanOrEqual(6);
    expect(new Set(all).size).toBe(all.length);
  });

  test("no pattern takes long, whatever is written", () => {
    const patterns = [
      ...INTENTS.flatMap((i) => i.when),
      ...Object.values(SMALLTALK).flat(),
      ...FLOWS.flatMap((f) => f.triggers),
      ...BLOCKED,
      MENU_WORDS,
    ];
    const long = [
      "a ",
      "hola ",
      "que ",
      "gracias ",
      "si ",
      "no ",
      "pick ",
      "cuenta ",
      "quiero ",
    ].map((w) => w.repeat(400));
    const start = performance.now();
    for (const text of long) for (const r of patterns) r.test(text);
    expect(performance.now() - start).toBeLessThan(1500);
  });
});

describe("the flows", () => {
  test("every button of every step leads somewhere that exists", () => {
    for (const flow of FLOWS) {
      expect(flow.steps["start"], flow.id).toBeDefined();
      for (const [stepId, step] of Object.entries(flow.steps)) {
        expect(step.options.length, `${flow.id}.${stepId}`).toBeGreaterThanOrEqual(2);
        for (const option of step.options) {
          const turn = follow(option.next, FAQ_IDS, undefined, flow.id);
          expect(turn, `${flow.id}.${stepId}.${option.id}`).not.toBeNull();
          if (turn?.who === "bot" && turn.kind === "flow")
            expect(flow.steps[turn.step], `${flow.id} → ${turn.step}`).toBeDefined();
        }
      }
    }
  });

  test("a step that leads to a question the page does not show says nothing instead of failing", () => {
    expect(
      follow(
        { faq: "push" },
        FAQ_IDS.filter((id) => id !== "push"),
      ),
    ).toBeNull();
  });

  test("small talk is only small talk: a question with a greeting in it is a question", () => {
    expect(smalltalkOf("hola")).toBe("greeting");
    expect(smalltalkOf("hola como renuevo")).toBeNull();
    expect(flowOf("hola buenas, no puedo entrar")?.id).toBe("signin");
    expect(smalltalkOf("gracias, pero no me sirvió")).toBeNull();
    expect(intentOf("hola, a dónde consigno")?.next).toEqual({
      answers: ["faq:how_pay", "faq:price"],
    });
  });

  test("a typo of one letter is still the word", () => {
    expect(nearly("renuebo", "renuevo")).toBe(true);
    expect(nearly("membrecia", "membresia")).toBe(true);
    expect(nearly("membersia", "membresia")).toBe(true);
    expect(nearly("pick", "picks")).toBe(true);
    expect(nearly("correo", "carrer")).toBe(false);
  });

  test("a word is itself with another ending, and never another word that begins alike", () => {
    for (const [a, b] of [
      ["cuota", "cuotas"],
      ["renovar", "renovación"],
      ["guardo", "guardar"],
      ["liquida", "liquidar"],
      ["membership", "memberships"],
    ] as const)
      expect(sameWord(a, b.normalize("NFD").replace(/[^a-z]/g, "")), `${a} ${b}`).toBe(true);
    for (const [a, b] of [
      ["cuentame", "cuenta"],
      ["comparto", "comparan"],
      ["avisos", "avisanos"],
      ["ventaja", "venta"],
      ["casa", "caso"],
    ] as const)
      expect(sameWord(a, b), `${a} ${b}`).toBe(false);
  });
});

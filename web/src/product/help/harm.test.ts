/// <reference types="bun" />
/** What somebody the game is hurting writes in the search is asked to nobody (UX-591), and a name always is. */
import { describe, expect, test } from "bun:test";
import { ASKED } from "./asked.fixture";
import { staysHere } from "./harm";

/** What the search would ask for while a text is typed letter by letter, from its second letter. */
function asked(text: string): string[] {
  return [...text]
    .map((_, i) => text.slice(0, i + 1))
    .filter((typed) => typed.length > 1 && !typed.endsWith(" ") && !staysHere(typed));
}

const crisis = [...ASKED.es, ...ASKED.en].flatMap(([text, to]) => (to === "crisis" ? [text] : []));

describe("somebody who may hurt themselves", () => {
  test("no phrase of the help's is asked for, however it is written", () => {
    expect(crisis.length).toBeGreaterThan(35);
    expect(crisis.filter((text) => !staysHere(text))).toEqual([]);
    expect(staysHere("NO PUEDO MÁS!!!")).toBe(true);
    expect(staysHere("me quiero morir, ya no sé qué hacer")).toBe(true);
  });

  test("nor what gives it away before it is finished", () => {
    const tells =
      /\b(suici|mat|morir|muer|lastim|da[nñ]o|despert|desap|vivir|seguir|salida|locura|extra[nñ]|kill|die|dead|to live|hurt|harm)/i;
    const typed = [...crisis, "suicidio", "quiero matarme", "voy a matarme", "I want to die"];
    expect(typed.flatMap(asked).filter((text) => tells.test(text))).toEqual([]);
  });
});

test("what somebody says of their own gambling is not asked for either, once it is said", () => {
  for (const text of [
    "soy ludópata",
    "no puedo parar de apostar",
    "perdí todo",
    "gambling addiction",
  ])
    expect(staysHere(text)).toBe(true);
});

test("a name is asked for from its second letter to its last", () => {
  for (const name of [
    "Pape Matar Sarr",
    "Papa Demba Camara",
    "No Dong-Geon",
    "Do Nascimento",
    "Can Uzun",
    "Como 1907",
    "CD Vida",
    "Youssef En-Nesyri",
    "Nicolás Pareja",
    "Süreyya Suiçmez",
    "Real Sociedad",
    "A Coruña",
    "Ando Takuma",
    "Mama Baldé",
  ])
    expect([name, asked(name).length]).toEqual([
      name,
      [...name].filter((_, i) => i > 0 && name[i] !== " ").length,
    ]);
});

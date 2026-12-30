/// <reference types="bun" />
/** The search finds PrediGol's own pages and what the help says (UX-571), and never puts them before a team that was typed. */
import { afterEach, describe, expect, test } from "bun:test";
import { moreItems, type NavFlags } from "@/components/layout/nav";
import { setLocale } from "@/lib/i18n";
import { NO_REACH } from "@/product/help/reach";
import { helpFor } from "./help";
import { asksSomething, pagesFor, pagesOf, viewOf } from "./pages";

setLocale("es");
afterEach(() => setLocale("es"));

const FLAGS: NavFlags = { v2: true, news: true, profiles: true, competitions: true };
const all = (f: NavFlags = FLAGS) => pagesOf(f, moreItems(true, true, f));
const found = (term: string, f?: NavFlags) => pagesFor(term, all(f)).pages.map((p) => p.to);

describe("the pages", () => {
  test("each one once, with its name and what «Más» says of it", () => {
    const pages = all();
    expect(new Set(pages.map((p) => p.to)).size).toBe(pages.length);
    expect(pages.map((p) => p.to)).toEqual(
      expect.arrayContaining(["/home", "/matches", "/polla", "/reto", "/competitions", "/help"]),
    );
    for (const p of pages) {
      expect(p.name, p.to).not.toContain("nav.");
      expect(p.hint.length, p.to).toBeGreaterThan(10);
    }
    expect(pages.find((p) => p.to === "/polla")?.hint).toContain("amigos");
  });

  test("by its name, by another word readers use and by how it begins", () => {
    expect(found("polla")).toEqual(["/polla"]);
    expect(found("la polla")).toEqual(["/polla"]);
    expect(found("quiniela")).toEqual(["/polla"]);
    expect(found("Rachas")[0]).toBe("/streaks");
    expect(found("donde ver")[0]).toBe("/donde-verlo");
    expect(found("tv")).toEqual([]); // two letters name too many things
    expect(found("televisión")).toEqual(["/donde-verlo"]);
    expect(found("mis picks")).toContain("/my-picks");
    expect(found("goleadores")).toEqual(["/competitions"]);
    expect(found("reto")[0]).toBe("/reto");
    setLocale("en");
    expect(pagesFor("streaks", all()).pages.map((p) => p.to)[0]).toBe("/streaks");
  });

  test("a team is not a page, and a page that only begins like what was typed is not sure", () => {
    for (const team of ["nacional", "real madrid", "millonarios", "como"])
      expect(found(team), team).toEqual([]);
    expect(pagesFor("polla", all()).sure).toBe(true);
    expect(pagesFor("par", all())).toMatchObject({ sure: false });
    expect(found("par")).toEqual(["/matches", "/parlays"]);
    expect(found("")).toEqual([]);
  });

  test("only what this reader can open: «Solo fútbol» has no odds, picks or parlays", () => {
    const calm: NavFlags = { ...FLAGS, noPrices: true };
    for (const term of ["cuotas", "picks", "parlays"]) expect(found(term, calm), term).toEqual([]);
    expect(all({ ...FLAGS, competitions: false }).map((p) => p.to)).not.toContain("/competitions");
  });
});

describe("what the search shows", () => {
  const typed = { typing: true, crisis: false, pending: false, error: false, found: 0 };

  test("the pages and the help are said also when the teams cannot be asked for", () => {
    expect(viewOf({ ...typed, error: true, found: 2 })).toBe("results");
    expect(viewOf({ ...typed, error: true })).toBe("error");
    expect(viewOf(typed)).toBe("none");
    expect(viewOf({ ...typed, pending: true, error: true, found: 2 })).toBe("waiting");
    expect(viewOf({ ...typed, typing: false, crisis: true })).toBe("idle");
  });

  test("where to call waits for nothing and goes alone", () => {
    expect(viewOf({ ...typed, crisis: true, pending: true })).toBe("crisis");
    expect(viewOf({ ...typed, crisis: true, error: true, found: 3 })).toBe("crisis");
  });
});

describe("the help in the search", () => {
  const ALL = { push: true, telegram: true };
  const ids = (term: string, available = ALL) =>
    helpFor(term, available, NO_REACH).answers.map((a) => a.id);

  test("a question is one, a name is not", () => {
    for (const q of ["cómo pago", "no me llega el correo", "dónde ver nacional", "nequi?  ya"])
      expect(asksSomething(q), q).toBe(true);
    for (const q of ["como", "nacional", "real madrid", "polla", ""])
      expect(asksSomething(q), q).toBe(false);
  });

  test("a question said the way people say it, with its answer", () => {
    const [first] = helpFor("a dónde consigno", ALL, NO_REACH).answers;
    expect(first).toMatchObject({ id: "how_pay", hash: "faq-how_pay" });
    expect(first?.answer).toContain("Bre-B");
    expect(ids("me hackearon")[0]).toBe("change_password");
    expect(ids("cómo pago")).toEqual(["how_pay", "price"]);
    expect(ids("no me llega el correo")).toEqual(["no_mail"]);
  });

  test("nothing by a piece of a word, a club that looks like a question, nor what is not available", () => {
    for (const q of ["par", "asdfgh", "como 1907", "nacional", "real madrid"])
      expect(ids(q), q).toEqual([]);
    expect(ids("grupo de telegram")).toEqual(["telegram"]);
    expect(ids("grupo de telegram", { push: true, telegram: false })).toEqual([]);
  });

  test("somebody who talks of hurting themselves is told where to call, and nothing else", () => {
    const said = helpFor("me quiero morir", ALL, NO_REACH);
    expect(said.answers).toEqual([]);
    expect(said.crisis?.text).toContain("Línea 106");
    expect(helpFor("cómo pago", ALL, NO_REACH).crisis).toBeNull();
  });
});

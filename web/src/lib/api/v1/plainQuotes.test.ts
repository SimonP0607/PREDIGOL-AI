/// <reference types="bun" />
/** UX-374: a name the provider stored with its apostrophe as an entity reaches every page as the reader writes it. */
import { describe, expect, test } from "bun:test";
import { plainQuotes } from "./client";

const read = (value: unknown) => JSON.parse(plainQuotes(JSON.stringify(value))) as unknown;

describe("an answer's apostrophes", () => {
  test("written as an entity they come back as an apostrophe, wherever they are, and the answer keeps its shape", () => {
    expect(
      read({ data: [{ name: "N. O&apos;Reilly", team: "Côte d&#39;Or", minutes: 90, x: null }] }),
    ).toEqual({ data: [{ name: "N. O'Reilly", team: "Côte d'Or", minutes: 90, x: null }] });
    expect(read(["Brighton &amp; Hove", "O&amp;apos;Brien", "O&#x27;Neill"])).toEqual([
      "Brighton & Hove",
      "O'Brien",
      "O'Neill",
    ]);
  });

  test("nothing else is touched: a quote, a tag's entity or an ampersand of an address stay as they were", () => {
    const same = [
      'dijo «hola» y "adiós"',
      "a &lt;b&gt; c",
      "/x?a=1&b=2",
      "&quot;",
      "A&P;",
      "\\ \n ñ",
    ];
    expect(read(same)).toEqual(same);
    expect(plainQuotes("sin nada")).toBe("sin nada");
  });
});

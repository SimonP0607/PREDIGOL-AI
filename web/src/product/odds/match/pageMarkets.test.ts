/// <reference types="bun" />
/** Láminas C02 and C04 (UX-346): the three markets of a match's prices fit the choice of a 360 px phone, with their own words. */
import { expect, test } from "bun:test";
import en from "@/locales/en/oddspage.json";
import es from "@/locales/es/oddspage.json";
import { PAGE_MARKETS } from "./pageMarkets";

test("each market has its short word in both languages", () => {
  expect(PAGE_MARKETS.map((p) => es.market[p.word])).toEqual(["1X2", "Goles 2,5", "Ambos marcan"]);
  for (const words of [es.market, en.market])
    for (const p of PAGE_MARKETS) expect(words[p.word].length).toBeLessThanOrEqual(12);
});

/// <reference types="bun" />
/**
 * UX-407: no word of a match's header is cut in two on a phone. Its first row is a line of text: as a row of boxes, a long round of 2026
 * («Playoff por una plaza en la Premier League rusa · Vuelta») left 24 px for the last word at 390 px wide, and the phone wrote «Vuel»
 * over «ta». And the two names take the size their longest word needs.
 */
import { afterEach, describe, expect, test } from "bun:test";
import { renderToStaticMarkup } from "react-dom/server";
import { setLocale } from "@/lib/i18n";
import { RoundLine } from "./MatchHeader";
import { namesSize } from "./model";

setLocale("es");
afterEach(() => setLocale("es"));

const competition = {
  id: 157,
  name: "Premier League",
  country: "Russia",
  provider_league_id: 235,
  season: 2025,
  competition_type: "league",
  is_tracked: true,
  logo_url: null,
  flag_url: null,
  country_code: "RU",
  priority_group: 4,
} as unknown as Parameters<typeof RoundLine>[0]["competition"];

const html = (round: string | null, place: string | null) =>
  renderToStaticMarkup(<RoundLine competition={competition} round={round} place={place} />);

describe("the competition, the round and the leg", () => {
  test("in one line of text: no word is a box a narrow screen can cut", () => {
    const out = html("Playoff por una plaza en la Premier League rusa", "Vuelta");
    const row = /^<div class="([^"]*)"/.exec(out)?.[1]?.split(" ") ?? [];
    expect(row).toContain("break-words");
    expect(row).not.toContain("flex");
    expect(out).toContain("<span>Playoff por una plaza en la Premier League rusa</span>");
    expect(out).toContain('<span data-testid="tie-place">Vuelta</span>');
    // the dot stays with the word before it, and the next one can go to another line
    expect(out.split("\u00a0· ")).toHaveLength(3);
  });

  test("only what there is", () => {
    expect(html("Jornada 16", null).split("\u00a0· ")).toHaveLength(2);
    expect(html(null, null)).not.toContain("·");
  });
});

describe("the two names beside the score", () => {
  test("both take the size the longest word of either needs", () => {
    const usual = namesSize("Once Caldas", "América de Cali");
    const small = namesSize("Hull City", "Middlesbrough");
    expect(small).not.toBe(usual);
    expect(namesSize("Middlesbrough", "Hull City")).toBe(small);
    // it is the word that does not fit, not the name: a long name takes more lines
    expect(namesSize("Independiente Valle del Cauca", "Real Santander")).toBe(small);
    expect(namesSize("New England Revolution", "St. Louis City")).toBe(usual);
    expect(namesSize("Vancouver Whitecaps", "Paris Saint-Germain")).toBe(usual);
    const least = namesSize("Borussia Mönchengladbach", "1. FC Köln");
    expect([usual, small]).not.toContain(least);
  });
});

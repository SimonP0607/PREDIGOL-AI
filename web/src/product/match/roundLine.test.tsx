/// <reference types="bun" />
/**
 * UX-407: no word of a match's header is cut in two on a phone. Its first row is a line of text: as a row of boxes, a long round of 2026
 * («Playoff por una plaza en la Premier League rusa · Vuelta») left 24 px for the last word at 390 px wide, and the phone wrote «Vuel»
 * over «ta». And the two names take the size their longest word needs.
 */
import { afterEach, describe, expect, test } from "bun:test";
import { renderToStaticMarkup } from "react-dom/server";
import { setDisplay } from "@/lib/display";
import { setLocale } from "@/lib/i18n";
import { MatchHeader, RoundLine } from "./MatchHeader";
import { namesSize } from "./model";
import { phaseCtx, renderPage } from "./phaseFixtures";

setLocale("es");
afterEach(() => {
  setLocale("es");
  setDisplay(null); // the hour's format is the module's: a page drawn at 12 h left it so for the next file
});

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
    expect(namesSize("Vancouver Whitecaps", "Paris Saint-Germain")).toBe(usual);
    // «Manchester», one step below the usual: with the countdown between them the column has 80 px (UX-462)
    const step = namesSize("Newcastle", "Manchester City");
    expect([usual, small]).not.toContain(step);
    expect(namesSize("New England Revolution", "St. Louis City")).toBe(step);
    const least = namesSize("Borussia Mönchengladbach", "1. FC Köln");
    expect([usual, step, small]).not.toContain(least);
  });

  test("keep their words whole, and their room when the hour is long (UX-462)", async () => {
    const drawn = (time_format: "24h" | "12h") =>
      renderPage(<MatchHeader ctx={phaseCtx("scheduled")} />, (client) =>
        client.setQueryData(["auth", "me"], { id: 1, role: "USER", display: { time_format } }),
      );
    const narrow = /class="numeric [^"]*max-\[389px\]:text-2xl/;
    const out = await drawn("24h");
    const boxes = [...out.matchAll(/class="([^"]*)" data-testid="team-name"/g)].map((m) => m[1]);
    expect(boxes).toHaveLength(2);
    // its box is as wide as its longest word: with `break-words` a rounding wrote «Mancheste» over «r City»
    for (const c of boxes) expect(c).not.toContain("break-words");
    expect(out).not.toMatch(narrow);
    expect(await drawn("12h")).toMatch(narrow);
  });
});

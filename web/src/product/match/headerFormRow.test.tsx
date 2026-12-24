/// <reference types="bun" />
/**
 * UX-436: on a phone a team's column in the header is 57 to 90 px wide and its last five results 112: the card cut the outer ones. There
 * they go in a row of their own, the home side's at the left and the away side's at the right; wider, under each name as before.
 */
import { afterEach, describe, expect, test } from "bun:test";
import { setLocale } from "@/lib/i18n";
import type { MatchCtx } from "./context";
import { MatchHeader } from "./MatchHeader";
import { type Phase, phaseCtx, renderPage } from "./phaseFixtures";

setLocale("es");
afterEach(() => setLocale("es"));

/** The header of a match whose two sides have three results behind. */
function withForm(phase: Phase): MatchCtx {
  const ctx = phaseCtx(phase);
  const matches = (["W", "D", "L"] as const).map((result, i) => ({
    fixture_id: i + 1,
    kickoff_at: `2026-09-0${i + 1}T18:00:00Z`,
    opponent: "Rival",
    venue: "H",
    goals_for: 1,
    goals_against: 0,
    result,
  }));
  const form = { status: "ok", data: ["home", "away"].map((side) => ({ side, matches })) };
  return {
    ...ctx,
    center: { ...ctx.center, data: { ...ctx.center.data, form } },
  } as unknown as MatchCtx;
}

describe("the last five in the match's header", () => {
  test("a row for a phone, with whose they are, and under each name from there on", async () => {
    const ctx = withForm("scheduled");
    const html = await renderPage(<MatchHeader ctx={ctx} />);
    expect(html.match(/data-testid="header-form" class="hidden sm:flex"/g)?.length).toBe(2);
    const row = /data-testid="header-form-row".*?<\/div>/s.exec(html)?.[0] ?? "";
    expect(html).toMatch(/class="[^"]*sm:hidden[^"]*" data-testid="header-form-row"/);
    expect([...row.matchAll(/role="group" aria-label="([^"]+)"/g)].map((m) => m[1])).toEqual([
      ctx.match.home.name,
      ctx.match.away.name,
    ]);
    expect(row.match(/<ol/g)?.length).toBe(2);
  });

  test("nothing once the match is on or over", async () => {
    for (const phase of ["live", "finished"] as const) {
      const html = await renderPage(<MatchHeader ctx={withForm(phase)} />);
      expect(html).not.toContain("header-form");
    }
  });
});

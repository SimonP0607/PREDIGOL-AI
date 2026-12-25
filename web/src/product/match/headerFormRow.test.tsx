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

  test("UX-488: until they come, their place: a row on a phone and one under each name from there on", async () => {
    const ctx = phaseCtx("scheduled");
    const asked = { ...ctx, center: { ...ctx.center, data: null, loading: true } } as MatchCtx;
    const html = await renderPage(<MatchHeader ctx={asked} />);
    expect(html).not.toContain("header-form");
    expect(html).toMatch(
      /class="relative flex justify-between px-4 pb-4 max-\[339px\]:px-3 sm:hidden"/,
    );
    expect(html.match(/hidden h-5 w-28 sm:block/g)?.length).toBe(2);
    // and nothing is left of it when the match has no results to show
    const none = await renderPage(
      <MatchHeader ctx={{ ...asked, center: ctx.center } as MatchCtx} />,
    );
    expect(none).not.toContain("h-5 w-28");
  });

  test("UX-488: a match already played keeps a line for each goal its score counts, until who scored comes", async () => {
    const ctx = phaseCtx("finished");
    const asked = {
      ...ctx,
      score: { home: 2, away: 1 },
      center: { ...ctx.center, data: null, loading: true },
    } as MatchCtx;
    const html = await renderPage(<MatchHeader ctx={asked} />);
    const kept = [
      ...html.matchAll(
        /<div aria-hidden="true" class="w-full space-y-0\.5[^"]*">(.*?)<\/div><\/div>/g,
      ),
    ];
    expect(kept.map((m) => m[0].match(/\u00a0/g)?.length)).toEqual([2, 1]);
  });

  test("nothing once the match is on or over", async () => {
    for (const phase of ["live", "finished"] as const) {
      const html = await renderPage(<MatchHeader ctx={withForm(phase)} />);
      expect(html).not.toContain("header-form");
    }
  });
});

/// <reference types="bun" />
/**
 * The side column of Picks at a desk (sheet K08, UX-585): the way to the parlay of the day is said once; «Mi parlay» goes along with the
 * page while it holds something; and a day gone by shows how its parlay ended, or nothing.
 */
import type { ComponentProps } from "react";
import { afterEach, describe, expect, test } from "bun:test";
import { setLocale } from "@/lib/i18n";
import type { ParlayRecord } from "@/lib/api/v1/types_records";
import { renderPage } from "@/product/match/phaseFixtures";
import type { SlipLeg } from "@/product/records/model";
import { SlipContext, type SlipValue } from "@/product/records/slipContext";
import { PicksSide } from "./PicksSide";

setLocale("es");
afterEach(() => setLocale("es"));

const slip = (n: number): SlipValue => {
  const nothing = () => undefined;
  const legs = Array.from({ length: n }, (_, i) => ({
    key: `${i}`,
    fixture_id: i,
    market_key: "1X2",
    selection: "Home",
    line: "0",
    home: `Local ${i}`,
    away: `Visita ${i}`,
    kickoff_at: "2026-12-04T20:00:00Z",
    odds: "1.85",
    bookmaker: "Casa Dos",
  })) as SlipLeg[];
  return {
    legs,
    has: () => false,
    toggle: nothing,
    remove: nothing,
    clear: nothing,
    load: nothing,
    undo: null,
    restore: nothing,
    open: false,
    setOpen: nothing,
    panel: null,
    registerPanel: () => nothing,
  };
};

const leg = (n: number, status: string) => ({
  leg_no: n,
  pick_id: n,
  match: {
    fixture_id: 200 + n,
    kickoff_at: "2026-12-04T20:00:00Z",
    home: { id: n, name: `Local ${n}`, logo_url: null },
    away: { id: n + 50, name: `Visita ${n}`, logo_url: null },
  },
  market_key: "1X2",
  selection: "Home",
  line: "0",
  odds: "1.95",
  status,
});
const parlay = (status: string, legs: string[], over: Record<string, unknown> = {}) =>
  ({
    id: 1,
    kind: "daily",
    status,
    combined_odds: "3.80",
    p_all_low: "0.28",
    profit_units: null,
    legs: legs.map((s, i) => leg(i + 1, s)),
    ...over,
  }) as unknown as ParlayRecord;

const TODAY = "2026-12-28";
const draw = (
  daily_parlay: ParlayRecord | null,
  day = TODAY,
  picked = 0,
  evaluation_mode = false,
  over: Partial<ComponentProps<typeof PicksSide>> = {},
) =>
  renderPage(
    <SlipContext.Provider value={slip(picked)}>
      <PicksSide
        day={day}
        today={TODAY}
        board={
          {
            isError: false,
            data: { data: { evaluation_mode, daily_parlay } },
          } as unknown as ComponentProps<typeof PicksSide>["board"]
        }
        {...over}
      />
    </SlipContext.Provider>,
  );
const count = (html: string, what: string) => html.split(what).length - 1;

describe("the parlay of the day beside the picks", () => {
  test("its way to Parlays is said once, whether there is one or not", async () => {
    const some = await draw(parlay("READY", ["PENDING", "PENDING"]));
    expect(count(some, "Ver detalle")).toBe(1);
    expect(count(some, 'href="/parlays"')).toBe(1);
    expect(some).toContain("Que acierten todas");
    expect(some).not.toContain('data-testid="parlay-status"');
    const none = await draw(null);
    expect(none).toContain("Hoy PrediGol no tiene parlay");
    expect(none).not.toContain("Ver detalle");
    expect(count(none, 'href="/parlays"')).toBe(1);
  });

  test("in evaluation mode it does not say there are no picks to make one with: they are above (UX-602)", async () => {
    const html = await draw(null, TODAY, 0, true);
    expect(html).toContain("salen cada mañana, los días que hay con qué");
    expect(html).not.toContain("no hay con qué");
  });

  test("once it has begun it says how it goes, and which selection was right", async () => {
    const html = await draw(
      parlay("ACTIVE", ["WIN", "PENDING"], { progress: "PARTIAL_WON", legs_pending: 1 }),
    );
    expect(html).toContain("Va ganando");
    expect(html).toMatch(/data-testid="compact-leg-mark" data-status="WIN"/);
    expect(count(html, 'data-testid="compact-leg-mark"')).toBe(1);
  });

  test("a day gone by: how it ended and the way to the earlier ones, and no chance of what is over", async () => {
    const html = await draw(
      parlay("LOST", ["WIN", "LOSS"], { progress: "LOST", profit_units: "-1.00" }),
      "2026-12-22",
    );
    expect(html).toContain("Perdido");
    expect(html).toContain("−1,00 u");
    expect(html).not.toContain("Que acierten todas");
    expect(html).toContain('href="/parlays/history"');
    expect(html).not.toContain('href="/parlays"');
    // the page of the earlier ones goes back seven days: before those there is nowhere to send to
    const old = await draw(parlay("WON", ["WIN", "WIN"], { progress: "WON" }), "2026-12-21");
    expect(old).toContain("Ganado");
    expect(old).not.toContain("Ver detalle");
  });

  test("a day gone by without one says nothing: «hoy» would be of another day", async () => {
    const html = await draw(null, "2026-12-27");
    expect(html).not.toContain("Parlay del día");
    expect(html).not.toContain("no tiene parlay");
    expect(html).toContain('data-testid="slip-card"');
  });
});

describe("«Mi parlay» beside the picks", () => {
  const holder = (html: string) =>
    /<div class="([^"]*)" data-testid="picks-side-slip"/.exec(html)?.[1];

  test("it goes along with the page only while it holds something", async () => {
    expect(holder(await draw(null, TODAY, 2))).toContain("sticky");
    expect(holder(await draw(null, TODAY, 0))).toBe("");
  });

  test("never taller than the window: its list scrolls, and the button to save is out of it", async () => {
    const html = await draw(null, TODAY, 7);
    expect(/<section[^>]*data-testid="slip-card"[^>]*>/.exec(html)?.[0]).toContain("max-h-");
    const list = html.slice(html.indexOf('data-testid="slip-card-legs"'), html.indexOf("</ol>"));
    expect(count(list, 'data-testid="slip-card-leg"')).toBe(7);
    expect(list).not.toContain('data-testid="slip-card-save"');
    expect(html).toContain('data-testid="slip-card-save"');
  });

  test("without a price on the page, or anything in it, it is not there, nor a parlay to miss: only what the forecasts came to (UX-617)", async () => {
    const check = <p data-testid="the-check">¿Se cumplen?</p>;
    const html = await draw(null, TODAY, 0, false, { prices: false, check });
    expect(html).not.toContain('data-testid="slip-card"');
    expect(html).not.toContain("Parlay del día");
    expect(html).toContain('data-testid="the-check"');
    // something in it stays with the reader on any day, and a parlay that was built is told
    expect(await draw(null, TODAY, 2, false, { prices: false, check })).toContain(
      'data-testid="slip-card"',
    );
    const built = parlay("READY", ["PENDING", "PENDING"]);
    expect(await draw(built, TODAY, 0, false, { prices: false, check })).toContain("Ver detalle");
    // with prices, both are over the check
    const priced = await draw(null, TODAY, 0, false, { check });
    expect(priced.indexOf('data-testid="slip-card"')).toBeLessThan(priced.indexOf("the-check"));
    expect(priced.indexOf("Hoy PrediGol no tiene parlay")).toBeLessThan(
      priced.indexOf("the-check"),
    );
  });
});

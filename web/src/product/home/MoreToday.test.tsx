/// <reference types="bun" />
/** «Más para hoy» (UX-583): one card, a line for each module that has something to say today, and each line one way in. */
import { afterEach, beforeEach, describe, expect, setSystemTime, test } from "bun:test";
import { live } from "@/lib/api/v1/queries";
import { setLocale } from "@/lib/i18n";
import { getTimeZone, setTimeZone } from "@/lib/time";
import { renderPage } from "@/product/match/phaseFixtures";
import { MoreToday } from "./MoreToday";

const zone = getTimeZone();
beforeEach(() => {
  setLocale("es");
  setTimeZone("America/Bogota");
  setSystemTime(new Date("2026-12-28T15:00:00Z"));
});
afterEach(() => {
  setTimeZone(zone);
  setSystemTime();
});

const club = (id: number, name: string) => ({ id, name, logo_url: null });
const reach = (best: number, worst: number) => ({ points: 30, best, worst, wishes: [], level: [] });
const NEEDS = {
  team: club(1, "Junior"),
  match: {
    fixture_id: 7,
    kickoff_at: "2026-12-28T23:10:00Z",
    status_group: "scheduled",
    home: club(1, "Junior"),
    away: club(2, "Millonarios"),
  },
  rank: 4,
  win: reach(2, 4),
  draw: reach(3, 5),
  loss: reach(4, 6),
};
const STREAK = {
  mine: true,
  today: 23,
  team: {
    team: club(3, "Nacional"),
    main: { key: "over_25", count: 7 },
    next: { fixture_id: 8, kickoff_at: "2026-12-29T00:30:00Z" },
  },
};
const POOLS = { missing: { count: 4, first_at: "2026-12-28T23:10:00Z", pool_id: 12, round: null } };

const page = (with_: Partial<Record<"needs" | "streak" | "pools", unknown>>) =>
  renderPage(<MoreToday className="order-2" />, (c) => {
    const put = (key: readonly unknown[], data: unknown) =>
      c.setQueryData(key as unknown[], { status: "ok", data });
    if (with_.needs) put(live.myNeeds.queryKey, with_.needs);
    if (with_.streak) put(live.streakHighlight.queryKey, with_.streak);
    if (with_.pools) put(live.pools.queryKey, with_.pools);
  });

describe("«Más para hoy»", () => {
  test("a line each, the one that will not wait first, and every line leads to its module", async () => {
    const html = await page({ needs: [NEEDS], streak: STREAK, pools: POOLS });
    expect(html).toContain("Más para hoy");
    expect([...html.matchAll(/<li[^>]*data-testid="([\w-]+)"/g)].map((m) => m[1])).toEqual([
      "home-pool",
      "home-serves",
      "home-streak",
    ]);
    expect([...html.matchAll(/<a [^>]*href="([^"]+)"/g)].map((m) => m[1])).toEqual([
      "/polla/12",
      "/que-le-sirve",
      "/streaks",
    ]);
    expect(html).toContain("Te faltan 4 marcadores en la polla");
    expect(html).toContain("El primero cierra hoy a las 18:10");
    expect(html).toContain("Juega hoy a las 19:30 · 22 rachas más");
  });

  test("a module with nothing today has no line; without lines the card is not drawn", async () => {
    expect(await page({ streak: STREAK })).not.toContain("home-pool");
    const none = await page({});
    expect(none).not.toContain("<li");
    // it is there for whatever arrives later, and shows with its first line
    expect(none).toContain('class="hidden has-[li]:block order-2"');
  });
});

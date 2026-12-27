/// <reference types="bun" />
/**
 * «Dónde verlo» (UX-534), without a browser: what is known of each league and until when, that a match nobody can watch any more is not
 * listed, the page by hour, by channel and by the reader's teams, and the line of a match.
 */
import { afterEach, beforeEach, describe, expect, setSystemTime, test } from "bun:test";
import { live } from "@/lib/api/v1/queries";
import type { MatchSummary } from "@/lib/api/v1/types";
import { setLocale } from "@/lib/i18n";
import { setTimeZone } from "@/lib/time";
import en from "@/locales/en/tv.json";
import es from "@/locales/es/tv.json";
import { renderPage } from "@/product/match/phaseFixtures";
import { dayMatchesQuery } from "@/product/matches/query";
import { ChannelLine } from "./Channels";
import { whereToWatch } from "./rights";
import { shownOf, TvPage } from "./TvPage";

/** Sunday 27 December 2026, 8:00 in Bogotá. */
const NOW = Date.parse("2026-12-27T13:00:00Z");

beforeEach(() => {
  setSystemTime(new Date(NOW));
  setLocale("es");
  setTimeZone("America/Bogota");
});
afterEach(() => {
  setSystemTime();
  setLocale("es");
  setTimeZone("UTC");
});

const match = (
  id: number,
  league: [number, string, string],
  home: string,
  at: string,
  group = "scheduled",
): MatchSummary =>
  ({
    id,
    kickoff_at: at,
    status_short: group === "live" ? "1H" : "NS",
    status_group: group,
    competition: { id: league[0], provider_league_id: league[0], name: league[1], country: league[2] }, // prettier-ignore
    home: { id: id * 10, name: home },
    away: { id: id * 10 + 1, name: `Visita ${id}` },
    score: null,
  }) as unknown as MatchSummary;

const PREMIER: [number, string, string] = [39, "Premier League", "England"];
const LALIGA: [number, string, string] = [140, "La Liga", "Spain"];
const EGYPT: [number, string, string] = [233, "Premier League", "Egypt"];

const ROWS = [
  match(2, LALIGA, "Betis", "2026-12-27T20:00:00Z"),
  match(1, PREMIER, "Coventry", "2026-12-27T14:00:00Z"),
  match(3, EGYPT, "Al Ahly", "2026-12-27T15:00:00Z"),
  match(4, PREMIER, "Leeds", "2026-12-27T12:30:00Z", "live"),
  match(5, PREMIER, "Fulham", "2026-12-27T09:00:00Z", "finished"),
];

describe("what is known", () => {
  test("a league, its channels, and the day it stops being told", () => {
    expect(whereToWatch(39, "2026-12-27T14:00:00Z")).toEqual({
      on: ["ESPN", "Disney+"],
      how: "all",
    });
    expect(whereToWatch(140, "2026-12-27T20:00:00Z")).toEqual({
      on: ["ESPN", "Disney+", "DSports", "DGO"],
      how: "split",
    });
    expect(whereToWatch(2, "2027-06-05T19:00:00Z")).not.toBeNull();
    expect(whereToWatch(2, "2027-09-14T19:00:00Z")).toBeNull(); // the Champions League is shared from then on
    expect(whereToWatch(13, "2026-12-30T00:00:00Z")).toBeNull();
    expect(whereToWatch(13, "2027-02-10T00:00:00Z")?.on).toContain("HBO Max");
    expect(whereToWatch(233, "2026-12-27T15:00:00Z")).toBeNull();
  });

  test("what can still be watched and is known, the first to begin first", () => {
    expect(shownOf(ROWS).map((x) => x.match.id)).toEqual([4, 1, 2]);
  });

  test("the line of a match", async () => {
    const line = async (id: number) =>
      (await renderPage(<ChannelLine where={whereToWatch(id, "2026-12-27T14:00:00Z")!} />))
        .replace(/<[^>]*>/g, " ")
        .replace(/\s+/g, " ")
        .trim();
    expect(await line(39)).toBe("En Colombia: ESPN y Disney+");
    expect(await line(140)).toBe("En Colombia: ESPN, Disney+, DSports o DGO");
    expect(await line(94)).toBe("En Colombia: DGO · algunos partidos");
  });
});

describe("the page", () => {
  const page = (rows: MatchSummary[], teams: { id: number }[] = [], suggested = false) =>
    renderPage(<TvPage />, (client) => {
      client.setQueryData(dayMatchesQuery("2026-12-27").queryKey, { rows, total: rows.length });
      client.setQueryData(live.favorites.queryKey, { teams, suggested });
    });

  test("each match with its hour, its league and its channels; the one being played says so", async () => {
    const html = await page(ROWS);
    const text = html.replace(/<[^>]*>/g, " ").replace(/\s+/g, " ");
    expect(html.match(/data-testid="tv-channels"/g)).toHaveLength(3);
    expect(text.indexOf("Leeds")).toBeLessThan(text.indexOf("Coventry"));
    expect(text).toContain("En vivo");
    expect(text).toContain("La Liga · España");
    expect(text).toContain("según el partido");
    expect(text).not.toContain("Al Ahly");
    expect(text).not.toContain("Fulham");
    expect(html).toContain('data-testid="tv-filter-DSports"');
    expect(html).not.toContain('data-testid="tv-filter-Win Sports"');
    expect(html).not.toContain('data-testid="tv-filter-mine"');
  });

  test("«Tus equipos» only for who follows one; a day without any says so", async () => {
    expect(await page(ROWS, [{ id: 10 }])).toContain('data-testid="tv-filter-mine"');
    // the suggested ones are nobody's
    expect(await page(ROWS, [{ id: 10 }], true)).not.toContain('data-testid="tv-filter-mine"');
    expect(await page([ROWS[2]!])).toContain(es.empty);
  });
});

test("both languages say the same things, and no price nor forecast is in them", () => {
  expect(Object.keys(en)).toEqual(Object.keys(es));
  expect(JSON.stringify(es)).not.toMatch(/cuota|apuesta|probab|proveedor/i);
});

/// <reference types="bun" />
/**
 * UX-582: until a league shares a round out, all of it is written on one day at one hour, and the page gave that hour as good. The API says which
 * matches are like that (`hour_unsaid`); where a line only says when a team plays, a match over a week ahead is a day.
 */
import { afterAll, afterEach, beforeEach, describe, expect, setSystemTime, test } from "bun:test";
import type { MatchSummary, TeamDetail } from "@/lib/api/v1/types";
import type { NextFixture } from "@/lib/api/v1/types_today";
import { setLocale } from "@/lib/i18n";
import { formatKickoff, getTimeZone, setTimeZone } from "@/lib/time";
import { NextRow } from "@/product/home/TodayBlocks";
import type { MatchCtx } from "@/product/match/context";
import { MatchHeader } from "@/product/match/MatchHeader";
import { phaseCtx, renderPage } from "@/product/match/phaseFixtures";
import { whenCloses } from "@/product/pools/model";
import { TeamPage } from "@/product/teams/TeamPage";
import { MatchRow } from "./MatchRow";
import type { MatchItem } from "./model";

const NOW = Date.parse("2026-12-28T17:00:00Z");
/** Saturday 23 January, four in the afternoon in Bogotá. */
const FAR = "2027-01-23T21:00:00Z";
const zone = getTimeZone();

beforeEach(() => {
  setLocale("es");
  setTimeZone("America/Bogota");
  setSystemTime(new Date(NOW));
});
afterEach(() => setSystemTime());
afterAll(() => {
  setLocale("es");
  setTimeZone(zone);
});

const match = (id: number, over: Partial<MatchSummary> = {}): MatchSummary => ({
  ...phaseCtx("scheduled").match,
  id,
  kickoff_at: FAR,
  ...over,
});
const words = (html: string) =>
  html
    .replace(/<svg.*?<\/svg>/gs, "")
    .replace(/<[^>]*>/g, "\u0001")
    .split("\u0001")
    .map((s) => s.trim())
    .filter(Boolean);

describe("a line that says when a team plays", () => {
  test("the hour up to a week ahead; further, the day alone", () => {
    expect(formatKickoff("2027-01-04T17:00:00Z")).toEndWith(" 12:00");
    expect(formatKickoff("2027-01-04T17:01:00Z")).toMatch(/^lun\D+4 ene$/);
    expect(formatKickoff(FAR)).toMatch(/^sáb\D+23 ene$/);
    // what was played keeps its hour, however long ago
    expect(formatKickoff("2026-10-03T18:00:00Z")).toEndWith(" 13:00");
  });

  test("until when a pool takes its scores", () => {
    expect(whenCloses(FAR)).toMatch(/^el sáb\D+23 ene$/);
    setLocale("en");
    expect(whenCloses(FAR)).toMatch(/^on Sat\D+23 Jan$/);
  });

  test("the next match of who follows a team that does not play these days", async () => {
    const side = (name: string) => ({ id: 1, name, logo_url: null });
    const n = {
      followed: { kind: "team", name: "Nacional" },
      fixture_id: 9,
      kickoff_at: FAR,
      competition: { id: 1, name: "Primera A", country: "Colombia", logo_url: null },
      home: side("Nacional"),
      away: side("Junior"),
    } as unknown as NextFixture;
    const said = async (at: string) =>
      words(await renderPage(<NextRow n={{ ...n, kickoff_at: at }} />)).join(" ");
    expect(await said(FAR)).not.toContain(":");
    expect(await said("2027-01-02T21:00:00Z")).toContain("· 16:00");
  });
});

describe("a match whose hour its league has not said", () => {
  test("its row, and the page's header without a bell", async () => {
    const row = (hour_unsaid: boolean) =>
      renderPage(
        <MatchRow
          item={{ group: "scheduled", live: null, match: match(7, { hour_unsaid }) } as MatchItem}
        />,
      ).then(words);
    expect(await row(true)).toContain("Por confirmar");
    expect((await row(true)).join(" ")).not.toContain("16:00");
    expect(await row(false)).toContain("16:00");

    const header = (hour_unsaid: boolean) => {
      const ctx = phaseCtx("scheduled");
      return renderPage(
        <MatchHeader ctx={{ ...ctx, match: match(7, { hour_unsaid }) } as MatchCtx} />,
      ).then(words);
    };
    expect(await header(true)).toContain("Hora por confirmar");
    expect((await header(true)).join(" ")).not.toContain("16:00");
    expect(await header(false)).toContain("16:00");
    expect(await header(false)).not.toContain("Hora por confirmar");
  });

  test("a team's next match and the ones after it", async () => {
    const detail = {
      team: { id: 5, provider_team_id: 5, name: "Nacional", country: "Colombia", logo_url: null },
      venue: null,
      record: { status: "empty", data: null, reason: null },
      recent: [],
      upcoming: [
        match(3, { hour_unsaid: true }),
        match(4, { kickoff_at: "2027-01-30T21:00:00Z", hour_unsaid: true }),
        match(5, { kickoff_at: "2027-02-06T22:30:00Z", hour_unsaid: false }),
      ],
    } as unknown as TeamDetail;
    const html = await renderPage(<TeamPage teamId="5" />, (c) => {
      c.setQueryData(["auth", "me"], { id: 1, role: "USER", profiles: true });
      c.setQueryData(["v1", "team", "5"], { status: "ok", data: detail });
    });
    const card = /data-testid="profile-next-card".*?data-testid="profile-next-in"/s.exec(html)?.[0];
    expect(words(card ?? "")).toContain("Hora por confirmar");
    expect(words(html).join(" ")).not.toContain("16:00");
    expect(words(html)).toContain("Por confirmar");
    expect(words(html)).toContain("17:30");
  });
});

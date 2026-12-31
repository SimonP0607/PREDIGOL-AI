/// <reference types="bun" />
/** UX-608: while a club plays, its page says so over its next match. */
import { describe, expect, test } from "bun:test";
import { setLocale } from "@/lib/i18n";
import type { MatchSummary, TeamDetail } from "@/lib/api/v1/types";
import { renderPage } from "@/product/match/phaseFixtures";
import { mayBePlaying } from "./playing";
import { TeamPage } from "./TeamPage";

setLocale("es");

const ago = (minutes: number) => new Date(Date.now() - minutes * 60_000).toISOString();

const match = (over: Partial<MatchSummary>) =>
  ({
    id: 70,
    kickoff_at: ago(40),
    status_short: "NS",
    status_group: "scheduled",
    phase: "awaiting",
    awaiting_result: true,
    round: "Apertura - Final",
    round_name: null,
    competition: { id: 9, name: "Liga Andina", country: "Colombia" },
    home: { id: 5, name: "Cordillera", logo_url: null },
    away: { id: 6, name: "Puerto Viejo", logo_url: null },
    score: null,
    ...over,
  }) as unknown as MatchSummary;

const seen = (status: string, elapsed: number | null) => ({
  observed_at: ago(0.2),
  source: "odds_feed",
  status,
  elapsed,
  extra: null,
  goals_home: 1,
  goals_away: 0,
});

const page = (recent: MatchSummary[], states: unknown[] | null) =>
  renderPage(<TeamPage teamId="5" />, (c) => {
    c.setQueryData(["auth", "me"], { id: 1, role: "USER", profiles: true });
    c.setQueryData(["v1", "team", "5"], {
      status: "ok",
      data: {
        team: { id: 5, provider_team_id: 5, name: "Cordillera", country: "Colombia" },
        venue: null,
        record: { status: "empty", data: null, reason: null },
        recent,
        upcoming: [match({ id: 71, kickoff_at: ago(-5000), phase: "scheduled" })],
      } as unknown as TeamDetail,
    });
    if (states)
      c.setQueryData(["v1", "center", "70"], {
        status: "ok",
        data: { status_group: "scheduled", live_states: { status: "ok", data: states } },
      });
  });

describe("the match a club is playing", () => {
  test("may be the one that kicked off up to three and a half hours ago, while nothing says it is over", () => {
    expect(mayBePlaying([match({})])?.id).toBe(70);
    expect(mayBePlaying([match({ phase: "live" })])?.id).toBe(70);
    expect(
      mayBePlaying([match({ phase: "finished" }), match({ kickoff_at: ago(3000) })]),
    ).toBeNull();
    expect(mayBePlaying([match({ kickoff_at: ago(-10), phase: "scheduled" })])).toBeNull();
    expect(mayBePlaying([match({ phase: "postponed" })])).toBeNull();
    expect(mayBePlaying([])).toBeNull();
  });

  test("goes over the next one, with its score and its minute", async () => {
    const html = await page([match({})], [seen("First Half", 40)]);
    const block = html.slice(html.indexOf('data-testid="profile-playing-block"'));
    expect(block).toContain("En vivo");
    expect(block).toContain("Marcador: Cordillera 1, Puerto Viejo 0");
    expect(block).toContain("40&#x27;");
    expect(block).toContain('href="/matches/70"');
    expect(html.indexOf("profile-playing-block")).toBeLessThan(html.indexOf("profile-next-card"));
  });

  test("a match its record says is being played is told before its minute is known", async () => {
    const html = await page([match({ phase: "live", status_short: "1H" })], null);
    expect(html).toContain('data-testid="profile-playing"');
    expect(html).not.toContain("Marcador:");
  });

  test("nothing is said of one that has not been seen, or that has ended", async () => {
    expect(await page([match({})], null)).not.toContain("profile-playing");
    expect(await page([match({})], [seen("Match Finished", 90)])).not.toContain("profile-playing");
    expect(await page([match({ phase: "finished" })], [seen("Second Half", 80)])).not.toContain(
      "profile-playing",
    );
  });
});

/// <reference types="bun" />
/** UX-608: while a club plays, its page says so over its next match. */
import { describe, expect, test } from "bun:test";
import { setLocale } from "@/lib/i18n";
import type { MatchSummary, TeamDetail } from "@/lib/api/v1/types";
import type { PlayerDetail } from "@/lib/api/v1/types_center";
import { renderPage } from "@/product/match/phaseFixtures";
import { mayBePlaying } from "./playing";
import { PlayerNextMatch } from "./PlayerNextMatch";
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

const page = (
  recent: MatchSummary[],
  states: unknown[] | null,
  upcoming = [match({ id: 71, kickoff_at: ago(-5000), phase: "scheduled" })],
  tab = "summary",
) =>
  renderPage(
    <TeamPage teamId="5" />,
    (c) => {
      c.setQueryData(["auth", "me"], { id: 1, role: "USER", profiles: true });
      c.setQueryData(["v1", "team", "5"], {
        status: "ok",
        data: {
          team: { id: 5, provider_team_id: 5, name: "Cordillera", country: "Colombia" },
          venue: null,
          record: { status: "empty", data: null, reason: null },
          recent,
          upcoming,
        } as unknown as TeamDetail,
      });
      if (states)
        c.setQueryData(["v1", "center", "70"], {
          status: "ok",
          data: { status_group: "scheduled", live_states: { status: "ok", data: states } },
        });
    },
    `/?tab=${tab}`,
  );

/** The club's own goals in bold, at home. */
const OWN = (own: string, rival: string) =>
  `<b class="font-bold">${own}</b>–<span class="font-medium">${rival}</span>`;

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

  test("a page opened before kick-off, with it still among the ones to come, does not say it twice", async () => {
    const html = await page(
      [],
      [seen("First Half", 40)],
      [match({}), match({ id: 71, kickoff_at: ago(-5000), phase: "scheduled" })],
    );
    expect(html).toContain('data-testid="profile-playing"');
    const next = html.slice(html.indexOf('data-testid="profile-next-card"'));
    expect(next).toContain('href="/matches/71');
    expect(next).not.toContain('href="/matches/70');
  });

  test("in its list of matches, that line says the minute and the score as it goes", async () => {
    const html = await page([match({})], [seen("First Half", 40)], undefined, "matches");
    const line = html.slice(html.indexOf('href="/matches/70"'));
    expect(line.slice(0, line.indexOf("</a>"))).toContain("40&#x27;");
    expect(line.slice(0, line.indexOf("</a>"))).toContain(OWN("1", "0"));
    // nobody has won it yet
    expect(line.slice(0, line.indexOf("</a>"))).not.toContain("Victoria");
    const next = html.slice(html.indexOf('href="/matches/71"'));
    expect(next.slice(0, next.indexOf("</a>"))).not.toContain("40&#x27;");
  });

  test("what is over says how it ended, and its score as it was played: the side of the ground first (UX-642)", async () => {
    const over = { phase: "finished", status_short: "FT", status_group: "finished" };
    const html = await page(
      [
        match({ ...over, kickoff_at: ago(3000), score: { home: 2, away: 0 } } as never),
        match({
          ...over,
          id: 69,
          kickoff_at: ago(9000),
          home: { id: 6, name: "Puerto Viejo", logo_url: null },
          away: { id: 5, name: "Cordillera", logo_url: null },
          score: { home: 3, away: 0 },
        } as never),
      ],
      null,
      undefined,
      "matches",
    );
    const line = (id: number) => {
      const from = html.slice(html.indexOf(`href="/matches/${id}"`));
      return from.slice(0, from.indexOf("</a>"));
    };
    expect(line(70)).toContain(OWN("2", "0"));
    expect(line(70)).toContain("Victoria");
    // lost three nil there: «0–3» read as a win of theirs
    expect(line(69)).toContain('<span class="font-medium">3</span>–<b class="font-bold">0</b>');
    expect(line(69)).toContain("Derrota");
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

describe("a player whose team is playing", () => {
  const his = (recent: MatchSummary[], states: unknown[] | null, upcoming: MatchSummary[]) =>
    renderPage(
      <PlayerNextMatch
        playerId="9"
        d={{ player: { id: 9, team_id: 5 } } as unknown as PlayerDetail}
      />,
      (c) => {
        c.setQueryData(["v1", "team", "5"], { status: "ok", data: { recent, upcoming } });
        if (states)
          c.setQueryData(["v1", "center", "70"], {
            status: "ok",
            data: { status_group: "scheduled", live_states: { status: "ok", data: states } },
          });
      },
    );
  const next = match({ id: 71, kickoff_at: ago(-5000), phase: "scheduled" });

  test("his page says it over his next match, with the score and the way to it", async () => {
    const html = await his([match({})], [seen("First Half", 40)], [next]);
    const card = html.slice(html.indexOf('data-testid="player-playing"'));
    expect(card).toContain("En vivo");
    expect(card).toContain("Marcador: Cordillera 1, Puerto Viejo 0");
    expect(card).toContain("40&#x27;");
    expect(card).toContain('href="/matches/70"');
    expect(html.indexOf('"player-playing"')).toBeLessThan(html.indexOf('"player-next"'));
  });

  test("with no next match it goes alone, and without one in play there is only the next", async () => {
    const alone = await his([match({})], [seen("First Half", 40)], []);
    expect(alone).toContain('data-testid="player-playing"');
    expect(alone).not.toContain('data-testid="player-next"');
    const calm = await his([match({ phase: "finished" })], null, [next]);
    expect(calm).not.toContain("player-playing");
    expect(calm).toContain('data-testid="player-next"');
    expect(await his([], null, [])).not.toContain("player-");
  });
});

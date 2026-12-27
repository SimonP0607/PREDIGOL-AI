/** Each team of a table opens its page (UX-530): not where there are no pages, nor the page the reader is on. */
import { afterAll, beforeAll, describe, expect, test } from "bun:test";
import type { ReactNode } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import {
  createMemoryHistory,
  createRootRoute,
  createRouter,
  RouterProvider,
} from "@tanstack/react-router";
import type { TableRow } from "@/lib/api/v1/types_center";
import { AuthContextForTests } from "@/lib/auth/AuthProvider";
import { getLocale, setLocale } from "@/lib/i18n";
import { FullTable } from "./StandingsTable";
import { TableTeam } from "./TableTeam";

const before = getLocale();
beforeAll(() => setLocale("es"));
afterAll(() => setLocale(before));

async function html(node: ReactNode, profiles: boolean): Promise<string> {
  const router = createRouter({
    routeTree: createRootRoute({ component: () => node }),
    history: createMemoryHistory({ initialEntries: ["/competitions/1"] }),
  });
  await router.load();
  return renderToStaticMarkup(
    <AuthContextForTests.Provider value={{ user: { profiles } } as never}>
      <RouterProvider router={router} />
    </AuthContextForTests.Provider>,
  );
}

const row = (team_id: number, team: string, rank: number): TableRow => ({
  rank,
  team_id,
  team,
  played: 16,
  wins: 11,
  draws: 4,
  losses: 1,
  goals_for: 28,
  goals_against: 14,
  points: 40 - rank,
  form: null,
  group: null,
});
const ROWS = [row(4, "Arsenal", 1), row(9, "Manchester City", 2), row(18, "Coventry", 3)];
const links = (out: string) => [...out.matchAll(/href="(\/teams\/\d+)"/g)].map((m) => m[1]);

describe("the teams of a league table", () => {
  const table = <FullTable rows={ROWS} mine={new Set()} label="Premier League" opens />;

  test("each one opens its own page", async () => {
    const out = await html(table, true);
    expect(links(out)).toEqual(["/teams/4", "/teams/9", "/teams/18"]);
    for (const r of ROWS) expect(out).toContain(`>${r.team}</span>`);
  });

  test("while there are no pages of teams, only their names", async () => {
    const out = await html(table, false);
    expect(links(out)).toEqual([]);
    for (const r of ROWS) expect(out).toContain(`>${r.team}</span>`);
  });

  test("inside a match it is a table to read", async () => {
    const read = <FullTable rows={ROWS} mine={new Set([4, 18])} label="Premier League" />;
    expect(links(await html(read, true))).toEqual([]);
  });

  test("on a club's own page, its row does not open what is already open", async () => {
    const out = await html(
      <>
        {ROWS.map((r) => (
          <TableTeam
            key={r.team_id}
            id={r.team_id}
            here={r.team_id === 4}
            name={r.team}
            logo={null}
          />
        ))}
      </>,
      true,
    );
    expect(links(out)).toEqual(["/teams/9", "/teams/18"]);
    expect(out).toContain(">Arsenal</span>");
  });
});

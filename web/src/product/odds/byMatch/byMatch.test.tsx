/// <reference types="bun" />
/**
 * Cuotas «Por partido» (UX-141): three markets joined match by match from the explorer's own data, a table on a desk and a
 * card per match on a phone, value marked in words and edge, «Mi parlay» at the side, and the honest empty states.
 */
import { afterAll, beforeAll, describe, expect, setSystemTime, test } from "bun:test";
import type { ReactNode } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import {
  createMemoryHistory,
  createRootRoute,
  createRouter,
  RouterProvider,
} from "@tanstack/react-router";
import { setLocale } from "@/lib/i18n";
import { setTimeZone } from "@/lib/time";
import type { SlipLeg } from "@/product/records/model";
import { SlipContext, type SlipValue } from "@/product/records/slipContext";
import { FAKE_NOW, fakeExplorerData } from "../explorer/fake";
import type { ExplorerData } from "../explorer/model";
import { ByMatchView } from "./ByMatchView";
import {
  BY_MATCH_MARKETS,
  competitionChips,
  filterLines,
  groupLines,
  joinBoards,
  type MatchLine,
} from "./model";

setLocale("es");
beforeAll(() => {
  setTimeZone("UTC");
  setSystemTime(FAKE_NOW);
});
afterAll(() => setSystemTime());

function slip(legs: SlipLeg[] = []): SlipValue {
  return {
    legs,
    has: (key) => legs.some((l) => l.key === key),
    toggle: () => undefined,
    remove: () => undefined,
    clear: () => undefined,
    load: () => undefined,
    undo: null,
    restore: () => undefined,
    open: false,
    setOpen: () => undefined,
    panel: null,
    registerPanel: () => () => undefined,
  };
}

async function html(node: ReactNode): Promise<string> {
  const router = createRouter({
    routeTree: createRootRoute({
      component: () => <SlipContext.Provider value={slip()}>{node}</SlipContext.Provider>,
    }),
    history: createMemoryHistory({ initialEntries: ["/odds"] }),
  });
  await router.load();
  return renderToStaticMarkup(<RouterProvider router={router} />);
}

describe("the boards joined match by match", () => {
  test("each match gets one cell per market it has, in the sheet's column order", () => {
    const data = fakeExplorerData();
    const pages = Object.fromEntries(
      BY_MATCH_MARKETS.map((m) => [
        m.key,
        data.useBoard(
          {
            hours: 72,
            day: null,
            country: null,
            competition: null,
            market: m.key,
            period: "FT",
            line: m.line,
            q: "",
            bookmaker: null,
            min_books: null,
            odds_min: null,
            odds_max: null,
            fair_only: false,
            sort: "time",
          },
          { paused: false, enabled: true },
        ).data,
      ]),
    );
    const board = joinBoards(pages);
    expect(board.lines.length).toBeGreaterThan(0);
    const first = board.lines[0]!;
    const cell = first.cells["result.1x2"];
    expect(cell?.prices.map((p) => p?.selection ?? null)).toEqual(["Home", "Draw", "Away"]);
    // kick-off order
    const times = board.lines.map((l) => Date.parse(l.kickoff_at));
    expect([...times].sort((a, b) => a - b)).toEqual(times);
    // value first, and «Solo con valor» keeps only matches with a price above its fair one
    const valued = filterLines(board.lines, { competition: null, valueOnly: true, sort: "value" });
    expect(valued.every((l) => (l.edge ?? 0) > 0)).toBe(true);
    // one group per competition by time; one list by value
    expect(groupLines(board.lines, "time", board.competitions).length).toBeGreaterThan(0);
    expect(groupLines(valued, "value", board.competitions).length).toBeLessThanOrEqual(1);
  });

  test("UX-475: two «Championship» are two chips, each with its own competition; the busiest first, then by name", () => {
    const badge = (id: number, country: string) => ({
      id,
      name: "Championship",
      country,
      logo_url: null,
      flag_url: null,
    });
    const board = new Map([
      [40, badge(40, "England")],
      [179, badge(179, "Scotland")],
    ]);
    const line = (competition_id: number) => ({ competition_id }) as MatchLine;
    const chips = competitionChips([line(179), line(40), line(40), line(7)], board);
    expect(chips.map((c) => [c.id, c.competition?.country ?? null, c.count])).toEqual([
      [40, "England", 2],
      [7, null, 1],
      [179, "Scotland", 1],
    ]);
  });

  test("a match missing from a market simply has no cell there", () => {
    const board = joinBoards({});
    expect(board.lines).toEqual([]);
    expect(board.generatedAt).toBe(0);
  });
});

describe("the view", () => {
  test("a table on a desk and a card per match, both from the same prices, with the legend and Mi parlay", async () => {
    const page = await html(<ByMatchView data={fakeExplorerData()} guide={false} now={FAKE_NOW} />);
    expect(page).toContain('data-testid="by-match-table"');
    expect(page).toContain('data-testid="by-match-cards"');
    expect(page).toContain("Más 2,5");
    expect(page).toContain("AM sí");
    expect(page).toContain("Valor según PrediGol");
    expect(page).toContain('data-testid="slip-card"');
    expect(page).toContain('data-testid="by-match-price"');
  });

  test("the table's tiles centre the price and its bookmaker; «Ordenar» is written before the switch (sheet C06)", async () => {
    const page = await html(<ByMatchView data={fakeExplorerData()} guide={false} now={FAKE_NOW} />);
    const table = page.slice(
      page.indexOf('data-testid="by-match-table"'),
      page.indexOf('data-testid="by-match-cards"'),
    );
    expect(table).toContain("items-center px-1 text-center");
    expect(table).not.toContain("items-start px-2.5");
    expect(page).toContain("Ordenar");
  });

  test("UX-488: the list is drawn once, with its three markets: with only one of them it says it is loading", async () => {
    const all = fakeExplorerData();
    const two: ExplorerData = {
      ...all,
      useBoard: (q, live) => {
        const board = all.useBoard(q, live);
        return q.market === "goals.btts" ? { ...board, data: undefined, isPending: true } : board;
      },
    };
    const page = await html(<ByMatchView data={two} guide={false} now={FAKE_NOW} />);
    expect(page).toContain('aria-busy="true"');
    expect(page).not.toContain('data-testid="by-match-row"');
    expect(page).not.toContain('data-testid="by-match-card"');
    expect(await html(<ByMatchView data={all} guide={false} now={FAKE_NOW} />)).toContain(
      'data-testid="by-match-row"',
    );
  });

  test("lámina C01: «Filtros» beside the title and the state of the prices on its own line under 1024 px", async () => {
    const page = await html(<ByMatchView data={fakeExplorerData()} guide={false} now={FAKE_NOW} />);
    expect(page).toContain('data-testid="by-match-filters-open"');
    expect(page).toContain('data-testid="by-match-status-row"');
    // the competitions sit in the desk's row only from 1024 px; on a phone they are in the sheet
    expect(page).toMatch(/hidden min-w-0 flex-1 lg:block[\s\S]*?by-match-competition/);
  });

  test("nothing priced: an honest empty state, never invented rows", async () => {
    const page = await html(
      <ByMatchView data={fakeExplorerData({ boardError: "empty" })} guide={false} now={FAKE_NOW} />,
    );
    expect(page).not.toContain('data-testid="by-match-row"');
    // the subtitle never counts «0 casas»
    expect(page).not.toContain("entre 0 casas");
    expect(page).toContain("La mejor cuota de cada selección y su casa.");
  });

  test("with prices the subtitle counts the bookmakers and the order sits at the right of the count", async () => {
    const page = await html(<ByMatchView data={fakeExplorerData()} guide={false} now={FAKE_NOW} />);
    expect(page).toMatch(/La mejor cuota de cada selección, (entre \d+ casas|en 1 casa)\./);
    expect(page).toContain('class="ml-auto lg:hidden"');
  });

  test("the way to a match's prices is called what it shows, with one bookmaker too (WCAG 2.5.3, UX-484)", async () => {
    const data = fakeExplorerData();
    // the sample's matches, each with one bookmaker: «Ver mercados» instead of «Comparar casas»
    const oneBook: typeof data = {
      ...data,
      useBoard: (q, live) =>
        JSON.parse(JSON.stringify(data.useBoard(q, live)).replace(/"n_books":\d+/g, '"n_books":1')),
    };
    for (const [from, words] of [
      [data, "Comparar casas"],
      [oneBook, "Ver mercados"],
    ] as const) {
      const page = await html(<ByMatchView data={from} guide={false} now={FAKE_NOW} />);
      const ways = [
        ...page.matchAll(/data-testid="by-match-compare" aria-label="([^"]*)"[^>]*>([^<]+)</g),
      ];
      expect(ways.length).toBeGreaterThan(0);
      for (const [, name, shown] of ways) expect(name!.startsWith(shown!)).toBe(true);
      expect(ways.map((m) => m[2])).toContain(words);
    }
  });

  test("loading: skeletons, not an empty state", async () => {
    const page = await html(
      <ByMatchView data={fakeExplorerData({ pending: true })} guide={false} now={FAKE_NOW} />,
    );
    expect(page).not.toContain("Todavía no hay precios");
  });
});

describe("the day (AP-C01)", () => {
  test("the three boards ask for the chosen day and the tabs carry each day's matches", async () => {
    const data = fakeExplorerData({ byDay: true });
    const page = await html(
      <ByMatchView data={data} guide={false} now={FAKE_NOW} day="tomorrow" />,
    );
    expect(data.calls.board.map((q) => q.day)).toEqual(["tomorrow", "tomorrow", "tomorrow"]);
    expect(data.calls.families[0]).toMatchObject({ day: "tomorrow" });
    expect(page).toContain('data-testid="by-match-day"');
    for (const word of ["Hoy", "Mañana", "Pasado mañana", ", 2 partidos", ", 1 partido"]) {
      expect(page).toContain(word);
    }
    expect(page).toContain('data-fixture="7821"');
    expect(page).not.toContain('data-fixture="7819"');
    // each day's count leaves the narrowest phones - the three days with theirs went past the page (UX-484) -, never its name
    // for a screen reader
    const days = page.slice(page.indexOf('data-testid="by-match-day"'));
    expect(days.match(/numeric text-caption[^"]*max-\[355px\]:hidden/g)).toHaveLength(3);
  });

  test("without a day it opens on today", async () => {
    const data = fakeExplorerData({ byDay: true });
    const page = await html(<ByMatchView data={data} guide={false} now={FAKE_NOW} />);
    expect(data.calls.board.map((q) => q.day)).toEqual(["today", "today", "today"]);
    expect(page).toContain('data-fixture="7819"');
    expect(page).not.toContain('data-fixture="7821"');
  });
});

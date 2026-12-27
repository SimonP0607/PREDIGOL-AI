/// <reference types="bun" />
/**
 * The data of Cuotas on the API (plan Cuotas, UX-069; UX-514): what the page asks for becomes the API's parameters, with the empty ones
 * left out (one choice, one cache entry), and each hook reads the shared react-query cache with the envelopes opened - the board as its
 * pages, the movement only once a match opens it.
 */
import { describe, expect, test } from "bun:test";
import { renderToStaticMarkup } from "react-dom/server";
import { QueryClient, QueryClientProvider, type InfiniteData } from "@tanstack/react-query";
import { live } from "@/lib/api/v1/queries";
import type { Envelope } from "@/lib/api/v1/types";
import type { OddsBoardPage as ApiBoardPage } from "@/lib/api/v1/types_odds_explorer";
import { API_ODDS_DATA, boardParams, movementParams, REFRESH_MS } from "./apiData";
import { BOOKMAKERS, COMPETITIONS, fakeFamilies, fakeMovement, fakeRows, MARKETS } from "./fake";
import type { BoardQuery, FamiliesQuery, OddsBoardPage } from "./model";

function envelope<T>(data: T): Envelope<T> {
  return { status: "ok", data, reason: null, meta: {} } as unknown as Envelope<T>;
}

const FAMILIES: FamiliesQuery = { day: "today" };

const BOARD: BoardQuery = {
  day: "today",
  market: "result.1x2",
  period: "FT",
  line: "main",
  limit: 200,
};

function page(rows: OddsBoardPage["rows"], next: string | null): ApiBoardPage {
  return {
    market: MARKETS["result"]![0]!,
    period: "FT",
    rows,
    total: 5,
    next_cursor: next,
    competitions: COMPETITIONS,
    bookmakers: BOOKMAKERS,
    generated_at: "2026-11-08T11:59:00Z",
  } as ApiBoardPage;
}

describe("the API's parameters", () => {
  test("the board: a day, a market and its line, in the order of the leagues; a period the API knows", () => {
    expect(JSON.parse(JSON.stringify(boardParams(BOARD)))).toEqual({
      day: "today",
      market: "result.1x2",
      period: "FT",
      line: "main",
      sort: "competition",
      limit: 200,
    });
    expect(
      boardParams({ ...BOARD, day: "tomorrow", period: "1H", line: "-0.25", limit: 20 }),
    ).toMatchObject({ day: "tomorrow", period: "1H", line: "-0.25", limit: 20 });
    expect(boardParams({ ...BOARD, period: "3H" }).period).toBeUndefined();
  });

  test("the movement: without a line, the market's main one", () => {
    expect(movementParams({ market: "goals.total", period: "FT", line: null })).toEqual({
      market: "goals.total",
      period: "FT",
      line: undefined,
    });
    expect(movementParams({ market: "goals.total", period: "2H", line: "2.5" }).line).toBe("2.5");
  });

  test("an open page reads again every five minutes", () => {
    expect(REFRESH_MS).toBe(300_000);
  });
});

describe("the hooks read the shared cache", () => {
  function render(qc: QueryClient, Probe: () => React.ReactNode): unknown {
    const html = renderToStaticMarkup(
      <QueryClientProvider client={qc}>
        <Probe />
      </QueryClientProvider>,
    );
    return JSON.parse(html.replace(/^<pre>|<\/pre>$/g, "").replaceAll("&quot;", '"'));
  }

  test("families and the board's pages, the envelopes opened", () => {
    const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    qc.setQueryData(live.oddsFamilies(FAMILIES).queryKey, envelope(fakeFamilies()) as never);
    const rows = fakeRows("result.1x2", "FT", "main");
    const pages: InfiniteData<Envelope<ApiBoardPage>, string | undefined> = {
      pages: [envelope(page(rows.slice(0, 3), "c2")), envelope(page(rows.slice(3), "c3"))],
      pageParams: [undefined, "c2"],
    };
    qc.setQueryData(live.oddsBoardPages(boardParams(BOARD)).queryKey, pages as never);
    function Probe() {
      const f = API_ODDS_DATA.useFamilies(FAMILIES, { paused: false, enabled: true });
      const b = API_ODDS_DATA.useBoard(BOARD, { paused: false, enabled: true });
      return (
        <pre>
          {JSON.stringify({
            families: f.data?.families.map((x) => x.key),
            pending: f.isPending || b.isPending,
            pages: b.data?.length,
            rows: b.data?.flatMap((p) => p.rows).map((r) => r.fixture_id),
            more: b.hasNextPage,
            updated: b.updatedAt > 0,
          })}
        </pre>
      );
    }
    expect(render(qc, Probe)).toEqual({
      families: Object.keys(MARKETS),
      pending: false,
      pages: 2,
      rows: rows.map((r) => r.fixture_id),
      more: true,
      updated: true,
    });
  });

  test("a line's movement: nothing until a match opens it, then the cache", () => {
    const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } });
    const q = { market: "result.1x2", period: "FT", line: null };
    qc.setQueryData(
      live.oddsMovement(7820, movementParams(q)).queryKey,
      envelope(fakeMovement(7820, q)) as never,
    );
    function Probe() {
      const shut = API_ODDS_DATA.useMovement(7821, q, false);
      const open = API_ODDS_DATA.useMovement(7820, q, true);
      return (
        <pre>
          {JSON.stringify({
            shut: shut.data === undefined && !shut.isFetching,
            series: open.data?.series.length,
            source: open.data?.source,
          })}
        </pre>
      );
    }
    expect(render(qc, Probe)).toEqual({ shut: true, series: 3, source: "snapshots" });
  });
});

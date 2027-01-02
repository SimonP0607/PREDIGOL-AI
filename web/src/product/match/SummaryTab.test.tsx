/// <reference types="bun" />
/**
 * The Resumen in its three moments (UX-275; UX-505): before kick-off (the picks band under the header, lámina P13, then two columns: the
 * forecast and the chronicle, and beside them the best prices, «Antes del partido» and the news), in play and after the match (events on
 * the left and, under them, the picks or, in almost every match, the prices; figures and table on the right; how the two arrived below,
 * closed). The result is not told again in it.
 */
import { afterEach, beforeAll, describe, expect, test } from "bun:test";
import { readFileSync } from "node:fs";
import { live } from "@/lib/api/v1/queries";
import type { StartedPick } from "@/lib/api/v1/types_product";
import { setLocale } from "@/lib/i18n";
import type { MatchCtx } from "./context";
import { phaseCtx, renderPage } from "./phaseFixtures";
import { NewsPreview, PreMatchRow, SummaryTab } from "./SummaryTab";

setLocale("es");
afterEach(() => setLocale("es"));

const ctxOf = (phase: MatchCtx["phase"]) => phaseCtx(phase);
const render = renderPage;

const order = (html: string, ids: string[]) => ids.map((id) => html.indexOf(`data-testid="${id}"`));
/** The blocks of a page as a phone reads them, one under another. */
const phoneOrder = (html: string) =>
  [...html.matchAll(/data-block="(\w+)" class="[^"]*\border-(\d+)\b/g)]
    .sort((a, b) => Number(a[2]) - Number(b[2]))
    .map((m) => m[1]);

describe("before kick-off", () => {
  let html = "";
  beforeAll(async () => {
    html = await render(<SummaryTab ctx={ctxOf("scheduled")} />);
  });

  test("lámina P13: the picks are a band across the page above the two columns, not a block of the right column", () => {
    const [picks, columns] = order(html, ["summary-picks", "summary-columns"]);
    expect(picks).toBeGreaterThan(-1);
    expect(picks).toBeLessThan(columns!);
    expect(html).not.toContain('data-block="picks"');
  });

  test("left: the forecast and the chronicle; right: prices, what to know before it and the news - in the phone's order (UX-505)", () => {
    expect(phoneOrder(html)).toEqual([
      "forecast",
      "vote", // the reader's own (UX-527)
      "intelligence",
      "needs", // what each side needs of the other matches (UX-409): an empty cell, hidden, in almost every match
      "prices",
      "facts",
      "serves",
      "streaks", // what the two arrive repeating (UX-522)
      "news",
    ]);
    const main = html.slice(html.indexOf('class="contents'), html.indexOf("<aside"));
    for (const k of ["forecast", "vote", "intelligence", "needs"])
      expect(main).toContain(`data-block="${k}"`);
    const side = html.slice(html.indexOf("<aside"));
    for (const k of ["prices", "facts", "streaks", "news"])
      expect(side).toContain(`data-block="${k}"`);
  });

  test("two columns at a desk, one on a phone", () => {
    expect(html).toContain("lg:grid-cols-[minmax(0,1.6fr)_minmax(0,1fr)]");
  });

  test("what has its own tab is a line here, not a block: no head to head, calendar, absences, referee or table (UX-505)", () => {
    expect(html.match(/data-testid="summary-news-card"/g)).toHaveLength(1);
    expect(html.match(/data-testid="match-facts"/g)).toHaveLength(1);
    expect(html).toContain('data-testid="fact-h2h"');
    for (const id of ["calendar-block", "referee-block", "absence", "table-state", "match-deepen"])
      expect(html).not.toContain(`data-testid="${id}"`);
    expect(html).not.toContain("Profundizar");
  });
});

/** The blocks of each column at a desk, from top to bottom. */
function columns(html: string) {
  const [from, cut, to] = ['class="contents', "<aside", 'data-testid="summary-prematch"'].map((x) =>
    html.indexOf(x),
  );
  const blocks = (part: string) => [...part.matchAll(/data-block="(\w+)"/g)].map((m) => m[1]);
  return { main: blocks(html.slice(from, cut)), side: blocks(html.slice(cut, to)) };
}

describe("in play", () => {
  let html = "";
  beforeAll(async () => {
    html = await render(<SummaryTab ctx={ctxOf("live")} />);
  });

  test("events and, without picks, the prices under them; figures and table on the right; the pre-match context below", () => {
    expect(html).toContain('data-testid="summary-live-view"');
    // the events alone were a card over nothing beside the other three (UX-599)
    expect(columns(html)).toEqual({
      main: ["events", "odds", "vote", "picks"],
      side: ["stats", "table"],
    });
    expect(html.indexOf('data-testid="summary-prematch"')).toBeGreaterThan(html.indexOf("<aside"));
  });

  test("on a phone: the picks, what happened, its figures, the table and the prices (UX-505)", () => {
    // the vote last, and nothing of it for who did not vote (UX-527)
    expect(phoneOrder(html)).toEqual(["picks", "events", "stats", "table", "odds", "vote"]);
  });

  test("never the forecast block, the news or the line-ups, and no second table below", () => {
    expect(html).not.toContain('data-testid="summary-news-card"');
    expect(html).not.toContain('data-testid="match-facts"');
    const below = html.slice(html.indexOf('data-testid="summary-prematch"'));
    expect(below).not.toContain("Tabla de posiciones");
    expect(below).toContain("Cómo llegaban los dos equipos");
  });
});

describe("after the match", () => {
  let html = "";
  beforeAll(async () => {
    html = await render(<SummaryTab ctx={ctxOf("finished")} />);
  });

  test("the same frame, with the final figures and the reference odds", () => {
    expect(html).toContain('data-testid="summary-after"');
    // the vote is shorter now, and goes with the shorter column
    expect(columns(html)).toEqual({
      main: ["events", "odds", "picks"],
      side: ["stats", "table", "vote"],
    });
    expect(html).toContain("Estadísticas finales");
  });

  test("the result is not told again, and the post-mortem is not here", () => {
    expect(html).not.toContain('data-testid="match-result"');
    expect(html).not.toContain('data-testid="match-postmortems"');
    expect(html).not.toContain('data-testid="postmatch-columns"');
  });

  test("how the two arrived sits below, closed until it is asked for (UX-505)", () => {
    expect(html.indexOf('data-testid="summary-prematch"')).toBeGreaterThan(html.indexOf("<aside"));
    expect(html).toContain('data-testid="summary-prematch" data-open="false"');
    expect(html).not.toContain('data-testid="prematch-row"');
  });

  test("on a phone: the picks, how it went, its figures, the table and the prices (UX-505)", () => {
    // after the events, whether the vote was right (UX-527)
    expect(phoneOrder(html)).toEqual(["picks", "events", "vote", "stats", "table", "odds"]);
  });
});

describe("a match that had picks, at a desk (UX-588)", () => {
  const team = (id: number) => ({ id, name: `Equipo ${id}`, logo_url: null });
  /** The page once the panel's query answered with a pick taken before kick-off, of this match or of another. */
  const withPick = (phase: MatchCtx["phase"], other = false) => {
    const ctx = ctxOf(phase);
    const fixture = Number(ctx.fixtureId);
    const taken = {
      pick_id: 1,
      fixture_id: other ? fixture + 1 : fixture,
      kickoff_at: "2026-12-28T18:00:00Z",
      competition: { id: 1, name: "Liga", country: null, logo_url: null, flag_url: null },
      home: team(1),
      away: team(2),
      market_key: "BTTS",
      selection: "Yes",
      line: "0",
      status: "published",
      model: "m",
      created_at: "2026-12-28T12:00:00Z",
      taken_at: "2026-12-28T12:00:00Z",
      odds_taken: "1.80",
      bookmaker: "Casa",
      p_model: "0.58",
      p_market: "0.54",
      fair_odds: "1.72",
      edge: "0.04",
      ev: "0.05",
      evaluations: 1,
      phase: phase === "live" ? "live" : "finished",
      status_short: null,
      live_minute: null,
      live_extra: null,
      live_home: null,
      live_away: null,
      score_home: null,
      score_away: null,
      result_status: null,
      profit_units: null,
      settled_at: null,
      review_reason: null,
      near_close_odds: null,
      line_value: null,
    } satisfies StartedPick;
    return render(<SummaryTab ctx={ctx} />, (client) =>
      client.setQueryData(
        live.productPicks({ hours: 168, fixture_id: fixture }, undefined).queryKey,
        {
          data: { source: "live", top: [], picks: [], started: [taken] },
        },
      ),
    );
  };

  test("they go under the events, and the prices and the vote close the other column: neither ends long before", async () => {
    for (const phase of ["live", "finished"] as const) {
      const html = await withPick(phase);
      expect(html, phase).toContain('data-testid="prematch-picks"');
      expect(columns(html), phase).toEqual({
        main: ["events", "picks"],
        side: ["stats", "table", "odds", "vote"],
      });
    }
  });

  test("on a phone the order is the one of always", async () => {
    expect(phoneOrder(await withPick("live"))).toEqual([
      "picks",
      "events",
      "stats",
      "table",
      "odds",
      "vote",
    ]);
    expect(phoneOrder(await withPick("finished"))).toEqual([
      "picks",
      "events",
      "vote",
      "stats",
      "table",
      "odds",
    ]);
  });

  test("a pick of another match changes nothing here", async () => {
    expect(columns(await withPick("live", true)).main).toEqual(["events", "odds", "vote", "picks"]);
  });
});

describe("not played", () => {
  test("says what happened and keeps the context", async () => {
    for (const p of ["postponed", "cancelled", "abandoned", "not_played"] as const) {
      const html = await render(<SummaryTab ctx={ctxOf(p)} />);
      expect(html).toContain('data-testid="summary-prematch"');
      expect(html).not.toContain('data-testid="summary-live-view"');
    }
  });
});

describe("the context under the live and the final Resumen", () => {
  test("form and head to head side by side from 40 rem, one column under it - and no table", async () => {
    const html = await render(<PreMatchRow ctx={ctxOf("live")} />);
    expect(html).toContain("@[40rem]:grid-cols-2");
    expect(html).not.toMatch(/(?:^|\s)(?:sm|md|lg|xl):grid-cols/);
    expect(html).not.toContain("Tabla de posiciones");
  });
});

describe("the cards that open another tab", () => {
  test("news: named, with the way to the tab", async () => {
    const html = await render(<NewsPreview ctx={ctxOf("scheduled")} />);
    expect(html).toContain("Noticias del partido");
  });
  test("a section this match does not have is not offered, nor its line-up promised (UX-457)", async () => {
    const open = await render(<SummaryTab ctx={ctxOf("scheduled")} />);
    expect(open).toContain('data-testid="reading-see-all"');
    expect(open).toContain('data-testid="fact-lineups"');
    const tabs = ["summary", "stats", "news"] as const;
    const without = await render(<SummaryTab ctx={{ ...ctxOf("scheduled"), tabs }} />);
    expect(without).toContain('data-testid="intelligence-block"');
    expect(without).not.toContain('data-testid="reading-see-all"');
    expect(without).not.toContain('data-testid="fact-lineups"');
  });
});

describe("the source", () => {
  const source = readFileSync(new URL("./SummaryTab.tsx", import.meta.url), "utf8");
  test("the Resumen no longer draws the result card, the deepen fold or the analysed markets", () => {
    expect(source).not.toContain("ResultBlock");
    expect(source).not.toContain("DeepenSection");
    expect(source).not.toContain("AnalysisBlock");
  });
  test("picks keep the board's order: no re-ranking by odds in the frontend", () => {
    const picks = readFileSync(new URL("./PicksTab.tsx", import.meta.url), "utf8");
    expect(picks).not.toMatch(/\.sort\(/);
  });
});

describe("the table once the match has started (UX-275)", () => {
  const stateOf = (html: string) =>
    /data-testid="table-state"\s+data-state="(\w+)"/.exec(html)?.[1];

  test("live, the provider's table still from before the kick-off: provisional, never a projection", async () => {
    const html = await render(<SummaryTab ctx={phaseCtx("live", { tableCounts: false })} />);
    expect(stateOf(html)).toBe("provisionalLive");
  });

  test("live, a table that already counts the match: live", async () => {
    const html = await render(<SummaryTab ctx={phaseCtx("live", { tableCounts: true })} />);
    expect(stateOf(html)).toBe("live");
  });

  test("finished: final when it counts the match, provisional when it does not", async () => {
    expect(
      stateOf(await render(<SummaryTab ctx={phaseCtx("finished", { tableCounts: true })} />)),
    ).toBe("final");
    expect(stateOf(await render(<SummaryTab ctx={phaseCtx("finished")} />))).toBe(
      "provisionalAfter",
    );
  });

  test("both teams are in the table", async () => {
    const html = await render(<SummaryTab ctx={phaseCtx("live")} />);
    expect(html).toContain("Cordillera");
    expect(html).toContain("Altiplano");
  });
});

describe("the odds in each moment (UX-275)", () => {
  test("in play: suspended prices are named and locked, never offered", async () => {
    const html = await render(<SummaryTab ctx={phaseCtx("live", { suspended: true })} />);
    expect(html).toContain('data-state="suspended"');
    expect(html).toContain('aria-disabled="true"');
  });

  test("in play, of a match that has none: that there are none now, never that they only show while it is played (UX-646)", async () => {
    const ctx = phaseCtx("live");
    const none = {
      status: "empty",
      data: [],
      reason: "x",
      code: "live_odds_not_kept",
    } as unknown as NonNullable<typeof ctx.center.data>["live_odds"];
    const html = await render(
      <SummaryTab
        ctx={{
          ...ctx,
          center: {
            ...ctx.center,
            data: { ...(ctx.center.data as NonNullable<typeof ctx.center.data>), live_odds: none },
          },
        }}
      />,
    );
    expect(html).toContain("No hay cuotas en vivo para este partido ahora mismo.");
    expect(html).not.toContain("no se guardan después");
  });

  test("finished: the last pre-match odds as history, labelled and read-only, never as live prices", async () => {
    const html = await render(<SummaryTab ctx={phaseCtx("finished", { withQuotes: true })} />);
    expect(html).toContain('data-testid="historic-prices"');
    expect(html).toContain('data-readonly="true"');
    expect(html).toContain("Las cuotas antes del partido");
    expect(html).toContain("ya no se puede apostar a ellas");
    expect(html).not.toContain('data-testid="match-live-odds"');
  });

  test("finished without a capture: it says so instead of drawing prices", async () => {
    const html = await render(<SummaryTab ctx={phaseCtx("finished")} />);
    expect(html).not.toContain('data-testid="historic-prices"');
    expect(html).toContain("No quedó una cuota de referencia");
  });
});

describe("decisiones D1 y D2 del dueño (5-dic-2026)", () => {
  test("D1: before kick-off and once over, the Resumen shows the 1X2 alone and keeps the way to every market", async () => {
    for (const phase of ["scheduled", "finished"] as const) {
      const html = await render(
        <SummaryTab ctx={phaseCtx(phase, { withQuotes: true, withOtherMarkets: true })} />,
      );
      expect(html).toContain("Resultado final");
      expect(html).not.toContain("Más/Menos 2,5 goles");
      expect(html).not.toContain("Ambos marcan");
      expect(html).toContain("Todos los mercados");
    }
  });

  test("D2: the events are one list, with the kick-off and the final whistle as rows; once over, in the order they happened (UX-505)", async () => {
    const html = await render(<SummaryTab ctx={phaseCtx("finished")} />);
    expect(html).toContain("Cómo fue el partido");
    expect(html).toContain('data-testid="events-list"');
    const ft = html.indexOf("Final ·");
    const kickoff = html.indexOf('data-testid="events-kickoff"');
    expect(kickoff).toBeGreaterThan(-1);
    expect(ft).toBeGreaterThan(kickoff);
    expect(html).not.toContain("left-1/2 top-3 w-px");
  });
});

describe("the context below is what was known before the kick-off (UX-275)", () => {
  test("the meeting being played and the ones after it are not in the head to head", async () => {
    const html = await render(<PreMatchRow ctx={phaseCtx("finished")} />);
    // three meetings in the fixture: one before, this one, one after the kick-off -> «1 partido»
    expect(html).toContain(">1 partido<");
  });
});

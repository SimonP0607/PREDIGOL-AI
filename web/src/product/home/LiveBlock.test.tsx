/// <reference types="bun" />
/**
 * «En vivo ahora» (UX-506; plan de Inicio, 3.1b), rendered: what is in play in one list, the matches with a reason to look at them first and
 * each with its sentence; none of the ones «Tus partidos» shows; out of the page with nothing in play, and a failure never read as
 * that. From the mobile audit of October 2026: every team name whole, and the pill that /live shows.
 */
import { describe, expect, test } from "bun:test";
import type { ReactNode } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import {
  createMemoryHistory,
  createRootRoute,
  createRouter,
  RouterProvider,
} from "@tanstack/react-router";
import { setLocale } from "@/lib/i18n";
import { LiveApiError } from "@/lib/api/v1/client";
import type { LiveMatch } from "@/lib/api/v1/types_center";
import type { Home, HomeRelevant } from "@/lib/api/v1/types_product";
import { inPlayNow, LiveBlock, type HomeQuery } from "./LiveBlock";

setLocale("es");

const NONE: ReadonlySet<number> = new Set();

async function html(node: ReactNode): Promise<string> {
  const router = createRouter({
    routeTree: createRootRoute({ component: () => node }),
    history: createMemoryHistory({ initialEntries: ["/"] }),
  });
  await router.load();
  return renderToStaticMarkup(<RouterProvider router={router} />);
}

function text(markup: string): string {
  return markup
    .replace(/<[^>]+>/g, " ")
    .replace(/&#x27;/g, "'")
    .replace(/[\u00a0\u202f]/g, " ")
    .replace(/\s+/g, " ")
    .trim();
}

function m(fixture_id: number, over: Partial<LiveMatch> = {}): LiveMatch {
  return {
    fixture_id,
    kickoff_at: "2026-10-12T09:00:00Z",
    competition: "Major League Soccer",
    country: "USA",
    home: { id: 1, name: "New England Revolution", logo_url: null },
    away: { id: 2, name: "Borussia Mönchengladbach", logo_url: null },
    status: "2H",
    elapsed: 67,
    extra: null,
    goals_home: 0,
    goals_away: 1,
    state_at: "2026-10-12T10:20:00Z",
    state_source: "fixture_feed",
    state_age_seconds: 25,
    odds_feed_at: null,
    markets_offered: null,
    values_suspended: null,
    events: [],
    statistics: [],
    main_odds: [],
    data_status: "ok",
    ...over,
  };
}

const flagged = (id: number, reasons: HomeRelevant["reasons"] = []): HomeRelevant => ({
  match: m(id),
  reasons,
});

function home(live: LiveMatch[], relevant?: HomeRelevant[]): Home {
  const section = <T,>(data: T[]) => ({
    status: data.length ? ("ok" as const) : ("empty" as const),
    data,
    reason: data.length ? null : "no_live_matches",
  });
  return {
    source: "qualified",
    data_freshness: { live_at: null },
    live: section(live),
    ...(relevant ? { relevant: section(relevant) } : {}),
  };
}

function query(over: { data?: Home; isError?: boolean; error?: unknown }): HomeQuery {
  const { data, ...rest } = over;
  return {
    isPending: !data && !rest.isError,
    isError: false,
    error: null,
    data: data ? { status: "ok", data, reason: null, meta: {} } : undefined,
    refetch: () => Promise.resolve(),
    ...rest,
  } as unknown as HomeQuery;
}

const block = (data: Home, hide: ReadonlySet<number> = NONE) =>
  html(<LiveBlock query={query({ data })} hide={hide} />);

describe("inPlayNow: which matches, and in what order", () => {
  const ids = (rows: { match: LiveMatch }[]) => rows.map((x) => x.match.fixture_id);

  test("the ones with a reason first, then the others; both in the API's order", () => {
    const board = home([m(3), m(4)], [flagged(1), flagged(2)]);
    expect(ids(inPlayNow(board, NONE))).toEqual([1, 2, 3, 4]);
  });

  test("the ones «Tus partidos» shows are left out, wherever they come from", () => {
    const board = home([m(3), m(4)], [flagged(1), flagged(2)]);
    expect(ids(inPlayNow(board, new Set([2, 3])))).toEqual([1, 4]);
  });

  test("six at most; an API that does not send the reasons still has its matches", () => {
    const many = Array.from({ length: 9 }, (_, i) => m(i + 1));
    expect(ids(inPlayNow(home(many), NONE))).toEqual([1, 2, 3, 4, 5, 6]);
  });
});

describe("«En vivo ahora»", () => {
  test("one list with its way to the whole one; the sentence of why each is worth a look", async () => {
    const markup = await block(
      home(
        [m(12)],
        [
          flagged(11, [
            {
              code: "stakes",
              params: { team: "New England Revolution", pressure: "title", state: "behind" },
            },
            {
              code: "comeback",
              params: { team: "Borussia Mönchengladbach", down_by: 1, state: "level" },
            },
          ]),
        ],
      ),
    );
    const page = text(markup);
    expect(page.match(/En vivo ahora/g)).toHaveLength(1);
    expect(page).toContain("New England Revolution pelea el título y ahora pierde.");
    expect(page).toContain("Borussia Mönchengladbach iba perdiendo por 1 gol y ya empata.");
    expect(markup.match(/data-testid="reason-lines"/g)).toHaveLength(1);
    expect(markup).toContain('href="/matches/11"');
    expect(markup).toContain('href="/matches/12"');
    expect(markup).toContain('href="/live"');
  });

  test("with the concrete place (FBI_CONTEXT_PLACES on) each side says which one it fights for - never for relegation", async () => {
    const page = text(
      await block(
        home(
          [],
          [
            flagged(14, [
              {
                code: "stakes",
                params: { team: "Leverkusen", pressure: "europe", place: "ucl", state: "ahead" },
              },
              {
                code: "stakes",
                params: {
                  team: "Palace",
                  pressure: "relegation",
                  place: "relegation",
                  state: "level",
                },
              },
            ]),
          ],
        ),
      ),
    );
    expect(page).toContain("Leverkusen pelea por los puestos de Champions League y ahora gana.");
    expect(page).toContain("Palace pelea por no descender y ahora empata.");
    expect(page).not.toContain("puestos de descenso");
  });

  test("the reading of a match in play, in the page's language (UX-554)", async () => {
    const one = {
      ...flagged(7),
      analysis: "Antes del partido, PrediGol escribió: llega mejor.",
      analysis_en: "Before the match, PrediGol wrote: it comes in better form.",
    };
    const page = async () =>
      text(await html(<LiveBlock query={query({ data: home([], [one]) })} hide={NONE} />));
    expect(await page()).toContain("Antes del partido, PrediGol escribió: llega mejor.");
    setLocale("en");
    try {
      const en = await page();
      expect(en).toContain("Before the match, PrediGol wrote: it comes in better form.");
      expect(en).not.toContain("Antes del partido");
    } finally {
      setLocale("es");
    }
  });

  test("a reason the client cannot word leaves no line, never a wrong one", async () => {
    const markup = await block(home([], [flagged(12, [{ code: "tie", params: { home: "A" } }])]));
    expect(markup).toContain('data-fixture="12"');
    expect(markup).not.toContain("reason-lines");
  });

  test("nothing in play, or only the reader's: the block is out of the page", async () => {
    expect(await block(home([]))).toBe("");
    expect(await block(home([m(1)], [flagged(2)]), new Set([1, 2]))).toBe("");
  });

  test("a failure says so with its reference and a retry: it is not «nothing in play»", async () => {
    const error = new LiveApiError("down", 503, "unavailable", "req-9");
    const markup = await html(<LiveBlock query={query({ isError: true, error })} hide={NONE} />);
    expect(markup).toContain('data-testid="home-live"');
    expect(markup).toContain('role="alert"');
    expect(text(markup)).toContain("req-9");
  });

  test("while it loads, its outline and no text", async () => {
    const markup = await html(<LiveBlock query={query({})} hide={NONE} />);
    expect(markup).toContain('aria-busy="true"');
  });

  test("a phone keeps three and a button opens the rest", async () => {
    const markup = await block(home([1, 2, 3, 4, 5].map((id) => m(id))));
    expect(markup.match(/max-sm:hidden"><a/g)).toHaveLength(2);
    expect(text(markup)).toContain("Ver 2 más");
  });
});

describe("a match in play, on a row", () => {
  test("every team name whole: it wraps, it is never truncated", async () => {
    const out = await block(home([m(1)]));
    const names = [...out.matchAll(/<span[^>]*data-testid="team-name"[^>]*>([^<]+)</g)];
    expect(names.map((x) => x[1])).toEqual(["New England Revolution", "Borussia Mönchengladbach"]);
    for (const [tag] of names) {
      expect(tag).not.toContain("truncate");
      expect(tag).toContain("break-words");
    }
  });

  test("before kick-off it shows no score: the feed's 0-0 is not one", async () => {
    const out = await block(home([m(1, { status: "Not Started", elapsed: 0, goals_away: 0 })]));
    expect(text(out)).not.toMatch(/\b0\b/);
  });

  test("the state pill says what is happening, as on /live", async () => {
    const label = async (status: string, elapsed: number | null) =>
      text(await block(home([m(1, { status, elapsed })])));
    expect(await label("2H", 67)).toContain("67'");
    expect(await label("HT", 45)).toContain("Descanso");
    expect(await label("Halftime", 45)).toContain("Descanso");
    expect(await label("P", 120)).toContain("Penaltis");
    expect(await label("P", 120)).not.toContain("120'");
    expect(await label("BT", 90)).toContain("Pausa");
    expect(await label("SUSP", 61)).toContain("Suspendido");
  });

  test("the clock's cell grows with its pill: «Descanso» never sits over the crest", async () => {
    const markup = await block(home([m(13, { status: "HT", elapsed: 45 })]));
    // a fixed 3.5 rem cell clipped the pill over the crest; the clock sits beside the score and never shrinks
    expect(markup).toContain('class="shrink-0 pt-0.5" data-testid="live-clock"');
  });
});

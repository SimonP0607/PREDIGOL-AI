/// <reference types="bun" />
/**
 * What a part of a page has not been told yet - or could not ask - is never said as «there is none» (UX-443). With the server slow or
 * restarting, the match said «Todavía no hay noticias de este partido» and «Aún sin alineación oficial», Equipos «Todavía no sigues ningún
 * equipo», a league that it had no table, and a match that it had no odds, before anybody had answered.
 */
import { afterEach, describe, expect, test } from "bun:test";
import type { QueryClient } from "@tanstack/react-query";
import type { ReactNode } from "react";
import { LiveApiError } from "@/lib/api/v1/client";
import { live } from "@/lib/api/v1/queries";
import { setLocale } from "@/lib/i18n";
import { CompetitionPage } from "@/product/competitions/CompetitionPage";
import type { MatchCtx } from "@/product/match/context";
import { phaseCtx, renderPage } from "@/product/match/phaseFixtures";
import { MatchFacts } from "@/product/match/MatchFacts";
import { NewsPreview } from "@/product/match/SummaryTab";
import { MatchOddsPage } from "@/product/odds/match/MatchOddsPage";
import { TeamsPage } from "@/product/teams/TeamsPage";

setLocale("es");
afterEach(() => setLocale("es"));

const away = new LiveApiError("x", 502, "bad_gateway", null);
const ME = { id: 1, role: "USER", profiles: true, competition_page: true, availability: true };

/** The page of a reader when nothing has answered, or when every question failed (`failed` adds the ones worth naming). */
async function page(node: ReactNode, seed: (client: QueryClient) => void = () => undefined) {
  const html = await renderPage(node, (client) => {
    client.setDefaultOptions({
      queries: { ...client.getDefaultOptions().queries, retryOnMount: false },
    });
    client.setQueryData(["auth", "me"], ME);
    seed(client);
  });
  return html.replace(/<[^>]+>/g, " ").replace(/\s+/g, " ");
}

function fail(client: QueryClient, ...keys: ReadonlyArray<readonly unknown[]>) {
  for (const queryKey of keys) {
    const q = client.getQueryCache().build(client, { queryKey });
    q.setState({ ...q.state, status: "error", error: away, fetchStatus: "idle" });
  }
}

const RETRY = "No se pudo cargar esta información.";

describe("the match's summary", () => {
  const ctx = phaseCtx("scheduled");
  const center = (over: object) =>
    ({
      ...ctx,
      center: { ...ctx.center, data: null, loading: false, error: null, ...over },
    }) as MatchCtx;

  test("the news: a silhouette, then what happened, never «todavía no hay»", async () => {
    expect(await page(<NewsPreview ctx={ctx} />)).not.toContain("Todavía no hay noticias");
    const failed = await page(<NewsPreview ctx={ctx} />, (c) =>
      fail(c, live.matchNews(ctx.fixtureId).queryKey),
    );
    expect(failed).toContain(RETRY);
    expect(failed).not.toContain("Todavía no hay noticias");
    const none = await page(<NewsPreview ctx={ctx} />, (c) =>
      c.setQueryData(live.matchNews(ctx.fixtureId).queryKey, {
        status: "empty",
        data: null,
      } as never),
    );
    expect(none).toContain("Todavía no hay noticias de este partido.");
  });

  test("what to know before it - who is missing, head to head, the line-ups -: the same", async () => {
    const said = "Salen cerca de una hora antes del partido";
    expect(await page(<MatchFacts ctx={center({ loading: true })} />)).not.toContain(said);
    const failed = await page(<MatchFacts ctx={center({ error: away })} />);
    expect(failed).toContain(RETRY);
    expect(failed).not.toContain(said);
    expect(await page(<MatchFacts ctx={ctx} />)).toContain(said);
  });
});

describe("Equipos", () => {
  const none = "Todavía no sigues ningún equipo.";

  test("the teams followed are not «ninguno» until the answer says so", async () => {
    expect(await page(<TeamsPage />)).not.toContain(none);
    const failed = await page(<TeamsPage />, (c) =>
      fail(c, live.favorites.queryKey, live.competitions.queryKey),
    );
    expect(failed).not.toContain(none);
    // «Tus equipos» and «Todo el fútbol», each with its own way to ask again
    expect(failed.split(RETRY)).toHaveLength(3);
    const empty = await page(<TeamsPage />, (c) =>
      c.setQueryData(live.favorites.queryKey, {
        teams: [],
        leagues: [],
        suggested: false,
      } as never),
    );
    expect(empty).toContain(none);
  });
});

describe("a competition", () => {
  const detail = {
    status: "ok",
    data: { competition: { id: 16, name: "Primera A", country: "Colombia", type: "league" } },
  };

  test("a table that could not be read keeps its tab, and is not «no tiene tabla»", async () => {
    const html = await page(<CompetitionPage competitionId="16" />, (c) => {
      c.setQueryData(live.competition("16").queryKey, detail as never);
      fail(c, live.standings("16").queryKey);
    });
    expect(html).toContain("Tabla");
    expect(html).toContain(RETRY);
  });

  test("a competition with no table (404) has none to show", async () => {
    const html = await page(<CompetitionPage competitionId="16" />, (c) => {
      c.setQueryData(live.competition("16").queryKey, detail as never);
      const q = c.getQueryCache().build(c, { queryKey: live.standings("16").queryKey });
      q.setState({
        ...q.state,
        status: "error",
        error: new LiveApiError("x", 404, "not_found", null),
        fetchStatus: "idle",
      });
    });
    expect(html).not.toContain(RETRY);
  });
});

describe("a match's odds", () => {
  test("a match that could not be read says so, and does not wait for ever", async () => {
    const html = await page(<MatchOddsPage fixtureId={9002} />, (c) =>
      fail(c, live.matchView("9002").queryKey),
    );
    expect(html).toContain(RETRY);
    expect(html).not.toContain("no tiene cuotas");
  });
});

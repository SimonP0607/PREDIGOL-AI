/// <reference types="bun" />
/**
 * A row of the list (plan Partidos, P6; UX-508): the whole row is one link, to the match, and says nothing of who prices it. The filters
 * that are on, the row of chips and the competitions that open and close.
 */
import { afterAll, afterEach, describe, expect, setSystemTime, test } from "bun:test";
import type { ReactNode } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import {
  createMemoryHistory,
  createRootRoute,
  createRouter,
  RouterProvider,
} from "@tanstack/react-router";
import type { MatchSummary, RoundDecides } from "@/lib/api/v1/types";
import { setDisplay } from "@/lib/display";
import { setLocale } from "@/lib/i18n";
import { getTimeZone, setTimeZone } from "@/lib/time";
import { AppliedFilters, StatusChips } from "./Filters";
import { MatchRow } from "./MatchRow";
import type { MatchItem } from "./model";

afterAll(() => setLocale("es"));

async function html(node: ReactNode): Promise<string> {
  const router = createRouter({
    routeTree: createRootRoute({ component: () => node }),
    history: createMemoryHistory({ initialEntries: ["/matches"] }),
  });
  await router.load();
  return renderToStaticMarkup(<RouterProvider router={router} />);
}

/** As a reader's account with favourites on would get it (or another account): the star of a league asks who is there. */
async function signed(node: ReactNode, role: "USER" | "ADMIN" = "USER"): Promise<string> {
  const { renderPage } = await import("@/product/match/phaseFixtures");
  return renderPage(node, (client) => {
    client.setQueryData(["auth", "me"], { id: 1, role });
    client.setQueryData(["me", "favorites"], {
      leagues: [],
      teams: [],
      players: [],
      markets: [],
      suggested: true,
      personalization: true,
      max_leagues: 10,
      max_teams: 20,
      max_players: 20,
      max_markets: 5,
    });
  });
}

function item(bookmakers: number, group: MatchItem["group"] = "scheduled"): MatchItem {
  return {
    group,
    live: null,
    match: {
      id: 70,
      provider_fixture_id: 70,
      kickoff_at: "2026-11-07T18:00:00Z",
      status_short: group === "postponed" ? "PST" : "NS",
      status_group: group === "postponed" ? "postponed" : "scheduled",
      round: null,
      competition: {
        id: 140,
        name: "La Liga",
        country: "Spain",
        provider_league_id: 140,
        season: 2026,
        competition_type: "domestic_league",
        is_tracked: true,
        priority_group: 1,
      },
      home: { id: 1, name: "Real Betis", provider_team_id: 543 },
      away: { id: 2, name: "Sevilla", provider_team_id: 536 },
      score: null,
      odds: {
        snapshots: 3,
        bookmakers,
        markets: 5,
        first_captured_at: null,
        last_captured_at: null,
        near_close_snapshots: 0,
      },
      predictions: 0,
      awaiting_result: false,
    } as MatchSummary,
  };
}

describe("a row of the list", () => {
  test("one link, the whole row, to the match; how many houses price it is said in the match (UX-508)", async () => {
    setLocale("es");
    const out = await html(<MatchRow item={item(8)} />);
    const anchors = out.match(/<a\b[^>]*>[\s\S]*?<\/a>/g) ?? [];
    expect(anchors).toHaveLength(1);
    expect(anchors[0]).toContain('href="/matches/70"');
    expect(anchors[0]).toContain('data-testid="match-row"');
    expect(anchors[0]).toContain("Real Betis");
    expect(out).not.toMatch(/\d+ casas?/);
  });

  test("«en 25 min» under the hour of a match that starts within the hour, and not before nor after", async () => {
    setLocale("es");
    const kickoff = Date.parse("2026-11-07T18:00:00Z");
    const soon = async (minutes: number) => {
      setSystemTime(new Date(kickoff - minutes * 60_000));
      const out = await html(<MatchRow item={item(0)} />);
      return /data-testid="kickoff-soon"[^>]*>([^<]*)</.exec(out)?.[1] ?? null;
    };
    expect(await soon(25)).toBe("en 25 min");
    expect(await soon(60)).toBe("en 60 min");
    expect(await soon(61)).toBeNull();
    expect(await soon(0)).toBeNull();
    expect(await soon(-5)).toBeNull();
    setSystemTime();
  });

  test("with the 12-hour clock the half of the day goes under the hour, inside its column (UX-419)", async () => {
    setLocale("es");
    const zone = getTimeZone();
    setTimeZone("America/Bogota");
    const hours = async () => (await html(<MatchRow item={item(0)} />)).replace(/<!-- -->/g, "");
    expect(await hours()).toContain(">13:00</span>");
    setDisplay({ time_format: "12h" });
    try {
      expect(await hours()).toContain(
        '>1:00 <span class="block text-micro font-medium leading-tight">pm</span></span>',
      );
    } finally {
      setDisplay(null);
      setTimeZone(zone);
    }
  });

  test("a postponed match says so under its teams, inside the row's link", async () => {
    setLocale("es");
    const out = await html(<MatchRow item={item(0, "postponed")} />);
    const row = /<a\b[^>]*>[\s\S]*?<\/a>/.exec(out)?.[0] ?? "";
    expect(row).toMatch(/data-testid="match-state"[^>]*>Aplazado</);
    expect(row).toContain("line-through");
    expect(await html(<MatchRow item={item(0)} />)).not.toContain("match-state");
  });
});

describe("what the match is for, under its teams (UX-397, lámina P18)", () => {
  const of = (decides: RoundDecides | null, group: MatchItem["group"] = "scheduled"): MatchItem => {
    const it = item(6, group);
    return {
      ...it,
      match: {
        ...it.match,
        round_name: { es: "Final", en: "Final", decides_es: null, decides_en: null, decides },
      },
    };
  };
  const label = async (it: MatchItem): Promise<string | null> => {
    const out = await html(<MatchRow item={it} />);
    const tag = /<span data-testid="match-stake"[^>]*>([\s\S]*?)<\/span>/.exec(out)?.[1] ?? null;
    // its words, after the icon when it has one
    return tag === null ? null : tag.slice(tag.lastIndexOf(">") + 1);
  };

  test("the five of its rules, each in the owner's words", async () => {
    setLocale("es");
    expect(await label(of("title"))).toBe("Por el título");
    expect(await label(of("promotion"))).toBe("Por el ascenso");
    expect(await label(of("stay_up"))).toBe("Por la permanencia");
    expect(await label(of("place"))).toBe("Por una plaza");
    expect(await label(of("position"))).toBe("Por un puesto");
    setLocale("en");
    expect(await label(of("title"))).toBe("For the title");
    expect(await label(of("position"))).toBe("Placement tie");
    setLocale("es");
  });

  test("it stays on a match that is over, and inside the row's link, where a screen reader reads it", async () => {
    const out = await html(<MatchRow item={of("title", "finished")} />);
    const link = /<a\b[^>]*data-testid="match-row"[^>]*>[\s\S]*?<\/a>/.exec(out)?.[0] ?? "";
    expect(link).toContain("Por el título");
  });

  test("nothing for a round that only says who goes on, for one its rules do not say, nor for a match that is off", async () => {
    expect(await label(of("advance"))).toBeNull();
    expect(await label(of(null))).toBeNull();
    expect(await label(item(6))).toBeNull();
    expect(await label(of("title", "cancelled"))).toBeNull();
    expect(await label(of("title", "postponed"))).toBe("Por el título");
  });
});

describe("the name of a derby or a clásico, under its teams (UX-412)", () => {
  const derby = (group: MatchItem["group"] = "scheduled", over: Partial<MatchSummary> = {}) => {
    const it = item(6, group);
    const rivalry = { kind: "derby", es: "el derbi sevillano", en: "the Seville derby" } as const;
    return { ...it, match: { ...it.match, rivalry, ...over } };
  };
  const row = async (it: MatchItem): Promise<string> =>
    /<a\b[^>]*data-testid="match-row"[^>]*>[\s\S]*?<\/a>/.exec(
      await html(<MatchRow item={it} />),
    )?.[0] ?? "";
  const name = (link: string): string | null =>
    /data-testid="match-rivalry"[^>]*>([^<]*)</.exec(link)?.[1] ?? null;

  test("inside the row's link, before the match and once it is over", async () => {
    setLocale("es");
    expect(name(await row(derby()))).toBe("Derbi sevillano");
    expect(name(await row(derby("finished")))).toBe("Derbi sevillano");
    expect(name(await row(derby("postponed")))).toBe("Derbi sevillano");
    setLocale("en");
    expect(name(await row(derby()))).toBe("Seville derby");
    setLocale("es");
  });

  test("after what the match is for", async () => {
    const final = {
      es: "Final",
      en: "Final",
      decides_es: null,
      decides_en: null,
      decides: "title",
    } as const;
    const link = await row(derby("scheduled", { round_name: final }));
    expect(link.indexOf("Por el título")).toBeGreaterThan(0);
    expect(link.indexOf("Derbi sevillano")).toBeGreaterThan(link.indexOf("Por el título"));
  });

  test("nothing for an ordinary match, nor for one that is off", async () => {
    expect(name(await row(item(6)))).toBeNull();
    expect(name(await row(derby("scheduled", { rivalry: null })))).toBeNull();
    expect(name(await row(derby("cancelled")))).toBeNull();
  });
});

describe("the filters on", () => {
  test("a chip with «×» each, and «Limpiar»", () => {
    setLocale("es");
    const out = renderToStaticMarkup(
      <AppliedFilters
        filters={[
          { key: "country", label: "España", onRemove: () => {} },
          { key: "query", label: "«betis»", onRemove: () => {} },
        ]}
        onClear={() => {}}
      />,
    );
    expect(out).toContain('data-testid="applied-country"');
    expect(out).toContain('aria-label="Quitar filtro: España"');
    expect(out).toContain('data-testid="applied-query"');
    expect(out).toMatch(/data-testid="matches-clear"[^>]*>Limpiar</);
    // 44 px on a touch screen: the chips' and the button's reach
    expect(out.match(/tap-y/g)?.length).toBe(3);
  });

  test("nothing while none of the sheet's is on", () => {
    expect(renderToStaticMarkup(<AppliedFilters filters={[]} onClear={() => {}} />)).toBe("");
  });
});

// ── the list: the teams one above the other whatever the width (lámina P01, UX-263), what opens and what waits closed (UX-508) ──────
describe("a competition of the day", () => {
  const many = (n: number, league = 140) =>
    Array.from({ length: n }, (_, i) => {
      const it = item(3);
      const competition = {
        ...it.match.competition,
        id: league,
        provider_league_id: league,
        priority_group: 4,
      };
      return { ...it, match: { ...it.match, id: league * 1000 + i, competition } };
    });
  const group = (n: number, live = 0, league = 140) => {
    const items = many(n, league);
    return { id: league, competition: items[0]!.match.competition, items, live };
  };
  const drawn = async (
    g: ReturnType<typeof group>,
    props: { open?: boolean; limit?: number } = {},
  ): Promise<string> => {
    const { CompetitionSection } = await import("./CompetitionSection");
    return signed(
      <CompetitionSection
        group={g}
        open={props.open ?? true}
        onToggle={() => {}}
        limit={props.limit}
      />,
    );
  };
  const rows = (out: string) => out.match(/data-testid="match-row"/g)?.length ?? 0;

  test("the row stacks its teams at any width: no one-line layout from 30 rem", async () => {
    const out = await html(<MatchRow item={item(3)} />);
    expect(out).toContain("Real Betis");
    expect(out).toContain("Sevilla");
    expect(out).not.toContain("@min-[30rem]:grid-cols");
  });

  test("closed, one line: its name, how many matches it has and, in play, how many", async () => {
    setLocale("es");
    const closed = await drawn(group(12), { open: false });
    expect(rows(closed)).toBe(0);
    expect(closed).toContain("La Liga");
    expect(closed).toContain("12 partidos");
    expect(closed).toMatch(/aria-expanded="false" aria-controls="competition-140-matches"/);
    const playing = await drawn(group(12, 3), { open: false });
    expect(playing).toContain("3 en vivo");
    // on a phone the header says what is in play; the whole number stays for a screen reader
    expect(playing).toMatch(/class="[^"]*max-sm:sr-only[^"]*">12 partidos</);
    expect(closed).not.toContain("max-sm:sr-only");
  });

  test("longer than its limit, the first matches and «Ver los N partidos»; one more than the limit, all of them", async () => {
    setLocale("es");
    const cut = await drawn(group(8), { limit: 6 });
    expect(rows(cut)).toBe(6);
    expect(cut).toContain("Ver los 8 partidos");
    expect(rows(await drawn(group(7), { limit: 6 }))).toBe(7);
    const all = await drawn(group(12));
    expect(rows(all)).toBe(12);
    expect(all).not.toContain("competition-more");
  });

  test("the star is a button beside the header's own, never inside it, and only for a reader with favourites on", async () => {
    setLocale("es");
    const out = await drawn(group(2));
    expect(out.replace(/<button\b[\s\S]*?<\/button>/g, "")).not.toContain("league-star");
    const buttons = out.match(/<button\b[\s\S]*?<\/button>/g) ?? [];
    expect(buttons).toHaveLength(2);
    expect(buttons[1]).toContain('aria-label="Seguir La Liga"');
    const { CompetitionSection } = await import("./CompetitionSection");
    const admin = await signed(
      <CompetitionSection group={group(2)} open onToggle={() => {}} />,
      "ADMIN",
    );
    expect(admin).not.toContain("league-star");
  });

  test("UX-489: every competition of the day is in the page, and only what is near the screen is drawn", async () => {
    const { DayList } = await import("./DayList");
    const groups = Array.from({ length: 40 }, (_, k) => group(1, 0, 500 + k));
    const view = { groups, follow: null, places: new Map(), whole: false, key: "hoy" };
    const folds = new Map([[503, false]]);
    const out = await signed(<DayList view={view} folds={folds} onToggle={() => {}} />);
    expect(out.match(/data-testid="competition-group"/g)).toHaveLength(40);
    expect(rows(out)).toBe(39); // one is closed
    expect(out.match(/\[content-visibility:auto\]/g)).toHaveLength(40);
    expect(out).toContain('style="--size:112px"');
    expect(out).toContain('style="--size:45px"');
    // while another list is being prepared this one dims, and says nothing else
    expect(out).not.toContain("opacity-60 delay-150");
    expect(
      await signed(<DayList view={view} folds={new Map()} onToggle={() => {}} behind />),
    ).toContain("opacity-60 delay-150");
  });

  test("the whole day: the big ones open, the rest closed and joined in one card; what the reader opens is shown whole", async () => {
    const { DayList } = await import("./DayList");
    const groups = [group(9, 0, 39), group(12, 0, 601), group(12, 0, 602), group(12, 0, 603)];
    const view = { groups, follow: null, places: new Map(), whole: true, key: "hoy" };
    const section = (out: string, id: number) =>
      out.match(new RegExp(`<section[^>]*data-competition="${id}"[^>]*>`))?.[0] ?? "";
    const out = await signed(<DayList view={view} folds={new Map()} onToggle={() => {}} />);
    // nine of the Premier League and, short of ten, the next one's first six
    expect(rows(out)).toBe(9 + 6);
    expect(section(out, 39)).toContain('data-open="true"');
    expect(section(out, 601)).toContain('data-open="true"');
    expect(section(out, 602)).toContain('data-open="false"');
    expect(section(out, 602)).toContain("rounded-b-none");
    expect(section(out, 603)).toContain("rounded-t-none border-t-0");
    const opened = await signed(
      <DayList
        view={view}
        folds={
          new Map([
            [39, false],
            [603, true],
          ])
        }
        onToggle={() => {}}
      />,
    );
    expect(section(opened, 39)).toContain('data-open="false"');
    expect(rows(opened)).toBe(6 + 12);
    expect(section(opened, 602)).not.toContain("rounded-b-none");
  });
});

describe("the row of chips (UX-508)", () => {
  afterEach(() => setLocale("es"));
  const chips = (
    over: Partial<Parameters<typeof StatusChips>[0]> & {
      live?: number;
      upcoming?: number;
      finished?: number;
    } = {},
  ): string[] => {
    const { live = 0, upcoming = 0, finished = 0, ...props } = over;
    const out = renderToStaticMarkup(
      <StatusChips
        status="all"
        counts={{ all: live + upcoming + finished, live, upcoming, finished }}
        total={live + upcoming + finished}
        mine={null}
        scope="all"
        houses={null}
        onlyHouses={false}
        picks={0}
        onlyPick={false}
        expected
        onAll={() => {}}
        onMine={() => {}}
        onHouses={() => {}}
        onStatus={() => {}}
        onPick={() => {}}
        {...props}
      />,
    );
    return [
      ...out.matchAll(/<button[^>]*aria-pressed="(true|false)"[^>]*>([\s\S]*?)<\/button>/g),
    ].map(
      (m) =>
        `${(m[2] ?? "")
          .replace(/<svg[\s\S]*?<\/svg>/g, "")
          .replace(/<[^>]*>/g, " ")
          .replace(/\s+/g, " ")
          .trim()}${m[1] === "true" ? " *" : ""}`,
    );
  };

  test("UX-568: the reader's houses second, with the matches they have; none on a day they have nothing", () => {
    const day = { upcoming: 7, finished: 26 };
    expect(chips({ ...day, houses: 5, mine: 2 }).slice(0, 3)).toEqual([
      "Todos 33 *",
      "En mis casas 5",
      "Mis favoritos 2",
    ]);
    expect(chips({ ...day, houses: 0 })).toEqual(chips(day));
    // on, it takes the mark from «Todos» and stays, to be taken off, even with nothing
    expect(chips({ ...day, houses: 5, onlyHouses: true }).slice(0, 2)).toEqual([
      "Todos 33",
      "En mis casas 5 *",
    ]);
    expect(chips({ ...day, houses: 0, onlyHouses: true })[1]).toBe("En mis casas 0 *");
    // while the day is read, its place without a number
    expect(chips({ counts: null, houses: 0 })[1]).toBe("En mis casas");
  });

  test("only what has something that day", () => {
    expect(chips({ live: 4, upcoming: 7, finished: 26 })).toEqual([
      "Todos 37 *",
      "En vivo 4",
      "Próximos 7",
      "Terminados 26",
    ]);
    expect(chips({ upcoming: 7, finished: 26 })).toEqual([
      "Todos 33 *",
      "Próximos 7",
      "Terminados 26",
    ]);
  });

  test("a day with nothing to tell apart has no row: tomorrow, or a day that is over", () => {
    expect(chips({ upcoming: 137 })).toEqual([]);
    expect(chips({ finished: 137 })).toEqual([]);
    // what is in play is always worth its chip
    expect(chips({ live: 3 })).toEqual(["Todos 3 *", "En vivo 3"]);
  });

  test("the reader's own and the picks are chips too, and what is on says so", () => {
    expect(chips({ upcoming: 137, mine: 7, picks: 2 })).toEqual([
      "Todos 137 *",
      "Mis favoritos 7",
      "Con pick 2",
    ]);
    expect(chips({ live: 4, upcoming: 9, mine: 7, scope: "mine", status: "live" })).toEqual([
      "Todos 13",
      "Mis favoritos 7 *",
      "En vivo 4 *",
      "Próximos 9",
    ]);
    // the one that is on stays though nothing is left in it: it has to be possible to take it off
    expect(chips({ upcoming: 9, status: "live" })).toEqual(["Todos 9", "En vivo 0 *"]);
  });

  test("while the day is read, today's row is there without numbers; another day's, only for a reader with favourites", () => {
    expect(chips({ counts: null })).toEqual(["Todos *", "En vivo", "Próximos", "Terminados"]);
    expect(chips({ counts: null, expected: false })).toEqual([]);
  });

  test("in English", () => {
    setLocale("en");
    expect(chips({ live: 1, finished: 2, mine: 3 })).toEqual([
      "All 3 *",
      "My favourites 3",
      "Live 1",
      "Finished 2",
    ]);
  });
});

/// <reference types="bun" />
/**
 * A row of the list (plan Partidos, P6): the whole row opens the match, and «N casas» is a link of its own to the
 * match's Mercados - beside the row's link, never inside it (valid HTML) -, with its words written, not only in a
 * hover text. The applied filters and the empty states' buttons reach 44 px.
 */
import { afterAll, describe, expect, test } from "bun:test";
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
import { AppliedFilters } from "./Filters";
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
  test("«N casas» opens Mercados, beside the row's link: no link inside a link", async () => {
    setLocale("es");
    const out = await html(<MatchRow item={item(8)} />);
    const anchors = out.match(/<a\b[^>]*>[\s\S]*?<\/a>/g) ?? [];
    expect(anchors).toHaveLength(2);
    for (const a of anchors) expect(a.slice(2)).not.toContain("<a ");
    const [row, chip] = anchors as [string, string];
    expect(row).toContain('href="/matches/70"');
    expect(row).toContain('data-testid="match-row"');
    expect(row).toContain("Real Betis");
    expect(chip).toContain('href="/matches/70#markets"');
    expect(chip).toContain('data-testid="match-odds"');
    // its words in the page, the screen reader told what it counts and where it goes
    expect(chip).toContain("8 casas");
    expect(chip).toContain("Cuotas de 8 casas de apuestas");
    expect(chip).toContain("Ver sus cuotas en Mercados");
    expect(chip).toContain("tap ");
  });

  test("the houses that price it now, as its page says them; the captured ones while nothing else is held (UX-502)", async () => {
    setLocale("es");
    const says = async (captured: number, now: number | null) => {
      const it = item(captured);
      it.match.odds.books_now = now;
      return (await html(<MatchRow item={it} />)).match(/\d+ casas?(?=<)/)?.[0] ?? null;
    };
    expect(await says(4, 8)).toBe("8 casas");
    expect(await says(0, 5)).toBe("5 casas");
    expect(await says(6, null)).toBe("6 casas");
    expect(await says(0, null)).toBeNull();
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

  test("no chip without bookmakers; a postponed match still says so inside the row's link", async () => {
    setLocale("es");
    const out = await html(<MatchRow item={item(0, "postponed")} />);
    expect(out.match(/<a\b/g)).toHaveLength(1);
    expect(out).not.toContain("match-odds");
    const row = /<a\b[^>]*>[\s\S]*?<\/a>/.exec(out)?.[0] ?? "";
    expect(row).toMatch(/sr-only">Aplazado</);
  });

  test("AP-P02: the side column keeps its width with or without bookmakers: the score is in the same place", async () => {
    const withBooks = await html(<MatchRow item={item(7)} />);
    const without = await html(<MatchRow item={item(0)} />);
    for (const out of [withBooks, without]) {
      // a fixed width beside the teams (its empty state included); hidden only where it would be an empty line of its own
      expect(out).toContain("@min-[21rem]:w-[4.5rem]");
      expect(out).toContain("sm:@min-[21rem]:w-28");
      expect(out).toContain("@max-[21rem]:empty:hidden");
      expect(out).not.toMatch(/(?:^|\s|")empty:hidden/);
      expect(out).not.toContain("@min-[21rem]:max-w-[4.5rem]");
    }
  });

  test("in English too", async () => {
    setLocale("en");
    const out = await html(<MatchRow item={item(1)} />);
    expect(out).toContain("1 book");
    expect(out).toContain("See its odds in Markets");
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
        showClear
      />,
    );
    expect(out).toContain('data-testid="applied-country"');
    expect(out).toContain('aria-label="Quitar filtro: España"');
    expect(out).toContain('data-testid="applied-query"');
    expect(out).toMatch(/data-testid="matches-clear"[^>]*>Limpiar</);
    // 44 px on a touch screen: the chips' and the button's reach
    expect(out.match(/tap-y/g)?.length).toBe(3);
  });

  test("nothing while the list is the whole day", () => {
    expect(
      renderToStaticMarkup(<AppliedFilters filters={[]} onClear={() => {}} showClear={false} />),
    ).toBe("");
  });
});

// ── lámina P01 (UX-263): the teams one above the other whatever the width, «Con pick», «Ver los N partidos» ─────────────
describe("the list as lámina P01 draws it (UX-263)", () => {
  test("the row stacks its teams at any width: no one-line layout from 30 rem", async () => {
    const out = await html(<MatchRow item={item(3)} />);
    expect(out).toContain("Real Betis");
    expect(out).toContain("Sevilla");
    expect(out).not.toContain("@min-[30rem]:grid-cols");
  });

  test("a competition longer than the limit shows the first matches and «Ver los N partidos»", async () => {
    const { CompetitionSection } = await import("./CompetitionSection");
    const many = Array.from({ length: 6 }, (_, i) => {
      const it = item(3);
      return { ...it, match: { ...it.match, id: 100 + i } };
    });
    const group = { id: 140, competition: many[0]!.match.competition, items: many, live: 0 };
    const cut = await html(
      <CompetitionSection group={group} collapsed={false} onToggle={() => {}} limit={3} />,
    );
    expect(cut.match(/data-testid="match-row"/g)).toHaveLength(3);
    expect(cut).toContain("Ver los 6 partidos");
    expect(cut).toContain("6 partidos");
    // without a limit (a search or a filter) every match shows and no button
    const all = await html(
      <CompetitionSection group={group} collapsed={false} onToggle={() => {}} />,
    );
    expect(all.match(/data-testid="match-row"/g)).toHaveLength(6);
    expect(all).not.toContain("competition-more");
    // one match beyond the limit is not worth a button
    const four = { ...group, items: many.slice(0, 4) };
    const small = await html(
      <CompetitionSection group={four} collapsed={false} onToggle={() => {}} limit={3} />,
    );
    expect(small.match(/data-testid="match-row"/g)).toHaveLength(4);
    expect(small).not.toContain("competition-more");
  });

  test("UX-489: every competition of the day is in the page, and only what is near the screen is drawn", async () => {
    const { DayList } = await import("./DayList");
    const groups = Array.from({ length: 40 }, (_, k) => {
      const it = item(3);
      const competition = { ...it.match.competition, id: 500 + k, name: `Liga ${k}` };
      return {
        id: 500 + k,
        competition,
        items: [{ ...it, match: { ...it.match, id: 900 + k, competition } }],
        live: 0,
      };
    });
    const view = { groups, follow: null, limit: 3, key: "hoy" };
    const out = await html(<DayList view={view} collapsed={new Set([503])} onToggle={() => {}} />);
    expect(out.match(/data-testid="competition-group"/g)).toHaveLength(40);
    expect(out.match(/data-testid="match-row"/g)).toHaveLength(39); // one is folded
    expect(out.match(/\[content-visibility:auto\]/g)).toHaveLength(40);
    expect(out).toContain('style="--size:144px;--size-sm:112px"');
    expect(out).toContain('style="--size:45px;--size-sm:45px"');
    // while another list is being prepared this one dims, and says nothing else
    expect(out).not.toContain("opacity-60 delay-150");
    expect(
      await html(<DayList view={view} collapsed={new Set()} onToggle={() => {}} behind />),
    ).toContain("opacity-60 delay-150");
  });

  test("a match in play is never hidden behind the button", async () => {
    const { CompetitionSection } = await import("./CompetitionSection");
    const many = Array.from({ length: 6 }, (_, i) => {
      const it = item(3, i === 5 ? "live" : "scheduled");
      return { ...it, match: { ...it.match, id: 200 + i } };
    });
    const group = { id: 140, competition: many[0]!.match.competition, items: many, live: 1 };
    const out = await html(
      <CompetitionSection group={group} collapsed={false} onToggle={() => {}} limit={3} />,
    );
    expect(out.match(/data-testid="match-row"/g)).toHaveLength(4);
  });

  test("«Con pick» is a chip of its own with its count, on or off", async () => {
    const { StatusChips } = await import("./Filters");
    const counts = { all: 5, live: 0, upcoming: 5, finished: 0 };
    const off = await html(
      <StatusChips
        value="all"
        counts={counts}
        onChange={() => {}}
        pick={{ on: false, count: 3, onToggle: () => {} }}
      />,
    );
    expect(off).toContain("Con pick");
    expect(off).toContain('data-testid="matches-only-pick"');
    const on = await html(
      <StatusChips
        value="all"
        counts={counts}
        onChange={() => {}}
        pick={{ on: true, count: 3, onToggle: () => {} }}
      />,
    );
    expect(on).toMatch(
      /data-testid="matches-only-pick"[^>]*>|aria-pressed="true"[^>]*data-testid="matches-only-pick"/,
    );
    expect(
      await html(<StatusChips value="all" counts={counts} onChange={() => {}} />),
    ).not.toContain("matches-only-pick");
  });
});

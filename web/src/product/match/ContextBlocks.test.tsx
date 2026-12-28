/// <reference types="bun" />
/**
 * Mobile UX audit (October 2026), the Match Center's summary at 320 px: a team's name beside its five form chips
 * and in the two-row standings table was cut ("Zorya Luh…"). Both now wrap.
 *
 * Plan F2: the full table that opens under the two rows names its columns, as the two-row table does.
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
import type { Absence, H2HMatch, StandingLine, TableRow } from "@/lib/api/v1/types_center";
import type { MatchCtx } from "./context";
import {
  AbsencesBlock,
  FormBlock,
  FullTable,
  H2HBlock,
  LineupsTeaser,
  StandingsBlock,
  beforeThisMatch,
  idleText,
  standingsState,
} from "./ContextBlocks";

setLocale("es");

async function html(node: ReactNode): Promise<string> {
  const router = createRouter({
    routeTree: createRootRoute({ component: () => node }),
    history: createMemoryHistory({ initialEntries: ["/"] }),
  });
  await router.load();
  return renderToStaticMarkup(<RouterProvider router={router} />);
}

function line(side: "home" | "away", team: string, rank: number): StandingLine {
  return {
    side,
    team,
    rank,
    points: 20 - rank,
    played: 9,
    wins: 5,
    draws: 2,
    losses: 2,
    goals_for: 14,
    goals_against: 9,
    form: "WWDLW",
    group: null,
    snapshot_at: "2026-10-12T04:00:00Z",
    before_kickoff: true,
  };
}

// Only what the two blocks read: the teams, and the stored standings (their form letters feed the chips).
const ctx = {
  fixtureId: "21676",
  match: {
    id: 21676,
    home: { id: 1, name: "Livyi Bereh", logo_url: null },
    away: { id: 2, name: "Zorya Luhansk", logo_url: null },
    competition: { id: 177, name: "Premier League" },
  },
  center: {
    data: {
      form: { status: "empty", data: [], reason: null },
      standings: {
        status: "ok",
        data: [line("home", "Livyi Bereh", 7), line("away", "Zorya Luhansk", 3)],
        reason: null,
      },
      standings_tables: [],
    },
    loading: false,
    error: null,
    status: null,
    retry: () => {},
  },
  showAdmin: false,
  goTo: () => {},
} as unknown as MatchCtx;

function nameTags(out: string): string[] {
  return [...out.matchAll(/<span[^>]*data-testid="team-name"[^>]*>/g)].map((m) => m[0]);
}

describe("the Match Center's context blocks keep team names whole", () => {
  test("form: the name beside the five chips wraps", async () => {
    const out = await html(<FormBlock ctx={ctx} />);
    expect(out).toContain("Zorya Luhansk");
    const tags = nameTags(out);
    expect(tags.length).toBe(2);
    for (const tag of tags) expect(tag).not.toContain("truncate");
    // each rival and where it was played, with a space between them (UX-422)
    for (const m of out.matchAll(/data-testid="form-list"[\s\S]*?<\/ol>/g))
      expect(m[0]).not.toMatch(/[^\s>](?:<!-- -->)?<span class="text-subtle-foreground">\(/);
  });

  test("standings: the names in the fixed table wrap", async () => {
    const out = await html(<StandingsBlock ctx={ctx} />);
    expect(out).toContain("Livyi Bereh");
    const tags = nameTags(out);
    expect(tags.length).toBe(2);
    for (const tag of tags) expect(tag).not.toContain("truncate");
  });
});

function tableRow(rank: number, teamId: number, team: string): TableRow {
  return {
    rank,
    team_id: teamId,
    team,
    played: 9,
    wins: 5,
    draws: 2,
    losses: 2,
    goals_for: 14,
    goals_against: 9,
    points: 20 - rank,
    form: null,
    group: "Clausura",
  };
}

describe("the full table names its columns", () => {
  const rows = [
    tableRow(1, 10, "Atlas"),
    tableRow(2, 1, "Livyi Bereh"),
    tableRow(3, 11, "Boca"),
    tableRow(4, 2, "Zorya Luhansk"),
  ];

  test("one header row, a column header for each figure, and the table named", async () => {
    const out = await html(<FullTable rows={rows} mine={new Set([1, 2])} label="Clausura" />);

    expect(out).toContain("<thead>");
    expect(out.match(/<th scope="col"/g)?.length).toBe(5);
    for (const name of ["#", "Equipo", "PJ", "DG", "Pts"]) expect(out).toContain(`>${name}<`);
    // the long name opens on a tap and is read after the short one: it is no native title, which a phone never shows
    expect(out).toContain(": Partidos jugados</span>");
    expect(out).not.toContain("title=");
    expect(out).toContain('<caption class="sr-only">Clausura</caption>');
  });

  test("the header comes before the teams, and the two teams of the match are highlighted", async () => {
    const out = await html(<FullTable rows={rows} mine={new Set([1, 2])} label="Clausura" />);

    const head = out.indexOf("<thead>");
    expect(head).toBeGreaterThanOrEqual(0);
    expect(head).toBeLessThan(out.indexOf("Atlas"));
    expect(out.match(/bg-primary\/8/g)?.length).toBe(2);
  });

  test("in English the same columns", async () => {
    setLocale("en");
    try {
      const out = await html(<FullTable rows={rows} mine={new Set()} label="Clausura" />);

      for (const name of ["#", "Team", "P", "GD", "Pts"]) expect(out).toContain(`>${name}<`);
    } finally {
      setLocale("es");
    }
  });
});

/** One meeting of the two teams, a draw. */
function meeting(): H2HMatch {
  return {
    fixture_id: 9001,
    kickoff_at: "2025-04-12T15:00:00Z",
    competition: "Premier League",
    home: "Livyi Bereh",
    away: "Zorya Luhansk",
    goals_home: 1,
    goals_away: 1,
    regulation_goals_home: 1,
    regulation_goals_away: 1,
    after_extra_time: false,
    penalties_home: null,
    penalties_away: null,
    scope: "same_competition",
    home_side_was: "home",
  } as H2HMatch;
}

describe("the context blocks, each alone in its card (UX-275)", () => {
  const full = {
    ...ctx,
    center: {
      ...ctx.center,
      data: {
        ...ctx.center.data,
        h2h: { status: "ok", data: [meeting()], reason: null },
        absences: { status: "empty", data: [], reason: null },
        lineups: { status: "empty", data: [], reason: null },
      },
    },
  } as unknown as MatchCtx;

  test("each block's card may shrink to its column (min-w-0), and the names in it still wrap", async () => {
    const out = await html(
      <div>
        <FormBlock ctx={full} />
        <StandingsBlock ctx={full} />
        <H2HBlock ctx={full} />
        <AbsencesBlock ctx={full} />
        <LineupsTeaser ctx={full} />
      </div>,
    );
    expect(out).toContain("Zorya Luhansk");
    expect(out).toContain("Forma reciente");
    expect(out).toContain("Cara a cara");
  });

  test("a match settled on penalties: the score alone in the middle, and how under it (UX-505)", async () => {
    const pens = {
      ...meeting(),
      after_extra_time: true,
      penalties_home: 4,
      penalties_away: 3,
    };
    const out = await html(
      <H2HBlock
        ctx={
          {
            ...full,
            center: {
              ...full.center,
              data: { ...full.center.data, h2h: { status: "ok", data: [pens], reason: null } },
            },
          } as unknown as MatchCtx
        }
      />,
    );
    const words = out.replace(/<!-- -->/g, "").replace(/<[^>]+>/g, "|");
    expect(words).toMatch(/\|1–1\|/);
    expect(words).toMatch(/Premier League\|+ ?\(pen\. 4–3\)/);
  });

  test("one meeting is «1 partido», never «1 partidos»", async () => {
    const out = await html(<H2HBlock ctx={full} />);
    expect(out).toContain(">1 partido<");
    expect(out).not.toContain("1 partidos");
  });
});

describe("the table's state once the match has started (UX-275)", () => {
  const row = (before: boolean) => ({ ...line("home", "A", 1), before_kickoff: before });

  test("before kick-off there is no state to tell", () => {
    expect(standingsState("scheduled", [row(true)])).toBeNull();
  });

  test("live: the table counts the match only when the provider says so; otherwise it is the one before it", () => {
    expect(standingsState("live", [row(false)])).toBe("live");
    expect(standingsState("live", [row(true)])).toBe("provisionalLive");
  });

  test("after: final when it counts the match, provisional when it is still the pre-match one", () => {
    expect(standingsState("finished", [row(false)])).toBe("final");
    expect(standingsState("finished", [row(true)])).toBe("provisionalAfter");
    expect(standingsState("awaiting", [row(true)])).toBe("provisionalAfter");
  });

  test("a postponed or cancelled match has no state", () => {
    expect(standingsState("postponed", [row(true)])).toBeNull();
    expect(standingsState("cancelled", [row(false)])).toBeNull();
  });
});

describe("form and head to head as they were before kick-off (UX-275)", () => {
  const at = (id: number, kickoff: string) => ({ fixture_id: id, kickoff_at: kickoff });
  const started = {
    ...ctx,
    match: { ...ctx.match, kickoff_at: "2026-10-12T18:00:00Z" },
  } as unknown as MatchCtx;

  test("drops this match and anything played at or after its kick-off", () => {
    const rows = [
      at(21676, "2026-10-12T18:00:00Z"),
      at(5, "2026-10-12T18:00:00Z"),
      at(6, "2026-10-13T18:00:00Z"),
      at(7, "2026-10-01T18:00:00Z"),
    ];
    expect(beforeThisMatch(started, rows).map((r) => r.fixture_id)).toEqual([7]);
  });
});

describe("how long an absent player has not played for the team (BE-141)", () => {
  const KICKOFF = "2026-12-26T15:00:00Z";
  const idle = (last: string | null, missed: number, unknown = 0) => ({
    last_played_at: last,
    missed,
    unknown,
  });
  const absence = (player: string, over: Partial<Absence>): Absence => ({
    side: "home",
    player,
    player_id: null,
    type: "Missing Fixture",
    reason: "Knee Injury",
    fetched_at: "2026-12-24T09:00:00Z",
    ...over,
  });
  const page = (rows: Absence[]) =>
    ({
      ...ctx,
      match: { ...ctx.match, kickoff_at: KICKOFF },
      center: {
        ...ctx.center,
        data: { ...ctx.center.data, absences: { status: "ok", data: rows, reason: null } },
      },
    }) as unknown as MatchCtx;

  test("since the last match he played, with how many he has missed", () => {
    expect(idleText(idle("2026-11-03T18:00:00Z", 4), KICKOFF)).toBe(
      "Sin jugar desde el 3 nov (4 partidos)",
    );
    expect(idleText(idle("2026-12-13T18:00:00Z", 1), KICKOFF)).toBe(
      "Sin jugar desde el 13 dic (1 partido)",
    );
    expect(idleText(idle("2025-12-03T18:00:00Z", 55), KICKOFF)).toBe(
      "Sin jugar desde el 3 dic 2025 (55 partidos)",
    );
  });

  test("he played the last one, or none of the ones counted", () => {
    expect(idleText(idle("2026-12-19T18:00:00Z", 0), KICKOFF)).toBe(
      "Jugó el partido anterior, el 19 dic",
    );
    expect(idleText(idle(null, 37), KICKOFF)).toBe("No jugó ninguno de los 37 partidos anteriores");
    expect(idleText(idle(null, 1), KICKOFF)).toBe("No jugó el partido anterior");
  });

  test("with a match that does not tell who played, only what is known", () => {
    expect(idleText(idle("2026-05-09T18:00:00Z", 30, 1), KICKOFF)).toBe(
      "Su último partido que consta: 9 may",
    );
    expect(idleText(idle(null, 59, 1), KICKOFF)).toBeNull();
    expect(idleText(idle(null, 0), KICKOFF)).toBeNull();
    expect(idleText(null, KICKOFF)).toBeNull();
    expect(idleText(undefined, undefined)).toBeNull();
  });

  test("the list says it under his name, without a note on how it is counted (UX-505)", async () => {
    const out = await html(
      <AbsencesBlock
        ctx={page([
          absence("Ana", { idle: idle("2026-11-03T18:00:00Z", 4) }),
          absence("Berta", { idle: null }),
        ])}
      />,
    );
    expect(out.match(/data-testid="absence-idle"/g)).toHaveLength(1);
    expect(out).toContain("Sin jugar desde el 3 nov (4 partidos)");
    expect(out).not.toContain("contado en los partidos");
    const before = await html(<AbsencesBlock ctx={page([absence("Berta", {})])} />);
    expect(before).not.toContain("absence-idle");
  });

  test("as in P07 and P13: the tag beside his name, and the reason and the rest under it", async () => {
    const out = await html(
      <AbsencesBlock
        ctx={page([
          absence("Ana", {
            type: "Missing Fixture",
            reason: "Muscle Injury",
            importance: ["starter"],
            idle: idle("2026-11-03T18:00:00Z", 4),
          }),
        ])}
      />,
    );
    const at = ["Ana<", ">Baja<", "Lesión muscular", "Titular habitual", "Sin jugar desde"].map(
      (x) => out.indexOf(x),
    );
    expect(at.every((x) => x >= 0)).toBe(true);
    expect(at).toEqual([...at].sort((x, y) => x - y));
  });

  test("a reason the list does not give, as a page told it: with who told it and the way there (IA-587, UX-539)", async () => {
    const cause = { reason: "Knee Injury", source_name: "AS", source_url: "https://as.example/1" };
    const told = await html(
      <AbsencesBlock ctx={page([absence("Ana", { reason: "Inactive", cause })])} />,
    );
    expect(told).toMatch(
      /Lesión de rodilla, <a href="https:\/\/as\.example\/1" target="_blank" rel="noopener noreferrer"[^>]*>según AS<span class="sr-only">/,
    );
    expect(told).not.toContain("Inactivo");
    const noPage = await html(
      <AbsencesBlock
        ctx={page([absence("Ana", { reason: null, cause: { ...cause, source_url: null } })])}
      />,
    );
    expect(noPage).toContain('<span data-testid="absence-told-by">según AS</span>');
    const before = await html(
      <AbsencesBlock ctx={page([absence("Ana", { reason: "Inactive", cause: null })])} />,
    );
    expect(before).toContain("Inactivo");
    expect(before).not.toContain("absence-told-by");
  });

  test("each side has its own column, headed by its crest and with how many it misses (UX-454)", async () => {
    const out = await html(
      <AbsencesBlock
        ctx={page([
          absence("Ana", {}),
          absence("Berta", { side: "away" }),
          absence("Clara", { side: "away" }),
        ])}
      />,
    );
    expect(out).toContain("@3xl:grid-cols-2");
    const { home, away } = ctx.match;
    const at = [home.name, ">1<", "Ana<", away.name, ">2<", "Berta<", "Clara<"].map((x) =>
      out.indexOf(x, out.indexOf("@3xl:grid-cols-2")),
    );
    expect(at.every((x) => x >= 0)).toBe(true);
    expect(at).toEqual([...at].sort((x, y) => x - y));
  });
});

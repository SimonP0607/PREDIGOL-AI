/// <reference types="bun" />
/**
 * The chance of each starter (IA-600; UX-540): with the official line-ups, before the kick-off, beside each name on the pitch and in the lists, and all of
 * them in his card. Its own percentages: no price and no word of a pick. Once the match starts the lists go back to it and the card keeps what was said.
 */
import { afterEach, describe, expect, test } from "bun:test";
import { renderToStaticMarkup } from "react-dom/server";
import type { LineupPlayer, TeamLineup } from "@/lib/api/v1/types_center";
import type { StarterChances, StarterStat } from "@/lib/api/v1/types_starters";
import { setLocale } from "@/lib/i18n";
import en from "@/locales/en/matchviz.json";
import es from "@/locales/es/matchviz.json";
import type { MatchCtx } from "./context";
import { phaseCtx, renderPage } from "./phaseFixtures";
import { LineupsTab } from "./LineupsTab";
import { HisChances } from "./StarterChances";
import { askAgainIn, chancesOf, litOf, pctOf, rowsOf, startersQuery, statsSaid } from "./starters";

setLocale("es");
afterEach(() => setLocale("es"));

const NBSP = "\u00a0";
const text = (html: string) =>
  html
    .replace(/<[^>]+>/g, " ")
    .replaceAll(NBSP, " ")
    .replaceAll("&lt;", "<")
    .replace(/\s+/g, " ")
    .trim();

const man = (
  id: number,
  figures: Partial<Record<StarterStat, number[]>>,
  over: Partial<StarterChances> = {},
): StarterChances => ({
  provider_player_id: id,
  player_id: id,
  name: `Jugador ${id}`,
  position: "M",
  lines: (Object.entries(figures) as [StarterStat, number[]][]).flatMap(([stat, pcts]) =>
    pcts.map((pct, i) => ({ stat, at_least: i + 1, probability: pct / 100, pct })),
  ),
  ...over,
});

const player = (id: number, grid: string | null, starter = true): LineupPlayer => ({
  provider_player_id: id,
  player_id: id,
  name: `Jugador ${id}`,
  number: id % 100,
  position: grid === "1:1" ? "G" : "M",
  grid,
  starter,
});

const side = (which: "home" | "away", base: number, placed: boolean): TeamLineup => ({
  side: which,
  formation: placed ? "2-2" : null,
  coach: null,
  players: [
    ...["1:1", "2:1", "2:2", "3:1", "3:2"].map((at, i) => player(base + i + 1, placed ? at : null)),
    player(base + 12, null, false),
  ],
});

const GOALS = [0, 4, 21, 33, 18];
const answer = (over: Record<string, unknown> = {}) => ({
  status: "ok",
  reason: null,
  data: {
    fixture_id: 9001,
    said_at: "2026-10-12T17:10:00Z",
    home: GOALS.map((g, i) =>
      man(101 + i, { goals: [g, 1], assists: [10 + i], fouls: [50, 20, 8, 2], cards: [15] }),
    ),
    away: GOALS.map((g, i) => man(201 + i, { goals: [g], assists: [9 + i], cards: [15 + i] })),
  },
  ...over,
});

function ctxOf(phase: MatchCtx["phase"], placed = true): MatchCtx {
  const ctx = phaseCtx(phase);
  const lineups = [side("home", 100, placed), side("away", 200, placed)];
  (ctx.center.data as unknown as { lineups: unknown }).lineups = {
    status: "ok",
    data: lineups,
    reason: null,
  };
  return ctx;
}

const draw = (ctx: MatchCtx, said: unknown = answer(), open = true) =>
  renderPage(<LineupsTab ctx={ctx} />, (client) => {
    client.setQueryData(["auth", "me"], {
      id: 1,
      role: "USER",
      ...(open ? { starters: true } : {}),
    });
    if (said) client.setQueryData(startersQuery("9001").queryKey, said);
  });

describe("what was said, and of whom", () => {
  const chances = chancesOf(answer() as never);

  test("the reader chooses among what was said: without the shots on target there is nothing to choose of them", () => {
    expect(statsSaid(chances)).toEqual(["goals", "assists", "fouls", "cards"]);
    expect(statsSaid(chancesOf(undefined))).toEqual([]);
    expect(statsSaid(chancesOf(answer({ status: "not_available" }) as never))).toEqual([]);
  });

  test("beside a name goes «one or more»; nothing said is not a zero", () => {
    expect(pctOf(chances.get(104), "goals")).toBe(33);
    expect(pctOf(chances.get(104), "shots_on")).toBeNull();
    expect(pctOf(undefined, "goals")).toBeNull();
  });

  test("a man's rows keep the order of the choice, with the higher numbers after", () => {
    expect(rowsOf(man(1, { cards: [15], goals: [29, 5], fouls: [79, 48, 23, 9] }))).toEqual([
      { stat: "goals", pct: 29, more: [{ atLeast: 2, pct: 5 }] },
      {
        stat: "fouls",
        pct: 79,
        more: [
          { atLeast: 2, pct: 48 },
          { atLeast: 3, pct: 23 },
          { atLeast: 4, pct: 9 },
        ],
      },
      { stat: "cards", pct: 15, more: [] },
    ]);
  });

  test("it is asked every minute until it is said; then only in case a line-up is corrected", () => {
    expect(askAgainIn(undefined)).toBe(60_000);
    expect(askAgainIn("empty")).toBe(60_000);
    expect(askAgainIn("ok")).toBe(300_000);
  });
});

describe("who is lit: the ones of a side with the most", () => {
  const lit = (...goals: number[]) => {
    const players = goals.map((_, i) => player(i + 1, "2:1"));
    const said = new Map(goals.map((g, i) => [i + 1, man(i + 1, { goals: [g] })]));
    return [...litOf(players, said, "goals")].map((id) => goals[id - 1]);
  };

  test("three at most", () => {
    expect(lit(2, 33, 18, 21, 8)).toEqual([33, 21, 18]);
    expect(lit(9, 7)).toEqual([9, 7]);
  });

  test("two that read the same are both in or both out", () => {
    expect(lit(29, 21, 18, 18, 10)).toEqual([29, 21]);
    expect(lit(18, 18, 18, 18)).toEqual([]);
  });

  test("under half a point nobody is", () => {
    expect(lit(0, 0, 5)).toEqual([5]);
  });
});

describe("before the kick-off, in «Alineaciones»", () => {
  test("the pitch and the two lists say the chance to score of each starter, and of nobody on the bench", async () => {
    const html = await draw(ctxOf("scheduled"));
    const words = text(html);
    expect(words).toContain("La probabilidad de cada titular");
    expect(words).toContain("Con las alineaciones oficiales. Toca un nombre para verlas todas.");
    expect(html).toMatch(/data-testid="starter-chances" data-stat="goals"/);
    // five starters of each side: their figure once on the pitch and once in the list
    expect(html.match(/data-testid="starter-chance"/g)).toHaveLength(10);
    expect(words.match(/33 %/g)).toHaveLength(4);
    expect(words).toContain("<1 %");
    expect(words).toContain("Probabilidad de marcar");
    // the three with the most of each side, lit in the list; the rest in their side's edge on the pitch
    expect(html.match(/data-lit="true"/g)).toHaveLength(6);
    expect(html.match(/data-badge="soft"/g)).toHaveLength(4);
  });

  test("the choices are the ones that were said, scoring first and chosen", async () => {
    const html = await draw(ctxOf("scheduled"));
    const group = /data-testid="starter-chance-choice".*?<\/div>/s.exec(html)?.[0] ?? "";
    expect(text(group.slice(group.indexOf(">") + 1))).toBe(
      "Marcar Asistir Cometer falta Ver tarjeta",
    );
    expect(group.match(/aria-pressed="true"[^>]*>[^<]*/g)?.[0]).toContain("Marcar");
  });

  test("without the place of each one there is no pitch, and the lists have their figures all the same", async () => {
    const html = await draw(ctxOf("scheduled", false));
    expect(html).not.toContain('data-testid="player-marker"');
    expect(html.match(/data-testid="starter-chance"/g)).toHaveLength(10);
    expect(html).toContain('data-testid="starter-chance-choice"');
  });

  test("closed, or while nobody has spoken of the match, the tab is the one of always", async () => {
    for (const html of [
      await draw(ctxOf("scheduled"), answer(), false),
      await draw(
        ctxOf("scheduled"),
        answer({ status: "not_available", data: { home: [], away: [] } }),
      ),
    ]) {
      expect(html).not.toContain("starter-chance");
      expect(html).toContain('data-testid="player-marker"');
      expect(text(html)).toContain("Titulares (5)");
    }
  });

  test("while it is on its way the tab waits a moment: the pitch would push the page down after", async () => {
    const html = await draw(ctxOf("scheduled"), null);
    expect(html).toContain('aria-busy="true"');
    expect(html).not.toContain('data-testid="player-marker"');
    expect(await draw(ctxOf("finished"), null)).toContain('data-testid="player-marker"');
  });
});

describe("once the match starts", () => {
  test("neither the pitch nor the lists say it any more: they tell the match", async () => {
    for (const phase of ["live", "finished"] as const) {
      const html = await draw(ctxOf(phase));
      expect(html).not.toContain("starter-chance");
      expect(html).toContain('data-testid="player-marker"');
    }
  });
});

describe("in his card", () => {
  const his = (started: boolean, one = man(9, { goals: [33, 5], shots_on: [62, 27, 9] })) =>
    text(renderToStaticMarkup(<HisChances man={one} started={started} />));

  test("all that was said of him, with its words", () => {
    expect(his(false)).toBe(
      "Su probabilidad en este partido Marcar 33 % Dos o más, 5 % Tirar al arco 62 % Dos o más, 27 % · tres o más, 9 %",
    );
  });

  test("after the start it is what had been said before", () => {
    expect(his(true)).toStartWith("Su probabilidad antes del partido Marcar 33 %");
  });

  test("a man of whom nothing was said has no such part", () => {
    expect(his(false, man(9, {}))).toBe("");
  });

  test("in English too", () => {
    setLocale("en");
    expect(his(false)).toBe(
      "Chances in this match Score 33 % Two or more, 5 % Shot on target 62 % Two or more, 27 % · three or more, 9 %",
    );
  });
});

describe("its words", () => {
  test("a percentage and nothing else: no pick, no price and no advice", () => {
    const all = JSON.stringify([es.starters, en.starters]).toLowerCase();
    for (const word of ["pick", "recom", "cuota", "odds", "apuesta", "bet", "valor", "segur"])
      expect(all).not.toContain(word);
  });
});

/// <reference types="bun" />
/** Lámina J02 «Próximo partido» (UX-348): the match, his state with its source, and how often he has started lately. */
import { beforeAll, describe, expect, test } from "bun:test";
import { renderToStaticMarkup } from "react-dom/server";
import {
  createMemoryHistory,
  createRootRoute,
  createRouter,
  RouterProvider,
} from "@tanstack/react-router";
import type { MatchSummary } from "@/lib/api/v1/types";
import { setLocale } from "@/lib/i18n";
import { matchHead, matchday } from "./matchHead";
import { NextMatchCard, StateTile } from "./PlayerNextMatch";
import { nextOf, stateFor, whoHeIs, type PlayerState } from "./playerNext";

beforeAll(() => setLocale("es"));

const HOUR = 3_600_000;
const at = (hours: number) => new Date(Date.now() + hours * HOUR).toISOString();

const match = (id: number, kickoff: string, over: Partial<MatchSummary> = {}): MatchSummary =>
  ({
    id,
    kickoff_at: kickoff,
    round: "Regular Season - 17",
    competition: { id: 1, name: "Premier League" },
    home: { id: 19, name: "Newcastle", logo_url: null },
    away: { id: 16, name: "Manchester City", logo_url: null },
    ...over,
  }) as MatchSummary;

const state = (over: Partial<PlayerState> = {}): PlayerState => ({
  status: "disponible",
  basis: "proveedor",
  source: "API-Football (parte de bajas)",
  known_at: at(-9),
  fixture_id: 7890,
  ...over,
});

const text = (html: string) =>
  html
    .replace(/<[^>]+>/g, " ")
    .replace(/\s+/g, " ")
    .trim();

async function draw(node: React.ReactNode): Promise<string> {
  const router = createRouter({
    routeTree: createRootRoute({ component: () => <>{node}</> }),
    history: createMemoryHistory({ initialEntries: ["/"] }),
  });
  await router.load();
  return renderToStaticMarkup(<RouterProvider router={router as never} />);
}

describe("which match, and what C-09 says of it", () => {
  test("the first one still to be played", () => {
    const list = [match(1, at(-2)), match(2, at(30)), match(3, at(200))];
    expect(nextOf(list)?.id).toBe(2);
    expect(nextOf([])).toBeNull();
    expect(nextOf(undefined)).toBeNull();
  });

  test("only the state of that very match, and none when the contract has none", () => {
    const answer = { player: { availability: state() } };
    expect(stateFor(answer, 7890, false)?.status).toBe("disponible");
    expect(stateFor(answer, 7891, false)).toBeNull();
    expect(
      stateFor(
        { player: { availability: { missing_reason: "sin_cobertura" } } } as never,
        7890,
        false,
      ),
    ).toBeNull();
    expect(stateFor(null, 7890, false)).toBeNull();
  });

  test("«Apto» is never said of a player his page calls out; the other states stand", () => {
    expect(stateFor({ player: { availability: state() } }, 7890, true)).toBeNull();
    expect(
      stateFor({ player: { availability: state({ status: "baja" }) } }, 7890, true)?.status,
    ).toBe("baja");
  });
});

describe("the state, with who says it and since when", () => {
  test("the report of absences: not on it, or on it", () => {
    expect(text(renderToStaticMarkup(<StateTile state={state()} />))).toBe(
      "Apto No figura en el parte de bajas · hace 9 h",
    );
    const out = text(renderToStaticMarkup(<StateTile state={state({ status: "sancionado" })} />));
    // since when he is on it: «hace 42 d» alone read as an old report
    expect(out).toBe("Sancionado Parte de bajas · desde hace 9 h");
    expect(out).not.toContain("API-Football");
  });

  test("a club or the press: its name and how firm it is", () => {
    const out = text(
      renderToStaticMarkup(
        <StateTile state={state({ status: "duda", basis: "oficial", source: "mancity.com" })} />,
      ),
    );
    expect(out).toBe("Duda Oficial mancity.com · hace 9 h");
  });
});

describe("the card", () => {
  test("competition, phase and matchday; both teams whole; the way to the match", () => {
    expect(matchday("Regular Season - 17")).toBe("fecha 17");
    // a league's own round robin has no phase to name (UX-511)
    expect(matchHead(match(1, at(30)))).toBe("Premier League · fecha 17");
    expect(matchHead(match(1, at(30), { round: "Clausura - Quadrangular - 5" }))).toMatch(
      /^Premier League · .*Cuadrangular.* · fecha 5$/,
    );
    expect(matchHead(match(1, at(30), { round: null }))).toBe("Premier League");
  });

  test("how often he starts, from five matches on; never a chance of starting", async () => {
    const some = async (starts: number, played: number) =>
      text(
        await draw(
          <NextMatchCard m={match(7890, at(90))} state={null} starts={starts} played={played} />,
        ),
      );
    const ten = await some(8, 10);
    expect(ten).toContain("Titular en 8 de sus últimos 10 partidos.");
    expect(ten).toContain("Newcastle");
    expect(ten).toContain("Ver el partido");
    expect(ten).not.toContain("%");
    expect(await some(2, 3)).not.toContain("Titular en");
  });
});

describe("who he is, before the count of his matches (UX-614)", () => {
  test("what the light answer says of him, and nothing it does not", () => {
    const { d, age } = whoHeIs({
      id: 4168,
      name: "R. Durán",
      age: 23,
      nationality: "Colombia",
      position: "attacker",
      club: { id: 13, name: "Aston Villa" },
    });
    expect(age).toBe(23);
    expect(d.player).toMatchObject({
      id: 4168,
      name: "R. Durán",
      nationality: "Colombia",
      position: "attacker",
      team_id: 13,
      team: "Aston Villa",
      goals: null,
      apps: null,
    });
    expect(d.player.photo_url).toBeUndefined();
    expect([d.height_cm, d.seasons.data, d.matches.data, d.absences.data]).toEqual([
      null,
      [],
      [],
      [],
    ]);
  });

  test("a figure that is missing is left out, not written", () => {
    const missing = { missing_reason: "sin_datos" } as const;
    const { d, age } = whoHeIs({
      id: 7,
      name: "Mono",
      age: missing,
      nationality: missing,
      position: missing,
      club: missing,
    });
    expect([age, d.player.nationality, d.player.position, d.player.team, d.player.team_id]).toEqual(
      [null, null, null, null, null],
    );
  });
});

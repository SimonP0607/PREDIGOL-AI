/// <reference types="bun" />
/**
 * «Antes del partido» in the Resumen (UX-505): who is missing, head to head, rest, the referee and the line-ups, a line each with the way
 * to the whole of it. A line with nothing to say is not there; what could not be read is said, with its retry.
 */
import { afterEach, describe, expect, test } from "bun:test";
import type { QueryClient } from "@tanstack/react-query";
import { setLocale } from "@/lib/i18n";
import type { Absence } from "@/lib/api/v1/types_center";
import type { MatchCtx } from "./context";
import { LineupsTab } from "./LineupsTab";
import { MatchFacts, namesOf } from "./MatchFacts";
import { keyAbsences } from "./model";
import { meeting, phaseCtx, renderPage } from "./phaseFixtures";
import { StatsTab } from "./StatsTab";

afterEach(() => setLocale("es"));

const absent = (player: string, side: "home" | "away", over: Partial<Absence> = {}): Absence => ({
  side,
  player,
  player_id: player.length,
  type: "Missing Fixture",
  reason: "Knee Injury",
  importance: [],
  ...over,
});
const ok = <T,>(data: T) => ({ status: "ok", data, reason: null });

function ctxOf(over: object = {}, tabs?: MatchCtx["tabs"]): MatchCtx {
  const ctx = phaseCtx("scheduled");
  return {
    ...ctx,
    ...(tabs ? { tabs } : {}),
    center: { ...ctx.center, data: { ...ctx.center.data, ...over } },
  } as unknown as MatchCtx;
}

const calendar = (client: QueryClient) =>
  client.setQueryData(["v1", "match-calendar", "9001", "user"], {
    ...ok({
      home: { team: "Cordillera", rest_days: 4.7, complete: true },
      away: { team: "Altiplano", rest_days: 6.9, complete: false },
    }),
    meta: {},
  });
const referee = (client: QueryClient) => {
  client.setQueryData(["auth", "me"], { id: 1, role: "USER", referee_block: true });
  client.setQueryData(["v1", "match-referee", "9001"], {
    ...ok({
      state: "construido",
      referee: { id: 12, name: "M. Oliver", country: "England" },
      matches: 23,
      figures: [
        {
          key: "cards_per_match",
          kind: "rate",
          n: 23,
          value: 4.38,
          interval95: [3.1, 4.8],
          league: { n: 409, value: 4.2 },
          state: "medido",
        },
      ],
      visibility: { cards_per_match: "visible" },
      exposed: true,
    }),
    meta: {},
  });
};
const words = (html: string) =>
  html
    .replace(/<[^>]+>/g, " ")
    .replace(/[\u00a0\u202f]/g, " ")
    .replace(/\s+/g, " ");
const rows = (html: string) => [...html.matchAll(/data-testid="fact-(\w+)"/g)].map((m) => m[1]);

describe("a line for each thing to know", () => {
  test("in their order, with the figures each block shows", async () => {
    const html = await renderPage(
      <MatchFacts
        ctx={ctxOf({
          absences: ok([
            absent("Ana", "home"),
            absent("Berta", "home", { importance: ["starter"] }),
            absent("Carla", "home"),
          ]),
          h2h: ok([meeting(11, "2026-03-01T18:00:00Z"), meeting(12, "2025-03-01T18:00:00Z")]),
        })}
      />,
      (client) => {
        referee(client);
        calendar(client);
      },
    );
    expect(rows(html)).toEqual(["absences", "h2h", "rest", "referee", "lineups"]);
    const text = words(html);
    expect(text).toContain("Cordillera: Berta, Ana y 1 más");
    expect(text).toContain("Altiplano: sin bajas");
    expect(text).toContain("Cordillera, 2 · Empates, 0 · Altiplano, 0");
    expect(text).toContain("El último: Cordillera 1–0 Altiplano, el 1 mar");
    expect(text).toContain("Cordillera, 5 días");
    expect(text).toContain("Altiplano, 7 días como máximo");
    expect(text).toContain("M. Oliver · 4,4 tarjetas por partido");
    expect(text).toContain("Salen cerca de una hora antes del partido");
  });

  test("a line with nothing to say is not there, and with none there is no card", async () => {
    const none = { absences: ok([]), h2h: { status: "empty", data: [], reason: null } };
    const html = await renderPage(<MatchFacts ctx={ctxOf(none)} />);
    expect(rows(html)).toEqual(["lineups"]);
    expect(await renderPage(<MatchFacts ctx={ctxOf(none, ["summary", "stats"])} />)).not.toContain(
      "Antes del partido",
    );
  });

  test("a line opens the whole of it where it lives; in a match without that tab it is only a line", async () => {
    const all = await renderPage(<MatchFacts ctx={ctxOf()} />);
    expect(all).toMatch(/<button[^>]*data-testid="fact-h2h"/);
    const without = await renderPage(<MatchFacts ctx={ctxOf({}, ["summary", "lineups"])} />);
    expect(without).toMatch(/<div data-testid="fact-h2h"/);
  });

  test("and that tab has a block of its name to bring into sight", async () => {
    const ctx = ctxOf({ absences: ok([absent("Ana", "home")]) });
    const stats = await renderPage(<StatsTab ctx={ctx} />);
    for (const key of ["h2h", "rest", "referee"]) expect(stats).toContain(`data-block="${key}"`);
    const lineups = await renderPage(<LineupsTab ctx={ctx} />);
    for (const key of ["lineups", "absences"]) expect(lineups).toContain(`data-block="${key}"`);
  });

  test("the meetings played after this one are not its past", async () => {
    // the fixture has three: one before, this one and one after
    expect(words(await renderPage(<MatchFacts ctx={ctxOf()} />))).toContain(
      "Cordillera, 1 · Empates, 0 · Altiplano, 0",
    );
  });

  test("in English", async () => {
    setLocale("en");
    const text = words(await renderPage(<MatchFacts ctx={ctxOf()} />, calendar));
    expect(text).toContain("Before the match");
    expect(text).toContain("Cordillera, 5 days");
    expect(text).not.toMatch(/Bajas|Descanso|Empates/);
  });
});

describe("the names of who is missing", () => {
  const said = (list: Absence[]) => namesOf(list, keyAbsences(list));

  test("two at most, the ones that weigh first, then who is out before who is in doubt", () => {
    const doubt = absent("Dora", "home", { type: "Questionable" });
    const out = absent("Olga", "home");
    const key = absent("Kira", "home", { importance: ["keeper"], type: "Questionable" });
    expect(said([doubt, out])).toBe("Olga y Dora");
    expect(said([doubt, out, key])).toBe("Kira, Olga y 1 más");
    expect(said([out])).toBe("Olga");
  });

  test("a list without names is counted, never invented", () => {
    const nameless = { ...absent("x", "home"), player: null };
    expect(said([nameless, nameless])).toBe("2 bajas");
  });
});

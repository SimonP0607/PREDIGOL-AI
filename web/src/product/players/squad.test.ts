/// <reference types="bun" />
/** UX-350: how the squad of a club or a national side sorts by column. */
import { describe, expect, test } from "bun:test";
import type { PlayerSummary } from "@/lib/api/v1/types_center";
import { setLocale } from "@/lib/i18n";
import { measured, sortSquad } from "./squad";
import { squadNote } from "./squadNote";

const player = (id: number, over: Partial<PlayerSummary>): PlayerSummary =>
  ({
    id,
    name: `Jugador ${id}`,
    apps: 10,
    minutes: 900,
    goals: 1,
    assists: 0,
    avg_rating: "7.10",
    ...over,
  }) as PlayerSummary;

setLocale("es");

describe("a squad whose matches do not tell who played (UX-385)", () => {
  const unknown = { apps: null, minutes: null, assists: null, avg_rating: null } as const;
  const squad = [
    player(1, { ...unknown, goals: null, club_source: "squad" }),
    player(2, { ...unknown, goals: 17, club_source: "squad" }),
  ];

  test("how the rating is made is said only under a squad that has one (UX-558)", () => {
    expect(squadNote(squad)).not.toContain("valoración");
    const rated = squad.map((p) => ({ ...p, avg_rating: "7.10" }));
    expect(squadNote(rated)).toContain("La valoración es la media de sus partidos, de 1 a 10.");
    const played = rated.map((p) => ({ ...p, club_source: "played" as const }));
    expect(squadNote(played as never)).toContain("La valoración es la media, de 1 a 10.");
  });

  test("its goals are figures of the season; without anything, it is a list of names", () => {
    expect(measured(squad)).toBe(true);
    expect(squadNote(squad)).toContain("de esta temporada");
    const names = squad.map((p) => ({ ...p, goals: null }));
    expect(measured(names)).toBe(false);
    expect(squadNote(names)).not.toContain("de esta temporada");
    expect(measured([player(1, { apps: 0, goals: null, assists: null })])).toBe(false);
  });
});

describe("the squad, by column (UX-350)", () => {
  const all = [
    player(1, { minutes: 1800, goals: 0, avg_rating: "6.90" }),
    player(2, { minutes: 400, goals: 5, avg_rating: "7.00" }),
    player(3, { minutes: null, goals: null, avg_rating: null }),
  ];
  const by = (col: Parameters<typeof sortSquad>[1]) => sortSquad(all, col).map((p) => p.id);

  test("highest first; a figure the API does not tell goes last, never as a 0; ties by name", () => {
    expect(by("minutes")).toEqual([1, 2, 3]);
    expect(by("goals")).toEqual([2, 1, 3]);
    expect(by("rating")).toEqual([2, 1, 3]);
    expect(by("apps")).toEqual([1, 2, 3]);
  });
});

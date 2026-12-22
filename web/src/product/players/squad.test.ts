/// <reference types="bun" />
/** UX-350: how the squad of a club or a national side sorts by column. */
import { describe, expect, test } from "bun:test";
import type { PlayerSummary } from "@/lib/api/v1/types_center";
import { sortSquad } from "./squad";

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

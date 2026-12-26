/// <reference types="bun" />
/** The name of a selection as a pick's card says it. */
import { afterEach, describe, expect, test } from "bun:test";
import { setLocale } from "@/lib/i18n";
import { selectionLabel } from "./markets";

setLocale("es");
afterEach(() => setLocale("es"));

const total = (selection: "Over" | "Under", line: string, short = false) =>
  selectionLabel({ market_key: "OU", selection, line }, short);

describe("a total of goals", () => {
  test("a line of one goal is in the singular (UX-437)", () => {
    expect([total("Over", "1.00"), total("Under", "1.00")]).toEqual([
      "Más de 1 gol",
      "Menos de 1 gol",
    ]);
    setLocale("en");
    expect([total("Over", "1"), total("Under", "1")]).toEqual(["Over 1 goal", "Under 1 goal"]);
  });

  test("any other line, in the plural", () => {
    expect(["0.5", "1.25", "1.5", "2.00", "10.5"].map((l) => total("Under", l))).toEqual([
      "Menos de 0,5 goles",
      "Menos de 1,25 goles",
      "Menos de 1,5 goles",
      "Menos de 2 goles",
      "Menos de 10,5 goles",
    ]);
  });

  test("the compact form of a board says no goals at all", () => {
    expect(total("Under", "1.00", true)).toBe("Menos 1");
  });
});

describe("a selection of a market of the catalogue, read back in a saved parlay (UX-499)", () => {
  const said = (market_key: string, selection: string, line = "0") =>
    selectionLabel({ market_key, selection, line, home: "Junior", away: "Cali" });

  test("in the words of the match's own list, never the provider's", () => {
    expect([
      said("corners_over_under.FT.match", "Over", "9.5"),
      said("corners_double_chance.FT.match", "1X"),
      said("goals_odd_even.FT.match", "Odd"),
      said("goals_btts.1H.match", "Yes"),
      said("highest_scoring_half.FT.match", "2nd Half"),
      said("half_time_full_time.FT.match", "Home/Draw"),
      said("result_1x2.1H.match", "Draw"),
      said("result_asian_handicap.1H.match", "Away", "0.5"),
    ]).toEqual([
      "Más de 9,5",
      "Junior o empate",
      "Impar",
      "Sí",
      "2.º tiempo",
      "Junior / Empate",
      "Empate",
      "Cali +0,5",
    ]);
  });

  test("an answer nobody has named goes as it is", () => {
    expect(said("shots_exact.FT.match", "Exactly 3")).toBe("Exactly 3");
    expect(said("half_time_full_time.FT.match", "Home")).toBe("Home");
  });
});

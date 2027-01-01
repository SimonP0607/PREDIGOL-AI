/// <reference types="bun" />
/** The name of a selection as a pick's card says it. */
import { afterEach, describe, expect, test } from "bun:test";
import { setLocale } from "@/lib/i18n";
import { pickAlone, pickHeading, selectionLabel } from "./markets";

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

describe("what heads a pick PrediGol gives (UX-597)", () => {
  const picked = (selection: "Home" | "Away", line: string | number, market_key = "AH") => ({
    market_key,
    selection,
    line,
    home: "Junior",
    away: "Cali",
  });

  test("a handicap that says one thing, in the words of the pick's page, with its line beside the market", () => {
    expect(
      [
        picked("Home", "-1.50"),
        picked("Away", -2.5),
        picked("Away", "-0.5"),
        picked("Home", 0.5),
      ].map(pickHeading),
    ).toEqual([
      { market: "Hándicap asiático −1,5", choice: "Junior gana por dos goles o más" },
      { market: "Hándicap asiático −2,5", choice: "Cali gana por tres goles o más" },
      { market: "Hándicap asiático −0,5", choice: "Gana Cali" },
      { market: "Hándicap asiático +0,5", choice: "Junior gana o empata" },
    ]);
    setLocale("en");
    expect(pickHeading(picked("Home", "-1.5"))).toEqual({
      market: "Asian handicap −1.5",
      choice: "Junior to win by two goals or more",
    });
  });

  test("a line that may give the stake back, or without its teams, keeps the market's notation", () => {
    expect(
      ["-1", "-0.75", "-0.25", "0", "1.5"].map((l) => pickHeading(picked("Home", l)).choice),
    ).toEqual(["Junior −1", "Junior −0,75", "Junior −0,25", "Junior 0", "Junior +1,5"]);
    expect(pickHeading(picked("Home", "-1")).market).toBe("Hándicap asiático");
    expect(pickHeading({ market_key: "AH", selection: "Home", line: "-1.5" }).market).toBe(
      "Hándicap asiático",
    );
  });

  test("any other market says what it said, and a price of the odds board keeps its notation", () => {
    expect(pickHeading({ ...picked("Home", 0, "1X2") })).toEqual({
      market: "Resultado final (1X2)",
      choice: "Gana Junior",
    });
    expect(selectionLabel(picked("Home", "-1.5"))).toBe("Junior −1,5");
    expect(pickAlone(picked("Home", "-1.5"))).toBe("Junior gana por dos goles o más");
    expect(
      pickAlone({ market_key: "corners_over_under.FT.match", selection: "Over", line: 9.5 }),
    ).toBe("Más de 9,5 córners");
  });

  test("who has more of something says it with a verb, and not the market's name again (UX-602)", () => {
    const most = (selection: "Home" | "Draw" | "Away", market = "corners_1x2.FT.match") => ({
      market_key: market,
      selection,
      line: 0,
      home: "Junior",
      away: "Cali",
    });
    expect(pickAlone(most("Home"))).toBe("Junior saca más córners");
    expect(pickAlone(most("Away", "yellow_cards_1x2.FT.match"))).toBe("Cali ve más amarillas");
    expect(pickHeading(most("Away"))).toEqual({
      market: "Más córners (1X2)",
      choice: "Cali saca más córners",
    });
    // a draw, a half and a market without its verb keep the words they had
    for (const q of [most("Draw"), most("Home", "corners_1x2.1H.match"), most("Home", "1X2")])
      expect(pickHeading(q).choice).toBe(selectionLabel(q));
    expect(selectionLabel(most("Home"))).toBe("Junior");
    setLocale("en");
    expect(pickAlone(most("Home"))).toBe("Junior to take more corners");
  });
});

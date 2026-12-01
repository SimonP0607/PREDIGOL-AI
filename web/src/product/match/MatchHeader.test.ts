/// <reference types="bun" />
/**
 * The header's referee (plan Partidos y Match Center, C3): the provider names the referee's country in English only
 * («Spain»); the reader sees it in their language («España»), and a country that cannot be named with certainty is left
 * out rather than shown in English.
 */
import { afterEach, describe, expect, test } from "bun:test";
import { setLocale } from "@/lib/i18n";
import { countryFromEnglish } from "@/product/matches/country";
import { headerForm, refereeText } from "./model";

setLocale("es");
afterEach(() => setLocale("es"));

describe("the referee's country, in the reader's language", () => {
  test("in Spanish: «(España)», never «(Spain)»", () => {
    expect(refereeText("J. Hernández Maeso", "Spain")).toBe("Árbitro: J. Hernández Maeso (España)");
    expect(refereeText("A. Taylor", "England")).toBe("Árbitro: A. Taylor (Inglaterra)");
    expect(refereeText("W. Roldán", "Colombia")).toBe("Árbitro: W. Roldán (Colombia)");
  });

  test("in English, the country in English", () => {
    setLocale("en");
    expect(refereeText("J. Hernández Maeso", "Spain")).toBe("Referee: J. Hernández Maeso (Spain)");
  });

  test("no country, or one that cannot be named with certainty: the name alone", () => {
    expect(refereeText("J. Hernández Maeso", null)).toBe("Árbitro: J. Hernández Maeso");
    expect(refereeText("J. Brooks", "John, England")).toBe("Árbitro: J. Brooks");
    expect(refereeText("X", "Atlantis")).toBe("Árbitro: X");
    expect(refereeText("X", "Unknown")).toBe("Árbitro: X");
  });

  test("the provider's own spellings: hyphens, short forms and old names", () => {
    expect(countryFromEnglish("Czech-Republic")).toBe("Chequia");
    expect(countryFromEnglish("Saudi-Arabia")).toBe("Arabia Saudí");
    expect(countryFromEnglish("USA")).toBe("Estados Unidos");
    expect(countryFromEnglish("Turkey")).toBe("Turquía");
    expect(countryFromEnglish("Scotland")).toBe("Escocia");
    expect(countryFromEnglish("  spain ")).toBe("España");
    expect(countryFromEnglish("")).toBeNull();
    expect(countryFromEnglish(undefined)).toBeNull();
  });
});

describe("the form under each team in the header (sheets P03/P11)", () => {
  const match = (id: number, day: number, result: "W" | "D" | "L") => ({
    fixture_id: id,
    kickoff_at: `2026-11-${String(day).padStart(2, "0")}T18:00:00Z`,
    opponent: "Rival",
    venue: "H" as const,
    goals_for: 1,
    goals_against: 0,
    result,
  });
  const center = {
    form: {
      status: "ok",
      data: [
        {
          side: "home",
          team: "A",
          matches: [match(1, 1, "W"), match(2, 8, "D"), match(3, 15, "L")],
        },
      ],
    },
    standings: { status: "ok", data: [{ side: "away", form: "WDLWW" }] },
  };

  test("before kick-off: the stored results, oldest first, the newest on the right", () => {
    expect(headerForm("scheduled", center, "home").map((c) => c.result)).toEqual(["W", "D", "L"]);
  });

  test("a side without stored matches falls back to the table's form string", () => {
    expect(headerForm("scheduled", center, "away").map((c) => c.result)).toHaveLength(5);
  });

  test("nothing is drawn once the match is on, when the form did not answer, or with no data", () => {
    expect(headerForm("live", center, "home")).toEqual([]);
    expect(headerForm("finished", center, "home")).toEqual([]);
    expect(
      headerForm("scheduled", { ...center, form: { status: "not_available" } }, "home"),
    ).toEqual([]);
    expect(headerForm("scheduled", null, "home")).toEqual([]);
    expect(headerForm("scheduled", undefined, "away")).toEqual([]);
  });
});

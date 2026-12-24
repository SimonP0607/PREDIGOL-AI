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

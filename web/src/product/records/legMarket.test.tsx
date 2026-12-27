/// <reference types="bun" />
/** What a selection of a parlay is of (UX-499): said when its own words do not say it. */
import { describe, expect, test } from "bun:test";
import { renderToStaticMarkup } from "react-dom/server";
import { setLocale } from "@/lib/i18n";
import { LegMarket } from "./LegMarket";

setLocale("es");
const said = (market: string) => renderToStaticMarkup(<LegMarket market={market} />);

describe("what a selection of a parlay is of", () => {
  test("a market of the catalogue says its name: «Más de 9,5» could be of anything", () => {
    expect(said("corners_over_under.FT.match")).toContain("Más/menos córners");
    expect(said("goals_odd_even.1H.match")).toContain("Goles: par o impar · 1.er tiempo");
  });

  test("the five say it themselves", () => {
    expect(["1X2", "OU", "BTTS", "AH", "DC"].map(said)).toEqual(["", "", "", "", ""]);
  });
});

/// <reference types="bun" />
/** UX-642: «Temporada» marks the better of the two, as «Cómo llegan» over it: not the one that lets in more goals or loses more. */
import { describe, expect, test } from "bun:test";
import { renderToStaticMarkup } from "react-dom/server";
import { setLocale } from "@/lib/i18n";
import type { StandingLine } from "@/lib/api/v1/types_center";
import { seasonRows } from "./model";
import { StatBars } from "./ui";

setLocale("es");

const line = (over: Partial<StandingLine>) =>
  ({
    played: 10,
    points: 20,
    goals_for: 18,
    goals_against: 8,
    wins: 6,
    draws: 2,
    losses: 2,
    ...over,
  }) as unknown as StandingLine;

/** The side whose figure is in bold, in the row of this name. */
function stands(html: string, key: string): "home" | "away" | null {
  const row = html.slice(html.indexOf(`data-stat="${key}"`)).split("</li>")[0] ?? "";
  const label = row.indexOf("text-center");
  const bold = row.indexOf("font-bold");
  return bold < 0 ? null : bold < label ? "home" : "away";
}

describe("the season of the two teams", () => {
  const html = renderToStaticMarkup(
    <StatBars
      rows={seasonRows(
        line({}),
        line({ points: 12, goals_for: 11, goals_against: 15, wins: 3, draws: 3, losses: 4 }),
      )}
    />,
  );

  test("more points, goals and victories stand out; fewer goals against and defeats too", () => {
    for (const key of ["pointsPerGame", "goalsForPerGame", "wins"])
      expect(stands(html, key)).toBe("home");
    for (const key of ["goalsAgainstPerGame", "losses"]) expect(stands(html, key)).toBe("home");
  });

  test("the draws are of neither", () => {
    expect(stands(html, "draws")).toBeNull();
  });

  test("the bars keep the size of their figures: only what stands out changes", () => {
    const row = html.slice(html.indexOf('data-stat="goalsAgainstPerGame"')).split("</li>")[0] ?? "";
    expect(row).toContain("width:100%");
    expect(row.indexOf("bg-info/45")).toBeGreaterThan(-1);
    expect(row).not.toContain("bg-primary/45");
  });
});

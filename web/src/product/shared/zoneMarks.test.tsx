/**
 * UX-326: the zone marks of a table. By the season's rules when the table says its zones were reviewed (IA-391), by the
 * provider's words otherwise (UX-325); in the Match Center's full table (láminas int-02 and P11), never on a competition's page
 * (lámina I07).
 */
import { describe, expect, test } from "bun:test";
import { renderToStaticMarkup } from "react-dom/server";
import { setLocale } from "@/lib/i18n";
import type { TableRow } from "@/lib/api/v1/types_center";
import { FullTable } from "./StandingsTable";
import { markOf, marksIn, rulesMark } from "./zoneMarkModel";

setLocale("es");

const row = (rank: number, extra: Partial<TableRow> = {}): TableRow => ({
  rank,
  team_id: 200 + rank,
  team: `Equipo ${rank}`,
  played: 16,
  wins: 6,
  draws: 4,
  losses: 6,
  goals_for: 20,
  goals_against: 20,
  points: 40 - rank,
  form: null,
  group: null,
  ...extra,
});

describe("a reviewed row's mark (IA-391)", () => {
  test("down only for the relegation places, blue for their play-off, up for any other zone", () => {
    expect(rulesMark("relegation", "relegation")).toBe("down");
    expect(rulesMark("relegation", null)).toBe("down");
    expect(rulesMark("relegation", "relegation_playoff")).toBe("playoff");
    expect(rulesMark("promotion", "playoff")).toBe("up");
    expect(rulesMark("promotion", "promotion")).toBe("up");
    expect(rulesMark("europe", "uecl")).toBe("up");
    expect(rulesMark("title", "title")).toBe("up");
    expect(rulesMark("playoff", null)).toBe("up");
    expect(rulesMark(null, "ucl")).toBeNull();
  });

  test("a reviewed table never paints the provider's words; another table paints only them", () => {
    const stale = row(17, { description: "Relegation - Championship", zone: null });
    expect(markOf(stale, true)).toBeNull();
    expect(markOf(stale, false)?.mark).toBe("down");
    const ruled = row(16, { description: null, zone: "relegation", place: "relegation_playoff" });
    expect(markOf(ruled, true)).toMatchObject({
      mark: "playoff",
      detail: "Playoff de permanencia",
      said: "Promoción o playoff de permanencia: Playoff de permanencia",
    });
    expect(markOf(ruled, false)).toBeNull();
    // the next phase of the tournament itself, with no place: its zone's words
    expect(markOf(row(4, { zone: "playoff" }), true)?.detail).toBe(
      "Clasificación a la siguiente fase",
    );
    // the provider's words stay off what a screen reader says
    expect(markOf(row(23, { description: "Relegation - National League" }), false)?.said).toBe(
      "Desciende",
    );
  });

  test("the legend names only the marks the table has, in its order", () => {
    const rows = [
      row(1, { zone: "title", place: "title" }),
      row(10),
      row(20, { zone: "relegation", place: "relegation" }),
    ];
    expect(marksIn(rows, true)).toEqual(["up", "down"]);
    expect(marksIn(rows, false)).toEqual([]);
  });
});

describe("the full table (UX-326)", () => {
  const rows = [
    row(1, { zone: "europe", place: "ucl" }),
    row(2),
    row(3, { zone: "relegation", place: "relegation" }),
  ];
  const mine = new Set([201, 203]);

  test("the Match Center's carries each row's mark and the legend of the season's rules", () => {
    const html = renderToStaticMarkup(
      <FullTable rows={rows} mine={mine} label="Premier League" marks reviewed />,
    );
    expect(html).toContain('data-mark="up"');
    expect(html).toContain('data-mark="down"');
    expect(html).toContain('aria-label="Clasifica o asciende: Champions League"');
    expect(html).toContain('data-testid="table-marks"');
    expect(html).toContain("Según el reglamento de la temporada");
  });

  test("a competition's page draws none (lámina I07)", () => {
    const html = renderToStaticMarkup(<FullTable rows={rows} mine={mine} label="Premier League" />);
    expect(html).not.toContain("data-mark");
    expect(html).not.toContain('data-testid="table-marks"');
  });
});

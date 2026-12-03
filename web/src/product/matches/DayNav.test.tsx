/// <reference types="bun" />
/** The days of «Partidos» as the sheet P01 draws them (UX-281): yesterday, today and three more, then the calendar. */
import { afterEach, beforeEach, describe, expect, test } from "bun:test";
import { renderToStaticMarkup } from "react-dom/server";
import { setLocale } from "@/lib/i18n";
import { setTimeZone } from "@/lib/time";
import { DayNav } from "./Filters";

setLocale("es");
beforeEach(() => setTimeZone("America/Bogota"));
afterEach(() => setTimeZone("UTC"));

const draw = (day: string) =>
  renderToStaticMarkup(<DayNav day={day} today="2026-12-03" onChange={() => undefined} />);

describe("the day strip of Partidos", () => {
  test("yesterday, today and the next three days, each a tile, then the calendar", () => {
    const html = draw("2026-12-03");
    expect(html.match(/data-testid="day-tile"/g)).toHaveLength(4);
    expect(html.match(/data-testid="day-today"/g)).toHaveLength(1);
    // the number of each day, in order: 2, 3, 4, 5, 6
    const numbers = [...html.matchAll(/font-extrabold leading-none[^>]*>(\d+)</g)].map((m) => m[1]);
    expect(numbers.slice(0, 5)).toEqual(["2", "3", "4", "5", "6"]);
    expect(html).toContain('type="date"');
  });

  test("today is «Hoy»; the others say their weekday and keep their whole date for a screen reader", () => {
    const html = draw("2026-12-03");
    expect(html).toContain("Hoy");
    expect(html).toContain('<span class="sr-only">');
    expect(html).toContain("mié, 2 dic");
    expect(html).toContain("dom, 6 dic");
  });

  test("the chosen day is the pressed one; a day outside the strip leaves the calendar showing it", () => {
    const inside = draw("2026-12-05");
    expect(inside.match(/aria-pressed="true"/g)).toHaveLength(1);
    const outside = draw("2026-12-20");
    expect(outside.match(/data-testid="day-tile"[^>]*>/g)!.every((t) => !t.includes("true"))).toBe(
      true,
    );
    expect(outside).toContain('value="2026-12-20"');
  });
});

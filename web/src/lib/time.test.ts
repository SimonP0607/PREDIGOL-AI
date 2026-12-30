/// <reference types="bun" />
/**
 * Times are stored in UTC and shown in the reader's zone - including across the days a
 * zone changes its clocks (DST), when a "day" has 23 or 25 hours.
 */
import { afterEach, describe, expect, test } from "bun:test";
import { readdirSync, readFileSync, statSync } from "node:fs";
import { join } from "node:path";
import { setDisplay } from "@/lib/display";
import { setLocale } from "@/lib/i18n";
import {
  dayBounds,
  dayKey,
  formatDateLong,
  formatDateTime,
  formatKickoff,
  formatKickoffInside,
  formatRelative,
  formatTime,
  hourCycle,
  isValidTimeZone,
  offsetMinutes,
  relativeDay,
  setTimeZone,
  shiftDay,
  wallClock,
  zonedInstant,
  zoneName,
} from "@/lib/time";

afterEach(() => {
  setTimeZone("UTC");
  setLocale("es");
});

describe("UTC to the reader's zone", () => {
  const kickoff = "2026-10-03T18:00:00Z";

  test("Bogotá is UTC-5 all year", () => {
    expect(formatTime(kickoff, "America/Bogota")).toBe("13:00");
    expect(offsetMinutes(Date.parse(kickoff), "America/Bogota")).toBe(-300);
    expect(offsetMinutes(Date.parse("2026-01-15T12:00:00Z"), "America/Bogota")).toBe(-300);
  });

  test("Madrid is UTC+2 in summer and UTC+1 in winter", () => {
    expect(formatTime(kickoff, "Europe/Madrid")).toBe("20:00");
    expect(formatTime("2026-12-05T18:00:00Z", "Europe/Madrid")).toBe("19:00");
  });

  test("the module zone is what formatters use by default", () => {
    setTimeZone("America/Bogota");
    expect(formatTime(kickoff)).toBe("13:00");
    setTimeZone("Not/AZone");
    expect(formatTime(kickoff)).toBe("18:00");
  });

  test("a late UTC kick-off belongs to the previous local day in the Americas", () => {
    expect(dayKey("2026-10-04T01:30:00Z", "America/Bogota")).toBe("2026-10-03");
    expect(dayKey("2026-10-04T01:30:00Z", "Europe/Madrid")).toBe("2026-10-04");
  });
});

describe("a day in full", () => {
  const today = Date.parse("2026-12-25T17:00:00Z");

  test("far from today it says its year, as the image a match is shared with (UX-503)", () => {
    const day = (iso: string) => formatDateLong(iso, "America/Bogota", today);
    expect(day("2026-12-26T12:30:00Z")).toBe("sábado, 26 de diciembre");
    // the change of year is no distance: the first matches of January, and in January the ones of December
    expect(day("2027-01-02T15:00:00Z")).toBe("sábado, 2 de enero");
    expect(
      formatDateLong("2026-12-21T20:00:00Z", "America/Bogota", Date.parse("2027-01-05T15:00:00Z")),
    ).toBe("lunes, 21 de diciembre");
    expect(day("2023-01-13T20:00:00Z")).toBe("viernes, 13 de enero de 2023");
    expect(day("2027-10-25T15:00:00Z")).toBe("lunes, 25 de octubre de 2027");
    setLocale("en");
    expect(day("2023-01-13T20:00:00Z")).toMatch(/^Friday,? 13 January 2023$/);
    expect(day("")).toBe("—");
  });
});

describe("DST", () => {
  test("Madrid's autumn change: 25 October 2026 has 25 hours", () => {
    const { from, to } = dayBounds("2026-10-25", "Europe/Madrid");
    expect(from).toBe("2026-10-24T22:00:00.000Z");
    expect(to).toBe("2026-10-25T23:00:00.000Z");
    expect((Date.parse(to) - Date.parse(from)) / 3_600_000).toBe(25);
  });

  test("Madrid's spring change: 29 March 2026 has 23 hours", () => {
    const { from, to } = dayBounds("2026-03-29", "Europe/Madrid");
    expect(from).toBe("2026-03-28T23:00:00.000Z");
    expect(to).toBe("2026-03-29T22:00:00.000Z");
  });

  test("New York falls back on 1 November 2026", () => {
    expect(formatTime("2026-11-01T05:30:00Z", "America/New_York")).toBe("01:30");
    expect(formatTime("2026-11-01T06:30:00Z", "America/New_York")).toBe("01:30");
    const { from, to } = dayBounds("2026-11-01", "America/New_York");
    expect(from).toBe("2026-11-01T04:00:00.000Z");
    expect(to).toBe("2026-11-02T05:00:00.000Z");
  });

  test("a wall-clock time converts back to the right instant on both sides of a change", () => {
    expect(new Date(zonedInstant("2026-10-24", 20, 0, "Europe/Madrid")).toISOString()).toBe(
      "2026-10-24T18:00:00.000Z",
    );
    expect(new Date(zonedInstant("2026-10-26", 20, 0, "Europe/Madrid")).toISOString()).toBe(
      "2026-10-26T19:00:00.000Z",
    );
  });

  test("Bogotá days are always 24 hours", () => {
    const { from, to } = dayBounds("2026-10-03", "America/Bogota");
    expect(from).toBe("2026-10-03T05:00:00.000Z");
    expect(to).toBe("2026-10-04T05:00:00.000Z");
  });
});

describe("days and labels", () => {
  test("shiftDay crosses months and years", () => {
    expect(shiftDay("2026-12-31", 1)).toBe("2027-01-01");
    expect(shiftDay("2026-03-01", -1)).toBe("2026-02-28");
  });

  test("today and tomorrow are the reader's, not UTC's", () => {
    const now = Date.parse("2026-10-03T23:30:00Z"); // 18:30 in Bogotá, 01:30 next day in Madrid
    expect(relativeDay("2026-10-04T01:00:00Z", "America/Bogota", now)).toBe("today");
    expect(relativeDay("2026-10-04T01:00:00Z", "Europe/Madrid", now)).toBe("today");
    expect(relativeDay("2026-10-04T20:00:00Z", "America/Bogota", now)).toBe("tomorrow");
  });

  test("kick-off labels are translated", () => {
    const now = Date.parse("2026-10-03T12:00:00Z");
    setLocale("es");
    expect(formatKickoff("2026-10-03T18:00:00Z", "Europe/Madrid", now)).toBe("Hoy 20:00");
    setLocale("en");
    expect(formatKickoff("2026-10-04T18:00:00Z", "Europe/Madrid", now)).toBe("Tomorrow 20:00");
  });

  test("inside a sentence the day is no name: «Cuota de hoy 20:00» (UX-479)", () => {
    const now = Date.parse("2026-10-03T12:00:00Z");
    const at = (iso: string) => formatKickoffInside(iso, "Europe/Madrid", now);
    setLocale("es");
    expect(at("2026-10-03T18:00:00Z")).toBe("hoy 20:00");
    expect(at("2026-10-02T18:00:00Z")).toBe("ayer 20:00");
    expect(at("2026-09-30T18:00:00Z")).toBe(
      formatKickoff("2026-09-30T18:00:00Z", "Europe/Madrid", now),
    );
    setLocale("en");
    expect(at("2026-10-04T18:00:00Z")).toBe("tomorrow 20:00");
    // a day of the week keeps the capital English gives it
    expect(at("2026-09-30T18:00:00Z")).toMatch(/^[A-Z]/);
  });

  test("what happened over a day ago goes by the reader's calendar: «ayer», not «hace 38 h» (UX-574)", () => {
    const now = Date.parse("2026-12-28T12:33:00Z"); // 07:33 in Bogotá
    setTimeZone("America/Bogota");
    setLocale("es");
    const ago = (iso: string) => formatRelative(iso, now);
    expect(ago("2026-12-27T18:00:00Z")).toBe("hace 19 h");
    expect(ago("2026-12-27T11:00:00Z")).toBe("ayer"); // 26 h, 06:00 of the day before
    expect(ago("2026-12-26T22:44:00Z")).toBe("anteayer"); // 38 h, 17:44 two days before
    expect(ago("2026-12-25T20:00:00Z")).toBe("hace 3 días"); // 65 h
    // what is to come counts down in hours for two days
    expect(ago("2026-12-29T19:00:00Z")).toBe("dentro de 30 h");
    expect(ago("2026-12-31T19:00:00Z")).toBe("dentro de 3 días");
    setLocale("en");
    expect(ago("2026-12-27T11:00:00Z")).toBe("yesterday");
  });

  test("zone names are validated", () => {
    expect(isValidTimeZone("Europe/Madrid")).toBe(true);
    expect(isValidTimeZone("Mars/Olympus")).toBe(false);
    expect(isValidTimeZone("")).toBe(false);
  });
});

describe("the zone in words (plan UX, A1, F09)", () => {
  afterEach(() => setLocale("es"));

  test("its name and offset in the reader's language, never the raw IANA id", () => {
    setLocale("es");
    const winter = "2026-01-15T12:00:00Z";
    expect(zoneName("America/Bogota", winter)).toBe("hora estándar de Colombia (GMT-5)");
    expect(zoneName("Europe/Madrid", winter)).toBe("hora estándar de Europa central (GMT+1)");
    setLocale("en");
    expect(zoneName("America/Bogota", winter)).toBe("Colombia Standard Time (GMT-5)");
    expect(zoneName("Europe/Madrid", "2026-07-15T12:00:00Z")).toBe(
      "Central European Summer Time (GMT+2)",
    );
  });

  test("just the offset where the zone has no name of its own", () => {
    setLocale("es");
    expect(zoneName("UTC", "2026-01-15T12:00:00Z")).toBe("tiempo universal coordinado (GMT+0)");
    // a fixed offset has no name: "GMT-03:00 (GMT-3)" would say it twice
    expect(zoneName("Etc/GMT+3", "2026-01-15T12:00:00Z")).toBe("GMT-3");
  });
});

// ── one formatter for an hour (plan maestro UX/UI 2026, PR-10) ─────────────────────

describe("the hour on a screen", () => {
  test("24 hours with two digits, in both languages, exactly as before", () => {
    const cases: Array<[string, string, string]> = [
      ["2026-10-03T00:05:00Z", "UTC", "00:05"],
      ["2026-10-03T09:30:00Z", "UTC", "09:30"],
      ["2026-10-03T12:00:00Z", "UTC", "12:00"],
      ["2026-10-03T18:00:00Z", "America/Bogota", "13:00"],
      ["2026-10-03T23:59:00Z", "UTC", "23:59"],
      ["2026-10-04T04:59:00Z", "America/Bogota", "23:59"],
    ];
    for (const locale of ["es", "en"] as const) {
      setLocale(locale);
      for (const [iso, zone, clock] of cases) expect(formatTime(iso, zone)).toBe(clock);
    }
    expect(hourCycle()).toBe("h23");
    expect(formatTime(null)).toBe("—");
    expect(formatTime("not a date")).toBe("—");
  });

  test("a date with its hour and a kick-off end in the same clock", () => {
    setLocale("es");
    const iso = "2026-10-03T18:00:00Z";
    expect(formatDateTime(iso, "UTC").endsWith(` ${formatTime(iso, "UTC")}`)).toBe(true);
    expect(
      formatKickoff(iso, "UTC", Date.parse("2026-10-01T00:00:00Z")).endsWith(
        ` ${formatTime(iso, "UTC")}`,
      ),
    ).toBe(true);
  });

  test("an hour of the wall is written in the reader's clock, whatever their zone (UX-515: the quiet hours were always in 24)", () => {
    setLocale("es");
    setTimeZone("Asia/Tokyo");
    expect(wallClock("22:00")).toBe("22:00");
    setDisplay({ time_format: "12h" });
    expect(wallClock("22:00")).toBe(formatTime("2026-10-03T22:00:00Z", "UTC"));
    expect(wallClock("08:00")).toMatch(/^8:00\sam$/);
    setDisplay(null);
  });

  test("it is the only one: no other file chooses a clock or writes an hour on its own", () => {
    const root = join(import.meta.dir, "..");
    const files = (dir: string): string[] =>
      readdirSync(dir).flatMap((name) => {
        const path = join(dir, name);
        if (statSync(path).isDirectory()) return name === "locales" ? [] : files(path);
        return /\.(ts|tsx)$/.test(name) && !/\.test\.tsx?$/.test(name) ? [path] : [];
      });
    const OWN_CLOCK = /hourCycle\s*:|hour12\s*:|\bhour\s*:\s*"|toLocaleTimeString\(/g;
    const offenders: string[] = [];
    for (const file of files(root)) {
      if (file.endsWith(join("lib", "time.ts"))) continue;
      for (const m of readFileSync(file, "utf8").matchAll(OWN_CLOCK))
        offenders.push(`${file}: ${m[0]}`);
    }
    expect(offenders).toEqual([]);
  });
});

describe("the reader's clock (decision 8): how an hour is written, never the hour", () => {
  test("24 hours unless they chose 12; 12 is short and never breaks in two", async () => {
    const at = "2026-11-15T19:31:00Z";
    expect(formatTime(at, "America/Bogota")).toBe("14:31");
    setDisplay({ time_format: "12h" });
    try {
      expect(formatTime(at, "America/Bogota")).toBe("2:31 pm");
      expect(formatTime("2026-11-15T05:05:00Z", "America/Bogota")).toBe("12:05 am");
    } finally {
      setDisplay(null);
    }
    expect(formatTime(at, "America/Bogota")).toBe("14:31");
  });
});

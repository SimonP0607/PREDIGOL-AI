/// <reference types="bun" />
import { afterEach, describe, expect, test } from "bun:test";
import { setLocale } from "@/lib/i18n";
import { cityOf, findTimeZones } from "./timeZones";

afterEach(() => setLocale("es"));

describe("the zone a reader looks for (UX-467, UX-473)", () => {
  const ZONES = [
    "UTC",
    "America/Argentina/Buenos_Aires",
    "America/Bogota",
    "America/Los_Angeles",
    "America/New_York",
    "Asia/Colombo",
    "Europe/Madrid",
  ];
  /** Every browser finds a city; the country, only the ones that can tell its zones. */
  const tells = Boolean(
    (new Intl.Locale("und-ES") as { getTimeZones?: () => string[] }).getTimeZones?.()?.length,
  );

  test("by its city, with its accent as a phone writes it or without it, and as it is stored", () => {
    for (const typed of ["Bogotá", "bogota", " BOGOTA ", "America/Bogota", "america bogotá"])
      expect([typed, findTimeZones(ZONES, typed)]).toEqual([typed, ["America/Bogota"]]);
    expect(findTimeZones(ZONES, "buenos aires")).toEqual(["America/Argentina/Buenos_Aires"]);
    expect(findTimeZones(ZONES, "")).toEqual(ZONES);
  });

  test("by its city as it is said in Spanish, and each one is named that way (UX-515)", () => {
    const more = [...ZONES, "Europe/London", "America/Mexico_City"];
    setLocale("es");
    expect(findTimeZones(more, "nueva york")).toEqual(["America/New_York"]);
    expect(findTimeZones(more, "londres")).toEqual(["Europe/London"]);
    expect(more.map(cityOf)).toEqual([
      "UTC",
      "Buenos Aires",
      "Bogotá",
      "Los Ángeles",
      "Nueva York",
      "Colombo",
      "Madrid",
      "Londres",
      "Ciudad de México",
    ]);
    setLocale("en");
    expect(findTimeZones(more, "london")).toEqual(["Europe/London"]);
    expect(cityOf("America/New_York")).toBe("New York");
  });

  test.if(tells)("by its country, in the reader's language, which is in no zone's name", () => {
    setLocale("es");
    expect(findTimeZones(ZONES, "España")).toEqual(["Europe/Madrid"]);
    expect(findTimeZones(ZONES, "estados unidos")).toEqual([
      "America/Los_Angeles",
      "America/New_York",
    ]);
    setLocale("en");
    expect(findTimeZones(ZONES, "Spain")).toEqual(["Europe/Madrid"]);
  });

  test("or by its name in the reader's language when no city nor country answers; nothing, when nothing does", () => {
    setLocale("es");
    expect(findTimeZones(ZONES, "Colombia")).toEqual(["America/Bogota"]);
    expect(findTimeZones(ZONES, "Pacífico")).toEqual(["America/Los_Angeles"]);
    expect(findTimeZones(ZONES, "zzqx")).toEqual([]);
  });
});

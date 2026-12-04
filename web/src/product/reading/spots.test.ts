/// <reference types="bun" />
/**
 * Second audit, Análisis: the international spot is named from the zone the provider writes on each row, never inferred.
 */
import { describe, expect, test } from "bun:test";
import { NO_SPOTS, spotMapOf, spotName } from "./spots";

describe("spotName", () => {
  test("names the competition a provider's zone refers to", () => {
    expect(spotName("Promotion - Champions League (Group Stage)")).toBe("Champions League");
    expect(spotName("Promotion - Europa League (Group Stage)")).toBe("Europa League");
    expect(spotName("Promotion - Europa Conference League (Qualification)")).toBe(
      "Conference League",
    );
    expect(spotName("Copa Libertadores - Group Stage")).toBe("Copa Libertadores");
    expect(spotName("Relegation - Championship")).toBeNull();
    expect(spotName(null)).toBeNull();
  });
});

describe("spotMapOf", () => {
  const rows = [
    { rank: 1, description: "Promotion - Champions League" },
    { rank: 2, description: "Promotion - Champions League" },
    { rank: 3, description: "Promotion - Europa League" },
    { rank: 4, description: null },
    { rank: 5, description: null },
  ];
  test("a place has its own spot; one without it looks toward the nearest above", () => {
    const m = spotMapOf(rows);
    expect(m.at(3)).toBe("Europa League");
    expect(m.at(4)).toBeNull();
    expect(m.toward(5)).toBe("Europa League");
  });
  test("a table that names none has no spots", () => {
    expect(spotMapOf([{ rank: 1, description: "Promotion" }])).toBe(NO_SPOTS);
  });
});

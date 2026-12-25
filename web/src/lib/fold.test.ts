/// <reference types="bun" />
import { describe, expect, test } from "bun:test";
import { fold, holds } from "./fold";

describe("what a reader types is found with or without its accents (UX-467)", () => {
  test("the same word, whatever its accents and case", () => {
    expect(fold("Bogotá")).toBe("bogota");
    expect(fold("CÓRNERS de São Paulo, Ñuñoa")).toBe("corners de sao paulo, nunoa");
  });

  test("a minus is the hyphen of a keyboard (UX-478)", () => {
    expect(fold("Local −0,25")).toBe("local -0,25");
    expect(holds("Local −0,25 · Visitante +0,25", "-0,25")).toBe(true);
  });

  test("every word that was typed, in any order; nothing typed, everything", () => {
    expect(holds("Más/Menos goles · 1.er tiempo", "goles mas")).toBe(true);
    expect(holds("Hándicap asiático", " handicap  asiatico ")).toBe(true);
    expect(holds("Hándicap asiático", "hándicap europeo")).toBe(false);
    expect(holds("Córners", "")).toBe(true);
    expect(holds("Córners", "   ")).toBe(true);
  });
});

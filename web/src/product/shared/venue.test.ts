import { describe, expect, it } from "bun:test";
import { setLocale } from "@/lib/i18n";
import { groundName, venueFacts, venuePlace, venueSurface } from "./venue";

describe("venue", () => {
  it("reads the name and city as sent, and only the details the provider gave", () => {
    setLocale("es");
    expect(venuePlace({ id: null, name: "Estadio X", city: null })).toBe("Estadio X");
    expect(venuePlace({ id: 1, name: "Old Trafford", city: "Manchester" })).toBe(
      "Old Trafford, Manchester",
    );
    // the provider's city carries its state, which may have the same name (UX-388)
    expect(venuePlace({ id: 2, name: "Allianz Parque", city: "São Paulo, São Paulo" })).toBe(
      "Allianz Parque, São Paulo",
    );
    expect(venuePlace({ id: 3, name: "Maracanã", city: "Rio de Janeiro, Rio de Janeiro " })).toBe(
      "Maracanã, Rio de Janeiro",
    );
    expect(venueFacts({ id: 1, name: "A", city: null })).toEqual([]);
    expect(venueFacts({ id: 1, name: "A", city: null, capacity: 40943, surface: "grass" })).toEqual(
      ["aforo 40.943", "césped"],
    );
  });

  it("says «Estadio» only of a name that does not say it (UX-558)", () => {
    const of = (name: string) => groundName(name, (n) => `Estadio ${n}`);
    expect(of("Villa Park")).toBe("Estadio Villa Park");
    expect(of("San Siro")).toBe("Estadio San Siro");
    for (const name of [
      "Estadio Atanasio Girardot",
      "Estádio do Dragão",
      "Emirates Stadium",
      "Stadion Kanjuruhan",
      "Stade Vélodrome",
      "Şükrü Saracoğlu Stadyumu",
      "Allianz Arena",
    ])
      expect(of(name)).toBe(name);
  });

  it("translates the provider's surface and keeps an unknown one as sent", () => {
    setLocale("en");
    expect(venueSurface("artificial turf")).toBe("artificial turf");
    expect(venueSurface("Artificial Turf")).toBe("artificial turf");
    setLocale("es");
    expect(venueSurface("Artificial turf")).toBe("césped artificial");
    expect(venueSurface("hybrid grass")).toBe("hybrid grass");
    expect(venueSurface(null)).toBeNull();
  });
});

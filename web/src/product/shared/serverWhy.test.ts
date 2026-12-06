/** IA-296: a pick without usable statistics keeps its place and says the data do not reach to explain it. */
import { describe, expect, test } from "bun:test";
import { setLocale } from "@/lib/i18n";
import { serverWhy } from "./serverWhy";

describe("Intelligence's short why", () => {
  test("as it comes, in the reader's language", () => {
    setLocale("es");
    expect(serverWhy({ verdict: "explicable", es: "Gana en casa.", en: "Wins at home." })).toBe(
      "Gana en casa.",
    );
    setLocale("en");
    expect(serverWhy({ verdict: "explicable", es: "Gana en casa.", en: "Wins at home." })).toBe(
      "Wins at home.",
    );
    setLocale("es");
    expect(serverWhy(null)).toBeNull();
  });

  test("no usable statistics: never «nothing backs it», the data do not reach", () => {
    setLocale("es");
    expect(
      serverWhy({ verdict: "sin_respaldo", es: "Nada la respalda.", no_statistics: true }),
    ).toBe("Datos insuficientes para explicar esta selección.");
    expect(serverWhy({ verdict: null, es: null, no_statistics: true })).toBe(
      "Datos insuficientes para explicar esta selección.",
    );
    // with statistics, an explicable why still reads as it comes
    expect(serverWhy({ verdict: "explicable", es: "Gana en casa.", no_statistics: false })).toBe(
      "Gana en casa.",
    );
  });
});

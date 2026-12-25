/// <reference types="bun" />
/**
 * The sentence under a lost parlay counts the legs it missed (UX-479). Counting the ones it got right, a parlay with one leg lost
 * and two still to play read «Acertó 0 de 3», and a returned leg passed as right. And a parlay's states agree with «parlay».
 */
import { afterEach, describe, expect, test } from "bun:test";
import { renderToStaticMarkup } from "react-dom/server";
import { setLocale, t } from "@/lib/i18n";
import type { UserParlay, UserParlayLeg } from "@/lib/api/v1/types_records";
import { LostNote } from "./parlayHistory";

afterEach(() => setLocale("es"));

const lost = (...states: Array<UserParlayLeg["status"]>) =>
  ({
    status: "LOST",
    legs: states.map((status, i) => ({ leg_no: i + 1, status })),
  }) as unknown as UserParlay;
const words = (p: UserParlay) =>
  renderToStaticMarkup(<LostNote parlay={p} />).replace(/<[^>]+>/g, " ");

describe("the sentence under a lost parlay", () => {
  test("one leg lost and two still to play", () => {
    setLocale("es");
    expect(words(lost("LOSS", "PENDING", "PENDING"))).toContain("Falló 1 de 3.");
  });

  test("a returned leg is neither right nor missed", () => {
    setLocale("es");
    expect(words(lost("WIN", "LOSS", "PUSH"))).toContain("Falló 1 de 3.");
    expect(words(lost("WIN", "HALF_LOSS", "LOSS", "WIN"))).toContain("Falló 2 de 4.");
  });

  test("in English, and nothing under a parlay that was not lost", () => {
    setLocale("en");
    expect(words(lost("LOSS", "WIN"))).toContain("It missed 1 of 2.");
    expect(renderToStaticMarkup(<LostNote parlay={{ ...lost("WIN"), status: "WON" }} />)).toBe("");
  });
});

test("the states of a parlay agree with «el parlay», as its legs do", () => {
  setLocale("es");
  expect(["READY", "WON", "LOST", "VOID"].map((s) => t(`records.parlayStatus.${s}`))).toEqual([
    "Listo",
    "Ganado",
    "Perdido",
    "Anulado",
  ]);
});

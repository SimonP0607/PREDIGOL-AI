/// <reference types="bun" />
/**
 * The sentence under a lost parlay (sheet L05, UX-479): how many legs it got right, never counting one given back; and while some
 * are still to play, how many it missed - one lost and two to play read «Acertó 0 de 3». And a parlay's states agree with «parlay».
 */
import { afterEach, describe, expect, test } from "bun:test";
import { renderToStaticMarkup } from "react-dom/server";
import { setLocale, t } from "@/lib/i18n";
import type { UserParlay, UserParlayLeg } from "@/lib/api/v1/types_records";
import { ParlayStatusBadge } from "./Badges";
import { LegProgress, LostNote } from "./parlayHistory";

afterEach(() => setLocale("es"));

const legs = (...states: Array<UserParlayLeg["status"]>) =>
  states.map((status, i) => ({ leg_no: i + 1, status }));
const lost = (...states: Array<UserParlayLeg["status"]>) =>
  ({ status: "LOST", legs: legs(...states) }) as unknown as UserParlay;
const words = (p: UserParlay) =>
  renderToStaticMarkup(<LostNote parlay={p} />).replace(/<[^>]+>/g, " ");

describe("the sentence under a lost parlay", () => {
  test("every leg played: how many it got right; one given back is not one of them", () => {
    setLocale("es");
    expect(words(lost("WIN", "WIN", "LOSS", "WIN"))).toContain("Acertó 3 de 4.");
    expect(words(lost("WIN", "LOSS", "PUSH"))).toContain("Acertó 1 de 3.");
  });

  test("one lost and two still to play: how many it missed", () => {
    setLocale("es");
    expect(words(lost("LOSS", "PENDING", "PENDING"))).toContain("Falló 1 de 3.");
    setLocale("en");
    expect(words(lost("LOSS", "PENDING"))).toContain("It missed 1 of 2.");
  });

  test("nothing under a parlay that was not lost", () => {
    expect(renderToStaticMarkup(<LostNote parlay={{ ...lost("WIN"), status: "WON" }} />)).toBe("");
  });
});

test("a pending parlay's progress: a leg given back is neither green nor counted", () => {
  setLocale("es");
  const html = renderToStaticMarkup(
    <LegProgress
      parlay={{ status: "ACTIVE", legs: legs("WIN", "VOID", "PENDING") } as unknown as UserParlay}
    />,
  );
  expect(html).toContain("1 de 3");
  expect(html.match(/bg-positive/g)).toHaveLength(1);
  expect(html.match(/bg-info/g)).toHaveLength(1);
});

test("a parlay's states are the words of sheet L05, each result with its icon", () => {
  setLocale("es");
  const states = ["READY", "ACTIVE", "WON", "LOST", "VOID"] as const;
  expect(states.map((s) => t(`records.parlayStatus.${s}`))).toEqual([
    "Pendiente",
    "En juego",
    "Ganado",
    "Perdido",
    "Anulado",
  ]);
  expect(renderToStaticMarkup(<ParlayStatusBadge status="LOST" />)).toContain("<svg");
  expect(renderToStaticMarkup(<ParlayStatusBadge status="ACTIVE" />)).not.toContain("<svg");
});

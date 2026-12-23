/// <reference types="bun" />
/**
 * UX-397, lámina P18 (the owner's yes of 23-dec-2026): what a tie decides, under its round in the match's header («Decide…», «Decidía…»);
 * a final names its champion («Campeón: Once Caldas · en penaltis»), never one who «pasa»; and the list of the day says what the match
 * is for. Only what the competition's rules say (`round_name`, IA-504 and IA-519): the cases are matches as production served them.
 */
import { afterEach, describe, expect, test } from "bun:test";
import { setLocale } from "@/lib/i18n";
import type { RoundName } from "@/lib/api/v1/types";
import type { MatchTie, TieOutcome } from "@/lib/api/v1/types_center";
import { roundDecides } from "@/product/shared/rounds";
import type { Phase } from "./model";
import { decidesText, tieView } from "./tie";

setLocale("es");
afterEach(() => setLocale("es"));

const EMIR: RoundName = {
  es: "Ronda preliminar",
  en: "Preliminary round",
  decides_es: "quién juega los octavos de final",
  decides_en: "who plays in the round of 16",
  decides: "advance",
};
const COLOMBIA: RoundName = {
  es: "Final",
  en: "Final",
  decides_es: "el título, que da una plaza en la Copa Sudamericana 2027",
  decides_en: "the title, which gives a place in the 2027 Copa Sudamericana",
  decides: "title",
};
/** The MLS Cup, the A-League's grand final, the Primera B's Clausura: the code alone. */
const MLS: RoundName = {
  es: "Final de la MLS Cup",
  en: "MLS Cup Final",
  decides_es: null,
  decides_en: null,
  decides: "title",
};
/** The FA Cup's third round: a name and nothing more. */
const FA_CUP: RoundName = {
  es: "Tercera ronda",
  en: "Third round",
  decides_es: null,
  decides_en: null,
  decides: null,
};

function tie(over: Partial<MatchTie> = {}): MatchTie {
  return {
    format: "two_legged",
    state: "decided",
    leg: 2,
    legs: 2,
    played: 2,
    aggregate_before: { home: 0, away: 1 },
    aggregate: { home: 1, away: 1 },
    outcome: won(),
    legs_list: [],
    ...over,
  };
}

function won(over: Partial<TieOutcome> = {}): TieOutcome {
  return {
    winner: "home",
    decided_by: "penalties",
    shootout: { home: 4, away: 3 },
    contradicted: false,
    ...over,
  };
}

const NAMES = { home: "Once Caldas", away: "América de Cali" };

describe("«Decide…», under the round", () => {
  test("before the match and while it is played, in the words of its rules", () => {
    const m = { round_name: EMIR };
    expect(decidesText(m, "scheduled", null)).toBe("Decide quién juega los octavos de final");
    expect(decidesText(m, "live", null)).toBe("Decide quién juega los octavos de final");
    expect(decidesText(m, "postponed", null)).toBe("Decide quién juega los octavos de final");
  });

  test("«Decidía…» once the tie is over; the first leg of an open tie still decides", () => {
    const m = { round_name: COLOMBIA };
    const what = "el título, que da una plaza en la Copa Sudamericana 2027";
    expect(decidesText(m, "finished", tie())).toBe(`Decidía ${what}`);
    const open = tie({ leg: 1, played: 1, state: "in_progress", outcome: null });
    expect(decidesText(m, "finished", open)).toBe(`Decide ${what}`);
    // the first leg's page, once the second has been played
    expect(decidesText(m, "finished", tie({ leg: 1 }))).toBe(`Decidía ${what}`);
    // Bari – Südtirol: both legs played, and the goals do not say who stays up
    expect(decidesText(m, "finished", tie({ state: "unresolved", outcome: null }))).toBe(
      `Decidía ${what}`,
    );
    expect(decidesText(m, "finished", null)).toBe(`Decidía ${what}`);
  });

  test("a final with its code alone decides the title; a round whose rules say nothing, nothing", () => {
    expect(decidesText({ round_name: MLS }, "scheduled", null)).toBe("Decide el título");
    expect(decidesText({ round_name: MLS }, "finished", null)).toBe("Decidía el título");
    expect(decidesText({ round_name: FA_CUP }, "scheduled", null)).toBeNull();
    expect(decidesText({ round_name: null }, "scheduled", null)).toBeNull();
    expect(decidesText({}, "scheduled", null)).toBeNull();
    // an older API sends no code: the words still say it
    const { decides: _code, ...older } = EMIR;
    expect(roundDecides({ round_name: older })).toBe("quién juega los octavos de final");
  });

  test("nothing for a match that will not be played as it was", () => {
    for (const phase of ["cancelled", "abandoned", "not_played"] satisfies Phase[])
      expect(decidesText({ round_name: COLOMBIA }, phase, null)).toBeNull();
  });

  test("in English", () => {
    setLocale("en");
    expect(decidesText({ round_name: EMIR }, "scheduled", null)).toBe(
      "Decides who plays in the round of 16",
    );
    expect(decidesText({ round_name: COLOMBIA }, "finished", tie())).toBe(
      "Decided the title, which gives a place in the 2027 Copa Sudamericana",
    );
    expect(decidesText({ round_name: MLS }, "scheduled", null)).toBe("Decides the title");
  });
});

describe("the champion of a final", () => {
  const outcome = (
    t: MatchTie,
    decides: RoundName["decides"],
    phase: Phase = "finished",
    last: boolean | null = null,
  ) =>
    tieView(t, phase, { home: 1, away: 0 }, NAMES, { ...FA_CUP, decides, last } as RoundName)
      ?.outcome ?? null;

  test("«Campeón: X», and how, instead of «Pasa X»", () => {
    expect(outcome(tie(), "title")).toBe("Campeón: Once Caldas · en penaltis");
    expect(outcome(tie(), "advance")).toBe("Pasa Once Caldas · en penaltis");
    expect(outcome(tie(), null)).toBe("Pasa Once Caldas · en penaltis");
    expect(outcome(tie({ outcome: won({ decided_by: "aggregate" }) }), "title")).toBe(
      "Campeón: Once Caldas · por el global",
    );
  });

  test("a final of one match names him too: only its score said it before", () => {
    const single = tie({
      format: "single",
      leg: 1,
      legs: 1,
      played: 1,
      aggregate: null,
      aggregate_before: null,
      outcome: won({ winner: "away", decided_by: "normal_time", shootout: null }),
    });
    expect(outcome(single, "title")).toBe("Campeón: América de Cali");
    expect(outcome(single, "promotion")).toBeNull();
    expect(outcome(single, null)).toBeNull();
    // UX-403: the final of a play-off gives the place; a semi-final of the same play-off does not (`last`, IA-526)
    expect(outcome(single, "promotion", "finished", true)).toBe("Asciende: América de Cali");
    expect(outcome(single, "promotion", "finished", false)).toBeNull();
    expect(outcome(single, "stay_up", "finished", true)).toBe("Se salva: América de Cali");
    expect(outcome(single, "place", "finished", true)).toBe("Se lleva la plaza: América de Cali");
    // the match for the third place: its round and its score say it
    expect(outcome(single, "position", "finished", true)).toBeNull();
  });

  test("UX-403: the last tie of a play-off over two legs, and one with another round behind it", () => {
    expect(outcome(tie(), "promotion", "finished", true)).toBe(
      "Asciende: Once Caldas · en penaltis",
    );
    expect(outcome(tie(), "stay_up", "finished", true)).toBe("Se salva: Once Caldas · en penaltis");
    expect(outcome(tie(), "promotion", "finished", false)).toBe("Pasa Once Caldas · en penaltis");
    // nobody said whether anything comes after it: no place is given
    expect(outcome(tie(), "promotion")).toBe("Pasa Once Caldas · en penaltis");
    // nor does anybody «pasa» in the last tie for a place («Playoff por una plaza en la Premier League rusa») or for a position
    expect(outcome(tie(), "place", "finished", true)).toBe(
      "Se lleva la plaza: Once Caldas · en penaltis",
    );
    expect(outcome(tie(), "place", "finished", false)).toBe("Pasa Once Caldas · en penaltis");
    expect(outcome(tie(), "position", "finished", true)).toBe(
      "Se lleva el puesto: Once Caldas · en penaltis",
    );
    expect(outcome(tie(), "advance", "finished", true)).toBe("Pasa Once Caldas · en penaltis");
    expect(outcome(tie(), "promotion", "live", true)).toBeNull();
    const contradicted = tie({ outcome: won({ contradicted: true }) });
    expect(outcome(contradicted, "promotion", "finished", true)).toBeNull();
  });

  test("nobody is champion before the end, nor when what came after contradicts it", () => {
    expect(outcome(tie(), "title", "scheduled")).toBeNull();
    expect(outcome(tie(), "title", "live")).toBeNull();
    expect(outcome(tie({ outcome: null }), "title")).toBeNull();
    expect(outcome(tie({ outcome: won({ contradicted: true }) }), "title")).toBeNull();
  });

  test("in English", () => {
    setLocale("en");
    expect(outcome(tie(), "title")).toBe("Champions: Once Caldas · on penalties");
    expect(outcome(tie(), "promotion", "finished", true)).toBe(
      "Promoted: Once Caldas · on penalties",
    );
    expect(outcome(tie(), "stay_up", "finished", true)).toBe("Stay up: Once Caldas · on penalties");
    expect(outcome(tie(), "place", "finished", true)).toBe(
      "Place goes to: Once Caldas · on penalties",
    );
    expect(outcome(tie(), "position", "finished", true)).toBe(
      "Position goes to: Once Caldas · on penalties",
    );
  });
});

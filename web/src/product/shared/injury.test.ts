/// <reference types="bun" />
/** Why a player is out, in the reader's words (owner's decision of 21-dic; UX-342). */
import { describe, expect, test } from "bun:test";
import { setLocale } from "@/lib/i18n";
import { currentAbsence, injuryHistory, injuryLabel, readInjury } from "./injury";

describe("the provider's reason, said in the reader's words", () => {
  test("a part of the body, a bare part, two parts and a word (the texts seen in production on 21-dic)", () => {
    setLocale("es");
    expect(injuryLabel("Ankle Injury")).toBe("Lesión de tobillo");
    expect(injuryLabel("Hamstring")).toBe("Lesión de isquiotibiales");
    expect(injuryLabel("Hip/Thigh Injury")).toBe("Lesión de cadera o muslo");
    expect(injuryLabel("Muscle Injury")).toBe("Lesión muscular");
    expect(injuryLabel("Knock")).toBe("Golpe");
    expect(injuryLabel("Health problems")).toBe("Enfermedad");
    expect(injuryLabel("Yellow Cards")).toBe("Sanción por amarillas");
    setLocale("en");
    expect(injuryLabel("Knee Injury")).toBe("Knee injury");
    setLocale("es");
  });

  test("an unknown text is shown as the provider wrote it, never guessed; nothing for nothing", () => {
    expect(readInjury("Fractured metatarsal")).toEqual({
      kind: "raw",
      text: "Fractured metatarsal",
    });
    expect(injuryLabel("Fractured metatarsal")).toBe("Fractured metatarsal");
    expect(injuryLabel(null)).toBeNull();
    expect(injuryLabel("  ")).toBeNull();
  });
});

describe("whether he is out now", () => {
  const now = Date.parse("2026-12-21T12:00:00Z");

  test("the first absence of a match still to come, with the open injury's dates", () => {
    const out = currentAbsence(
      [
        { kickoff_at: "2026-12-14T15:00:00Z", type: "Missing Fixture", reason: "Knock" },
        { kickoff_at: "2026-12-27T15:00:00Z", type: "Questionable", reason: "Ankle Injury" },
        { kickoff_at: "2026-12-23T19:00:00Z", type: "Missing Fixture", reason: "Ankle Injury" },
      ],
      [{ type: "Ankle Injury", start: "2026-12-10", end: "2026-12-30" }],
      now,
    );
    expect(out).toEqual({
      state: "out",
      reason: "Ankle Injury",
      fixtureAt: "2026-12-23T19:00:00Z",
      since: "2026-12-10",
      until: "2026-12-30",
    });
  });

  test("«Questionable» is a doubt; an open injury alone is out; nothing on record says nothing (never «Apto»)", () => {
    expect(
      currentAbsence(
        [{ kickoff_at: "2026-12-22T15:00:00Z", type: "Questionable", reason: "Knee Injury" }],
        [],
        now,
      )?.state,
    ).toBe("doubt");
    expect(
      currentAbsence([], [{ type: "Illness", start: "2026-12-19", end: null }], now),
    ).toMatchObject({
      state: "out",
      reason: "Illness",
      until: null,
    });
    expect(
      currentAbsence([], [{ type: "Knock", start: "2026-11-01", end: "2026-11-10" }], now),
    ).toBeNull();
    expect(currentAbsence([], [], now)).toBeNull();
  });

  test("the history, newest first", () => {
    const rows = injuryHistory([
      { type: "Knock", start: "2025-03-01", end: "2025-03-08" },
      { type: null, start: "2026-01-01", end: null },
      { type: "Knee Injury", start: "2026-02-01", end: "2026-04-01" },
    ]);
    expect(rows.map((r) => r.type)).toEqual(["Knee Injury", "Knock"]);
  });
});

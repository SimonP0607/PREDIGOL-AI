/// <reference types="bun" />
/** Why a player is out, in the reader's words (owner's decision of 21-dic; UX-342), and only while he is out (UX-343). */
import { describe, expect, test } from "bun:test";
import { setLocale } from "@/lib/i18n";
import es from "@/locales/es/matchsheets.json";
import { currentAbsence, injuryHistory, injuryLabel, readInjury } from "./injury";

/** Every reason the provider wrote for the squads read in production on 21-dic and for the 452 matches read on 23-dic (UX-410, UX-411). */
const SEEN = [
  "ACL Knee Injury",
  "Abdominal Strain",
  "Achilles Strain",
  "Achilles Tendon Injury",
  "Achilles Tendon Problems",
  "Ankle Injury",
  "Ankle problems",
  "Ankle/Foot Injury",
  "Appendicitis",
  "Arm Injury",
  "Back Bruise",
  "Back Injury",
  "Broken Ankle",
  "Broken Finger",
  "Broken Foot",
  "Broken Leg",
  "Bruise on the knee",
  "Calf Injury",
  "Calf/Shin Injury",
  "Chest Injury",
  "Coach's Decision",
  "Concussion",
  "Contusion",
  "Cruciate Ligament Rupture",
  "Dead Leg",
  "Elbow Injury",
  "Face Injury",
  "Facial Injury",
  "Finger Injury",
  "Fitness",
  "Foot Injury",
  "Gashed Leg",
  "Gluteal Strain",
  "Groin Injury",
  "Hamstring",
  "Hamstring Injury",
  "Hamstring Muscle Injury",
  "Hand Injury",
  "Head Injury",
  "Health problems",
  "Heel Injury",
  "Hernia",
  "Hip Injury",
  "Hip/Thigh Injury",
  "Illness",
  "Inactive",
  "Injured Doubtful",
  "Injury",
  "International duty",
  "Jumpers Knee",
  "Knee Injury",
  "Knock",
  "LCL Knee Injury",
  "Lacking Match Fitness",
  "Leg Injury",
  "Loan agreement",
  "Lower Back Injury",
  "Lower-Body Injury",
  "MCL Knee Injury",
  "Medical Condition",
  "Muscle Bruise",
  "Muscle Injury",
  "National selection",
  "Neck Injury",
  "Personal Reasons",
  "Red Card",
  "Red card Suspended",
  "Rest",
  "Rib Injury",
  "Ribs Injury",
  "Shoulder injury",
  "Sprained Ankle",
  "Stomach Disorder",
  "Suspended",
  "Suspension",
  "Tendon Irritation",
  "Tendonitis",
  "Thigh Injury",
  "Thigh Problems",
  "Toe Injury",
  "Tonsillitis",
  "Transfer negotiations",
  "Unknown",
  "Virus",
  "Wound",
  "Yellow Card",
  "Yellow Cards",
  "injured",
  "Broken calfbone",
  "Broken Collarbone",
  "Broken Fibula",
  "Broken jawbone",
  "Broken Nose",
  "Broken Shinbone",
  "Broken Toe",
  "Disciplinary Reasons",
  "Doping",
  "Escape Clause",
  "Eye Injury",
  "Knee Injury - ACL",
  "Operation",
  "Pelvis Injury",
  "Surgery",
  "Tooth Injury",
];

describe("the provider's reason, said in the reader's words", () => {
  test("every reason seen in production is said in Spanish and in English, none left as a key", () => {
    for (const locale of ["es", "en"] as const) {
      setLocale(locale);
      for (const raw of SEEN) {
        expect(readInjury(raw)?.kind).not.toBe("raw");
        const said = injuryLabel(raw) ?? "";
        expect(said).not.toContain("matchsheets");
        expect(said).not.toContain("{");
        expect(said.charAt(0)).toBe(said.charAt(0).toUpperCase());
      }
    }
    setLocale("es");
  });

  test("a part of the body, what happened to it, two parts and a phrase", () => {
    setLocale("es");
    expect(injuryLabel("Ankle Injury")).toBe("Lesión de tobillo");
    expect(injuryLabel("Hamstring")).toBe("Lesión de isquiotibiales");
    expect(injuryLabel("Hip/Thigh Injury")).toBe("Lesión de cadera o muslo");
    expect(injuryLabel("Sprained Ankle")).toBe("Esguince en el tobillo");
    expect(injuryLabel("Thigh Problems")).toBe("Molestias en el muslo");
    expect(injuryLabel("Bruise on the knee")).toBe("Contusión en la rodilla");
    expect(injuryLabel("Abdominal Strain")).toBe("Distensión en el abdomen");
    expect(injuryLabel("Broken Leg")).toBe("Fractura en la pierna");
    expect(injuryLabel("Achilles Tendon Injury")).toBe("Lesión del tendón de Aquiles");
    expect(injuryLabel("Muscle Injury")).toBe("Lesión muscular");
    expect(injuryLabel("Jumpers knee")).toBe("Tendinitis rotuliana");
    expect(injuryLabel("Knock")).toBe("Golpe");
    expect(injuryLabel("Health problems")).toBe("Problemas de salud");
    expect(injuryLabel("Coach’s decision")).toBe("Decisión técnica");
    setLocale("en");
    expect(injuryLabel("Knee Injury")).toBe("Knee injury");
    expect(injuryLabel("Sprained ankle")).toBe("Sprained ankle");
    setLocale("es");
  });

  test("the bones, and what is no injury at all (UX-411)", () => {
    setLocale("es");
    expect(injuryLabel("Broken Collarbone")).toBe("Fractura en la clavícula");
    expect(injuryLabel("Broken Nose")).toBe("Fractura en la nariz");
    expect(injuryLabel("Broken Fibula")).toBe("Fractura en el peroné");
    expect(injuryLabel("Broken calfbone")).toBe("Fractura en el peroné");
    expect(injuryLabel("Broken Shinbone")).toBe("Fractura en la tibia");
    expect(injuryLabel("Broken jawbone")).toBe("Fractura en la mandíbula");
    expect(injuryLabel("Pelvis Injury")).toBe("Lesión de pelvis");
    expect(injuryLabel("Eye injury")).toBe("Lesión en un ojo");
    expect(injuryLabel("Tooth Injury")).toBe("Lesión dental");
    expect(injuryLabel("Operation")).toBe("Operación");
    expect(injuryLabel("Disciplinary Reasons")).toBe("Motivos disciplinarios");
    expect(injuryLabel("Doping")).toBe("Suspensión por dopaje");
    expect(injuryLabel("Escape Clause")).toBe("Cláusula de su contrato");
  });

  test("the ligament after the part or before it is the same injury (UX-410)", () => {
    setLocale("es");
    expect(injuryLabel("Knee Injury - ACL")).toBe("Lesión del ligamento cruzado anterior");
    expect(injuryLabel("Knee Injury - ACL")).toBe(injuryLabel("ACL Knee Injury"));
    expect(injuryLabel("Knee Injury - Something")).toBe("Knee Injury - Something");
  });

  test("an unknown text is shown as the provider wrote it, never guessed; nothing for nothing", () => {
    expect(readInjury("Fractured metatarsal")).toEqual({
      kind: "raw",
      text: "Fractured metatarsal",
    });
    expect(injuryLabel("Knee/Something Injury")).toBe("Knee/Something Injury");
    expect(injuryLabel(null)).toBeNull();
    expect(injuryLabel("  ")).toBeNull();
  });

  test("every part has its bare form and the one with its article", () => {
    expect(Object.keys(es.injury.at).sort()).toEqual(Object.keys(es.injury.part).sort());
  });
});

describe("whether he is out NOW: only what the provider says of now (UX-343)", () => {
  const now = Date.parse("2026-12-22T00:30:00Z");
  const miss = (kickoff_at: string, reason: string, type = "Missing Fixture") => ({
    kickoff_at,
    type,
    reason,
  });

  test("an old period the provider never closed says nothing (R. Cherki played 84 minutes on 19-dic)", () => {
    const sidelined = [
      { type: "Thigh Injury", start: "2025-08-30", end: null },
      { type: "Rest", start: "2025-08-15", end: null },
      { type: "Illness", start: "2026-12-05", end: null },
    ];
    const absences = [
      miss("2026-12-08T20:00:00Z", "Illness", "Questionable"),
      miss("2025-10-01T19:00:00Z", "Thigh Injury"),
    ];
    expect(currentAbsence(absences, sidelined, ["2026-12-19T15:00:00Z"], now)).toBeNull();
    // nor when we have no match of his to compare with
    expect(currentAbsence([], sidelined, [], now)).toBeNull();
  });

  test("the first match to come he misses, since the day he got hurt (K. Mitoma)", () => {
    const out = currentAbsence(
      [
        miss("2026-12-29T19:30:00Z", "Hamstring Injury"),
        miss("2026-12-26T15:00:00Z", "Hamstring Injury"),
        miss("2026-05-17T15:00:00Z", "Hamstring Injury"),
      ],
      [{ type: "Hamstring Injury", start: "2026-05-09", end: null }],
      ["2026-05-02T14:00:00Z", "2026-05-09T14:00:00Z"],
      now,
    );
    expect(out).toEqual({
      state: "out",
      reason: "Hamstring Injury",
      fixtureAt: "2026-12-26T15:00:00Z",
      since: "2026-05-09",
      until: null,
    });
  });

  test("no «desde» from a period he has played after, or of another injury (O. Azeez)", () => {
    const out = currentAbsence(
      [miss("2026-12-26T15:00:00Z", "Abdominal Strain")],
      [
        { type: "Abdominal Strain", start: "2026-08-16", end: null },
        { type: "Ankle Injury", start: "2026-12-10", end: null },
      ],
      ["2026-12-02T19:30:00Z"],
      now,
    );
    expect(out).toMatchObject({
      state: "out",
      reason: "Abdominal Strain",
      since: null,
      until: null,
    });
  });

  test("the two lists write the same injury in two ways: the period still says since when (UX-410)", () => {
    const out = currentAbsence(
      [miss("2026-12-26T15:00:00Z", "Knee Injury - ACL")],
      [{ type: "ACL Knee Injury", start: "2026-09-01", end: null }],
      ["2026-08-30T14:00:00Z"],
      now,
    );
    expect(out).toMatchObject({ state: "out", since: "2026-09-01" });
  });

  test("«Questionable» is a doubt", () => {
    expect(
      currentAbsence([miss("2026-12-23T15:00:00Z", "Knee Injury", "Questionable")], [], [], now)
        ?.state,
    ).toBe("doubt");
  });

  test("an absence of a match far away (a postponed one keeps the old absence) does not say he is out now", () => {
    expect(
      currentAbsence([miss("2027-02-17T19:45:00Z", "Knock")], [], ["2026-12-20T15:00:00Z"], now),
    ).toBeNull();
  });

  test("a full list of matches to come: out, and no match is named (the nearest fell off the list)", () => {
    const season = Array.from({ length: 25 }, (_, i) =>
      miss(new Date(now + (30 + i * 5) * 864e5).toISOString(), "Knee Injury"),
    );
    expect(currentAbsence(season, [], ["2026-08-20T15:00:00Z"], now)).toMatchObject({
      state: "out",
      reason: "Knee Injury",
      fixtureAt: null,
    });
  });

  test("a period with an end still to come counts only when he has not played since it began", () => {
    const period = [{ type: "Illness", start: "2026-12-15", end: "2027-01-10" }];
    expect(currentAbsence([], period, ["2026-12-13T15:00:00Z"], now)).toEqual({
      state: "out",
      reason: "Illness",
      fixtureAt: null,
      since: "2026-12-15",
      until: "2027-01-10",
    });
    expect(currentAbsence([], period, ["2026-12-20T15:00:00Z"], now)).toBeNull();
  });

  test("nothing on record says nothing: «Apto» is never claimed", () => {
    expect(currentAbsence([], [], [], now)).toBeNull();
    expect(
      currentAbsence([], [{ type: "Knock", start: "2026-11-01", end: "2026-11-10" }], [], now),
    ).toBeNull();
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

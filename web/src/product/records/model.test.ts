import { describe, expect, test } from "bun:test";
import { hasKey } from "@/lib/i18n";
import {
  dependencyOf,
  hasStarted,
  inHundreds,
  isQuarterLine,
  normLine,
  byMatch,
  parseSlip,
  resultTone,
  selectionKey,
  sharedTeamHint,
  slipEstimate,
  slipOdds,
  slipProbability,
  slipReduce,
  toProbability,
  undoOf,
  MAX_SLIP_LEGS,
  UNDO_MS,
  type SlipLeg,
} from "./model";

function leg(
  fixture: number,
  selection = "Home",
  odds: string | null = "2.00",
): Omit<SlipLeg, "key"> {
  return {
    fixture_id: fixture,
    market_key: "1X2",
    selection,
    line: "0",
    home: `H${fixture}`,
    away: `A${fixture}`,
    kickoff_at: "2032-08-01T18:00:00Z",
    odds,
    bookmaker: "Book",
  };
}

/** A leg as the summary reads it: its teams and PrediGol's probability. */
function teams(home: string, away: string, p_model: string | null = null) {
  return { home, away, p_model };
}

describe("selections", () => {
  test("lines compare as numbers", () => {
    expect(normLine("2.50")).toBe("2.5");
    expect(normLine("0.00")).toBe("0");
    expect(normLine(-0.75)).toBe("-0.75");
    expect(selectionKey({ fixture_id: 1, market_key: "OU", selection: "Over", line: "2.50" })).toBe(
      selectionKey({ fixture_id: 1, market_key: "OU", selection: "Over", line: 2.5 }),
    );
  });

  test("quarter lines", () => {
    expect(isQuarterLine("-0.25")).toBe(true);
    expect(isQuarterLine("2.75")).toBe(true);
    expect(isQuarterLine("2.5")).toBe(false);
    expect(isQuarterLine(0)).toBe(false);
  });

  test("tones", () => {
    expect(resultTone("HALF_WIN")).toBe("win");
    expect(resultTone("PUSH")).toBe("neutral");
    expect(resultTone("PENDING")).toBe("pending");
  });

  test("a match has started at kick-off or once it is no longer scheduled", () => {
    const at = Date.parse("2032-08-01T18:00:00Z");
    expect(hasStarted({ kickoff_at: "2032-08-01T18:00:00Z" }, at - 1)).toBe(false);
    expect(hasStarted({ kickoff_at: "2032-08-01T18:00:00Z" }, at)).toBe(true);
    expect(
      hasStarted({ kickoff_at: "2032-08-01T18:00:00Z", status_group: "live" }, at - 60_000),
    ).toBe(true);
  });
});

describe("the slip", () => {
  test("adds, removes on a second tap, and keeps one leg per market of a match", () => {
    let legs = slipReduce([], { type: "toggle", leg: leg(1) }).legs;
    legs = slipReduce(legs, { type: "toggle", leg: leg(2) }).legs;
    expect(legs.map((l) => l.fixture_id)).toEqual([1, 2]);
    const replaced = slipReduce(legs, { type: "toggle", leg: leg(1, "Draw") });
    expect(replaced.effect).toBe("replaced");
    expect(replaced.legs.map((l) => l.selection)).toEqual(["Draw", "Home"]);
    const removed = slipReduce(replaced.legs, { type: "toggle", leg: leg(1, "Draw") });
    expect(removed.effect).toBe("removed");
    expect(removed.legs.map((l) => l.fixture_id)).toEqual([2]);
  });

  test("another market of a match that is in goes beside it: they are one bet more, not a change of mind", () => {
    const over = { ...leg(1, "Over", "1.80"), market_key: "OU" as const, line: "2.5" };
    let legs = slipReduce([], { type: "toggle", leg: leg(1) }).legs;
    const beside = slipReduce(legs, { type: "toggle", leg: over });
    expect(beside.effect).toBe("added");
    legs = beside.legs;
    expect(legs.map((l) => l.market_key)).toEqual(["1X2", "OU"]);
    // another line of the same market takes its place
    const other = slipReduce(legs, { type: "toggle", leg: { ...over, line: "3.5" } });
    expect(other.effect).toBe("replaced");
    expect(other.legs.map((l) => l.line)).toEqual(["0", "3.5"]);
    // what was kept on this device comes back with both
    expect(parseSlip(JSON.stringify(legs)).map((l) => l.key)).toEqual(legs.map((l) => l.key));
  });

  test("those of one match stay side by side, whatever came in between: as they are shown, numbered and saved (UX-650)", () => {
    const over = { ...leg(1, "Over", "1.80"), market_key: "OU" as const, line: "2.5" };
    let legs = slipReduce([], { type: "toggle", leg: leg(1) }).legs;
    legs = slipReduce(legs, { type: "toggle", leg: leg(2) }).legs;
    legs = slipReduce(legs, { type: "toggle", leg: over }).legs;
    const at = (of: readonly SlipLeg[]) => of.map((l) => `${l.fixture_id}:${l.market_key}`);
    expect(at(legs)).toEqual(["1:1X2", "1:OU", "2:1X2"]);
    // and so those kept apart by an earlier version of the page
    expect(at(parseSlip(JSON.stringify([legs[0], legs[2], legs[1]])))).toEqual(at(legs));
    expect(
      byMatch(legs, (l) => l.fixture_id).map((m) => [m.match, m.legs.map((x) => x.n)]),
    ).toEqual([
      [1, [1, 2]],
      [2, [3]],
    ]);
  });

  test("two of one match have no total and no probability on this device: the server counts them", () => {
    const over = { ...leg(1, "Over", "1.80"), market_key: "OU" as const, line: "2.5" };
    const legs = slipReduce(slipReduce([], { type: "toggle", leg: leg(1) }).legs, {
      type: "toggle",
      leg: over,
    }).legs;
    expect(slipOdds(legs)).toBeNull();
    const first = slipEstimate(
      legs.map((l) => ({ fixture_id: l.fixture_id, home: l.home, away: l.away, p_model: "0.5" })),
      null,
    );
    // no product, and never «comparten equipo»: they are of the same match
    expect(first).toEqual({
      dependency: { level: "medium", reasons: [], source: "hint" },
      probability: null,
    });
    const told = slipEstimate(
      legs.map((l) => ({ fixture_id: l.fixture_id, home: l.home, away: l.away, p_model: "0.5" })),
      { estimated_probability: "0.34", dependency: { level: "low", reasons: [] } },
    );
    expect(told.probability).toEqual({ value: 0.34, source: "server" });
  });

  test("never more than twenty legs", () => {
    expect(MAX_SLIP_LEGS).toBe(20);
    let legs: SlipLeg[] = [];
    for (let i = 1; i <= MAX_SLIP_LEGS; i++)
      legs = slipReduce(legs, { type: "toggle", leg: leg(i) }).legs;
    const full = slipReduce(legs, { type: "toggle", leg: leg(99) });
    expect(full.effect).toBe("full");
    expect(full.legs).toHaveLength(MAX_SLIP_LEGS);
  });

  test("combined odds only when every leg has a price", () => {
    const legs = [leg(1, "Home", "2.00"), leg(2, "Home", "1.50")].map(
      (l) => slipReduce([], { type: "toggle", leg: l }).legs[0]!,
    );
    expect(slipOdds(legs)).toBe(3);
    expect(
      slipOdds([...legs, slipReduce([], { type: "toggle", leg: leg(3, "Home", null) }).legs[0]!]),
    ).toBeNull();
    expect(slipOdds([])).toBeNull();
  });

  test("a stored slip is read defensively", () => {
    expect(parseSlip(null)).toEqual([]);
    expect(parseSlip("not json")).toEqual([]);
    expect(parseSlip('{"a":1}')).toEqual([]);
    const raw = JSON.stringify([
      { ...leg(1), line: "0.00" },
      { ...leg(1, "Away") },
      { fixture_id: "x", market_key: "1X2", selection: "Home", kickoff_at: "z" },
      { ...leg(2), market_key: "CORNERS" },
    ]);
    const legs = parseSlip(raw);
    expect(legs.map((l) => [l.fixture_id, l.selection, l.line])).toEqual([[1, "Home", "0"]]);
  });

  test("a stored slip keeps PrediGol's probability when it is text, and nothing else", () => {
    const raw = JSON.stringify([
      { ...leg(1), p_model: "0.5432" },
      { ...leg(2), p_model: 0.61 },
      { ...leg(3) },
      { ...leg(4), p_model: null },
    ]);
    expect(parseSlip(raw).map((l) => [l.fixture_id, l.p_model])).toEqual([
      [1, "0.5432"],
      [2, null],
      [3, null],
      [4, null],
    ]);
  });

  test("and the PrediGol pick it was taken from, when it was one", () => {
    const raw = JSON.stringify([
      { ...leg(1), pick_id: 77 },
      { ...leg(2), pick_id: "77" },
      { ...leg(3) },
    ]);
    expect(parseSlip(raw).map((l) => [l.fixture_id, l.pick_id])).toEqual([
      [1, 77],
      [2, undefined],
      [3, undefined],
    ]);
  });
});

describe("undoing what was taken out of the slip (plan UX, A1, defect F53)", () => {
  const three = () => {
    let legs: SlipLeg[] = [];
    for (const i of [1, 2, 3]) legs = slipReduce(legs, { type: "toggle", leg: leg(i) }).legs;
    return legs;
  };

  test("a leg removed - from the slip or by a second tap on its card - can be put back as it was", () => {
    const before = three();
    for (const action of [
      { type: "remove", key: before[1]!.key } as const,
      { type: "toggle", leg: leg(2) } as const,
    ]) {
      const change = slipReduce(before, action);
      const undo = undoOf(before, change);
      expect(undo).toEqual({ effect: "removed", before, count: 1 });
      // putting it back restores the order and every field, the second leg in second place
      expect(slipReduce(change.legs, { type: "load", legs: undo!.before }).legs).toEqual(before);
    }
  });

  test("the whole slip cleared can be put back", () => {
    const before = three();
    const change = slipReduce(before, { type: "clear" });
    expect(undoOf(before, change)).toEqual({ effect: "cleared", before, count: 3 });
  });

  test("nothing to undo when nothing went out", () => {
    const before = three();
    expect(undoOf(before, slipReduce(before, { type: "toggle", leg: leg(4) }))).toBeNull();
    expect(undoOf(before, slipReduce(before, { type: "toggle", leg: leg(1, "Draw") }))).toBeNull();
    expect(undoOf([], slipReduce([], { type: "clear" }))).toBeNull();
    expect(undoOf(before, slipReduce(before, { type: "remove", key: "not-there" }))).toBeNull();
  });

  test("the offer lasts five seconds", () => {
    expect(UNDO_MS).toBe(5_000);
  });

  test("the snapshot is a copy: a later change does not alter what is put back", () => {
    const before = three();
    const undo = undoOf(before, slipReduce(before, { type: "clear" }))!;
    before.pop();
    expect(undo.before).toHaveLength(3);
  });
});

describe("what the slip adds up to", () => {
  test("a probability is a number in (0, 1]", () => {
    expect(toProbability("0.25")).toBe(0.25);
    expect(toProbability(1)).toBe(1);
    for (const bad of [null, undefined, "", "abc", "0", "-0.1", "1.2", "NaN", "Infinity"]) {
      expect(toProbability(bad)).toBeNull();
    }
  });

  test("the plain probability is the product of the legs', or nothing when one is unknown", () => {
    expect(slipProbability([{ p_model: "0.5" }, { p_model: "0.4" }])).toBeCloseTo(0.2, 12);
    expect(slipProbability([{ p_model: "0.5" }])).toBe(0.5);
    expect(slipProbability([{ p_model: "0.5" }, { p_model: null }])).toBeNull();
    expect(slipProbability([{ p_model: "0.5" }, {}])).toBeNull();
    expect(slipProbability([{ p_model: "0.5" }, { p_model: "1.5" }])).toBeNull();
    expect(slipProbability([{ p_model: "0.5" }, { p_model: "x" }])).toBeNull();
    expect(slipProbability([])).toBeNull();
  });

  test("two legs share a team by name, whatever the case or spacing, home or away", () => {
    expect(sharedTeamHint([teams("Real Madrid", "Getafe"), teams("Sevilla", "Betis")])).toBe(false);
    expect(sharedTeamHint([teams("Real Madrid", "Getafe"), teams("Betis", " real  MADRID ")])).toBe(
      true,
    );
    expect(sharedTeamHint([teams("Real Madrid", "Getafe"), teams("Getafe", "Betis")])).toBe(true);
    expect(sharedTeamHint([teams("Real Madrid", "Getafe")])).toBe(false);
    // A leg with the same name twice (bad data) does not match itself; unknown names never match.
    expect(sharedTeamHint([teams("Nacional", "nacional"), teams("Peñarol", "Defensor")])).toBe(
      false,
    );
    expect(sharedTeamHint([teams("", ""), teams("", "")])).toBe(false);
  });

  test("the server's dependence, typed: known levels and reasons only, each once", () => {
    expect(
      dependencyOf({
        dependency: {
          level: "medium",
          reasons: [
            "measured_dependence",
            "made_up",
            "measured_dependence",
            "same_competition_day",
          ],
        },
      }),
    ).toEqual({ level: "medium", reasons: ["measured_dependence", "same_competition_day"] });
    // An answer without a level only said whether the legs were independent.
    expect(dependencyOf({ correlation: { independent: false } })).toEqual({
      level: "medium",
      reasons: [],
    });
    expect(dependencyOf({ correlation: { independent: true } })).toEqual({
      level: "low",
      reasons: [],
    });
    expect(dependencyOf({})).toBeNull();
  });

  test("a chance said in parlays: of every 100, of every 1,000 when it is under one, and none when it is under that", () => {
    expect(inHundreds(0.104)).toEqual({ of: 100, count: 10 });
    expect(inHundreds(0.01)).toEqual({ of: 100, count: 1 });
    expect(inHundreds(0.0042)).toEqual({ of: 1000, count: 4 });
    expect(inHundreds(0.0003)).toBeNull();
  });

  test("before the server answers: the product at once, unless two legs share a team", () => {
    const independent = [teams("Real Madrid", "Getafe", "0.5"), teams("Sevilla", "Betis", "0.4")];
    const now = slipEstimate(independent, null);
    expect(now.dependency).toBeNull();
    expect(now.probability?.source).toBe("product");
    expect(now.probability?.value).toBeCloseTo(0.2, 12);

    const linked = [teams("Real Madrid", "Getafe", "0.5"), teams("Getafe", "Betis", "0.4")];
    expect(slipEstimate(linked, null)).toEqual({
      dependency: { level: "high", reasons: ["shared_team"], source: "hint" },
      probability: null,
    });

    const unknown = [teams("Real Madrid", "Getafe", "0.5"), teams("Sevilla", "Betis")];
    expect(slipEstimate(unknown, null).probability).toBeNull();
    // A check that failed cannot vouch for independence: no product.
    expect(slipEstimate(independent, null, true).probability).toBeNull();
  });

  test("the server's estimate, adjusted for dependence, replaces the product", () => {
    const legs = [teams("Real Madrid", "Getafe", "0.5"), teams("Sevilla", "Betis", "0.4")];
    expect(
      slipEstimate(legs, {
        estimated_probability: "0.231",
        dependency: { level: "medium", reasons: ["measured_dependence"] },
      }),
    ).toEqual({
      dependency: { level: "medium", reasons: ["measured_dependence"], source: "server" },
      probability: { value: 0.231, source: "server" },
    });
  });

  test("never a blind product of dependent legs", () => {
    const legs = [teams("Real Madrid", "Getafe", "0.5"), teams("Sevilla", "Betis", "0.4")];
    for (const level of ["medium", "high"] as const) {
      const out = slipEstimate(legs, { estimated_probability: null, dependency: { level } });
      expect(out.dependency?.level).toBe(level);
      expect(out.probability).toBeNull();
    }
    // Independent by the server's word: the product stands.
    const low = slipEstimate(legs, { dependency: { level: "low", reasons: [] } });
    expect(low.probability?.source).toBe("product");
    // The server said nothing about dependence: it cannot be vouched for.
    expect(slipEstimate(legs, { estimated_probability: null }).probability).toBeNull();
  });

  test("the server's word replaces the client's hint (two clubs may share a name)", () => {
    const legs = [teams("Nacional", "Peñarol", "0.5"), teams("Nacional", "Millonarios", "0.4")];
    const out = slipEstimate(legs, {
      estimated_probability: "0.2",
      dependency: { level: "low", reasons: [] },
    });
    expect(out.dependency).toEqual({ level: "low", reasons: [], source: "server" });
    expect(out.probability).toEqual({ value: 0.2, source: "server" });
    // Without a word on dependence, the hint stays.
    expect(slipEstimate(legs, { estimated_probability: "0.2" }).dependency?.source).toBe("hint");
  });

  test("whether the selections depend on each other has its words in Spanish and English", () => {
    const keys = ["low", "sharedTeam", "sameDay", "team", "some", "pending"].map(
      (k) => `records.slip.together.${k}`,
    );
    for (const key of keys) {
      expect([key, hasKey(key, "es"), hasKey(key, "en")]).toEqual([key, true, true]);
    }
  });
});

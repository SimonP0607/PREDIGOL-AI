/// <reference types="bun" />
import { describe, expect, test } from "bun:test";
import { keepSteps, keptSteps, STEPS, stepsOf, type StepFacts } from "./newcomer";

/** A browser's store, in memory. */
function store(initial?: string) {
  const data = new Map<string, string>(initial === undefined ? [] : [["predigol.first", initial]]);
  return {
    data,
    writes: 0,
    getItem: (k: string) => data.get(k) ?? null,
    setItem(k: string, v: string) {
      this.writes += 1;
      data.set(k, v);
    },
  };
}
const facts = (over: Partial<StepFacts> = {}): StepFacts => ({
  team: false,
  notices: "ask",
  match: true,
  kept: new Set(),
  ...over,
});

describe("the first steps of a new account (UX-640)", () => {
  test("one at a time, in their order: the team, its goals, a match, the pool", () => {
    expect(stepsOf(facts())).toEqual({ now: "team", at: 1, total: 4 });
    expect(stepsOf(facts({ team: true }))).toEqual({ now: "notices", at: 2, total: 4 });
    expect(stepsOf(facts({ team: true, notices: "on" }))).toEqual({
      now: "match",
      at: 3,
      total: 4,
    });
    expect(stepsOf(facts({ team: true, notices: "on", kept: new Set(["match"]) }))).toEqual({
      now: "pool",
      at: 4,
      total: 4,
    });
    expect(
      stepsOf(facts({ team: true, notices: "on", kept: new Set(["match", "pool"]) })).now,
    ).toBe(null);
  });

  test("without a team there are no goals to tell about, and «Ahora no» goes on to the next", () => {
    expect(stepsOf(facts({ kept: new Set(["team"]) })).now).toBe("match");
    expect(stepsOf(facts({ team: true, kept: new Set(["notices"]) })).now).toBe("match");
  });

  test("a browser that cannot have notices has one step fewer; an iPhone is asked to install it", () => {
    expect(stepsOf(facts({ team: true, notices: "cannot" }))).toEqual({
      now: "match",
      at: 2,
      total: 3,
    });
    expect(stepsOf(facts({ team: true, notices: "install" })).now).toBe("notices");
  });

  test("with no match to propose, the pool", () => {
    expect(stepsOf(facts({ team: true, notices: "on", match: false })).now).toBe("pool");
  });

  test("what is done stays done in this browser, and is written once", () => {
    const s = store();
    expect([...keptSteps(s)]).toEqual([]);
    keepSteps(["pool"], s);
    keepSteps(["match"], s);
    expect([...keptSteps(s)]).toEqual(["match", "pool"]);
    keepSteps(["match"], s);
    expect(s.writes).toBe(2);
    expect(stepsOf(facts({ kept: keepSteps(STEPS, s) })).now).toBe(null);
  });

  test("a store that refuses, or that holds something else, is as if nothing had been done", () => {
    expect([...keptSteps(store("no"))]).toEqual([]);
    expect([...keptSteps(store('{"match":1}'))]).toEqual([]);
    expect([...keptSteps(store('["otro","match"]'))]).toEqual(["match"]);
    const refuses = {
      getItem: () => null,
      setItem: () => {
        throw new Error("full");
      },
    };
    expect([...keepSteps(["match"], refuses)]).toEqual(["match"]);
    expect([...keptSteps(null)]).toEqual([]);
  });
});

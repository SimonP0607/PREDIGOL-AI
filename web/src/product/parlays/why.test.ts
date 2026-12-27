/// <reference types="bun" />
import { describe, expect, test } from "bun:test";
import { fairOf } from "./why";

describe("what a leg's odds are worth (REVIEW point 15)", () => {
  test("fair = 1 / p_market", () => {
    expect(fairOf("0.43")).toBeCloseTo(2.3256, 4);
  });
  test("no market probability: nothing to compare", () => {
    expect(fairOf("0")).toBeNull();
    expect(fairOf(null as unknown as string)).toBeNull();
  });
});

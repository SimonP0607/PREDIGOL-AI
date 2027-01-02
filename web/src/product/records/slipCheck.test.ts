/// <reference types="bun" />
import { describe, expect, test } from "bun:test";
import { issueText } from "./slipCheck";

describe("what Mi parlay says of a selection", () => {
  test("already in others of the reader's open parlays: in how many, and what is lost if it fails (IA-729)", () => {
    expect(issueText("warning", { code: "repeated_selection", leg: 2, parlays: 3 })).toBe(
      "Selección 2: ya está en otros 3 de tus parlays abiertos. Si falla, los pierdes todos.",
    );
  });
});

/** The reader's initials, in the header and in «Más» (UX-637): most nicknames end in a number, and «C0» is nobody's. */
import { expect, test } from "bun:test";
import { initialsOf } from "./HeaderControls";

test("the letters of the first two words that have one", () => {
  expect(initialsOf("Simón Pérez Gómez")).toBe("SP");
  expect(initialsOf("lucía")).toBe("L");
  expect(initialsOf("Cami 045997")).toBe("C");
  expect(initialsOf("10 de Junior")).toBe("DJ");
  expect(initialsOf("7ñato _tito")).toBe("ÑT");
  expect(initialsOf("  élkin   ")).toBe("É");
});

test("a name with no letter keeps its first character, and none at all a question mark", () => {
  expect(initialsOf("1899")).toBe("1");
  expect(initialsOf("")).toBe("?");
});

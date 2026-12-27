/// <reference types="bun" />
/** UX-549: a women's side and an age group are found by the words a reader writes, not only by the mark their stored name carries. */
import { describe, expect, test } from "bun:test";
import { carries, holdsSide, storedSide } from "./sideMarks";

describe("what is looked for besides the text", () => {
  test.each([
    ["Arsenal femenino", "arsenal w"],
    ["Atlético Nacional Femenino", "atletico nacional w"],
    ["club américa femenil", "club america w"],
    ["femenino barcelona", "barcelona w"],
    ["colombia femenina", "colombia w"],
    ["Arsenal Women", "arsenal w"],
    // while it is being written
    ["santa fe fem", "santa fe w"],
    ["santa fe femeni", "santa fe w"],
    ["Chelsea sub-21", "chelsea u21"],
    ["chelsea sub 21", "chelsea u21"],
    ["chelsea SUB21", "chelsea u21"],
    ["chelsea under 21", "chelsea u21"],
    ["méxico femenina sub-17", "mexico w u17"],
    ["u21 chelsea", "chelsea u21"],
  ])("«%s» -> «%s»", (typed, stored) => {
    expect(storedSide(typed)).toBe(stored);
  });

  test("nothing for a text without one of those words, for a word alone, nor for a name already as it is stored", () => {
    for (const typed of [
      "",
      "real madrid",
      "real  madrid",
      "femenino",
      "sub 21",
      "arsenal w",
      "chelsea u21",
      // letters that only look like it
      "subiza",
      "fe",
      "sub 45 minutos",
      "fenerbahce",
    ])
      expect(storedSide(typed)).toBeNull();
  });
});

test("a stored name carries the marks that were asked for, each a word of its own", () => {
  for (const [name, side] of [
    ["Arsenal W", "arsenal w"],
    ["Chelsea U21", "chelsea u21"],
    ["Germany W U17", "germany w u17"],
  ] as const)
    expect(carries(name, side)).toBe(true);
  for (const name of ["Arsenal", "Arsenal U21", "West Ham", "KW Wolves"])
    expect(carries(name, "arsenal w")).toBe(false);
  expect(carries("Germany W", "germany w u17")).toBe(false);
});

describe("a list that is searched on the page", () => {
  const day = "Arsenal W Brighton W Women's Super League England Inglaterra";

  test("by the words of the reader and by the stored ones", () => {
    for (const typed of ["arsenal", "arsenal femenino", "brighton femen", "arsenal w", "", "  "])
      expect(holdsSide(day, typed)).toBe(true);
    expect(holdsSide("Chelsea U21 Everton U21 Premier League 2", "chelsea sub-21")).toBe(true);
  });

  test("the men's side is not the women's: the mark is read whole", () => {
    expect(holdsSide("Arsenal West Ham Premier League England", "arsenal femenino")).toBe(false);
    expect(holdsSide("Chelsea Everton Premier League England", "chelsea sub-21")).toBe(false);
    expect(holdsSide(day, "chelsea femenino")).toBe(false);
  });
});

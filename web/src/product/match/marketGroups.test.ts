/// <reference types="bun" />
/** Each market once (UX-524): the same bet for the match, each team and each half is one group, and what is asked of it finds its market. */
import { describe, expect, test } from "bun:test";
import type { MarketView } from "./marketCatalog";
import { groupMarkets, partsOf, viewAt } from "./marketGroups";

const v = (code: string, span = "FT", subject = "match"): MarketView =>
  ({
    id: `${code}.${span}.${subject}`,
    key: `${code}.${span}.${subject}`,
    title: subject === "match" ? code : `${code} · ${subject}`,
    name: code,
    code,
    subject,
    span,
  }) as unknown as MarketView;

const HALVES = [
  v("goals", "1H"),
  v("goals", "2H"),
  v("result", "1H"),
  v("htft"),
  v("goals", "1H", "home"),
  v("goals", "2H", "away"),
  v("result", "2H"),
];

describe("the same bet together", () => {
  test("in the order its first market came, each with its own name", () => {
    const groups = groupMarkets(HALVES);
    expect(groups.map((g) => [g.title, g.views.length])).toEqual([
      ["goals", 4],
      ["result", 2],
      ["htft", 1],
    ]);
    expect(groups[0]!.id).toBe("goals.1H.match");
  });

  test("a team's market alone keeps its team, and the match's own highlights stand alone", () => {
    expect(groupMarkets([v("clean", "FT", "home")]).map((g) => g.title)).toEqual(["clean · home"]);
    const own = ["1X2", "OU"].map((id) => ({ id, key: "", title: id }) as unknown as MarketView);
    expect(groupMarkets(own).map((g) => g.id)).toEqual(["1X2", "OU"]);
  });
});

describe("what a group lets the reader choose", () => {
  const goals = groupMarkets(HALVES)[0]!.views;

  test("the teams and the halves it has, in the page's order", () => {
    expect(partsOf(goals)).toEqual({ subjects: ["match", "home", "away"], spans: ["1H", "2H"] });
    expect(partsOf([v("htft")])).toEqual({ subjects: ["match"], spans: ["FT"] });
  });

  test("the other half of the same team, or what was asked when no house prices both", () => {
    const now = goals[0]!;
    expect(viewAt(goals, { span: "2H" }, now).key).toBe("goals.2H.match");
    expect(viewAt(goals, { subject: "home" }, now).key).toBe("goals.1H.home");
    // no price for the visitors in the first half: theirs, in the second
    expect(viewAt(goals, { subject: "away" }, now).key).toBe("goals.2H.away");
    expect(viewAt(goals, { span: "2H" }, viewAt(goals, { subject: "home" }, now)).span).toBe("2H");
    expect(viewAt(goals, { span: "FT" }, now)).toBe(now);
  });
});

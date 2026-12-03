import { describe, expect, test } from "bun:test";
import type { StandingLine } from "@/lib/api/v1/types_center";
import { captionLabels } from "./tableLabel";

const row = (extra: Partial<StandingLine>): StandingLine =>
  ({ side: "home", table: null, table_kind: "full", stage: null, ...extra }) as StandingLine;

describe("the name a match's table is shown under (UX-278)", () => {
  test("a lone provider group string that names no stage gives way to the competition", () => {
    const rows = [row({ table: "Premier League", stage: "Regular Season" })];
    expect(captionLabels(rows, "UAE Pro League")).toEqual(["UAE Pro League"]);
  });

  test("a label that names its stage is kept (Clausura)", () => {
    const rows = [row({ table: "Clausura", stage: "Clausura" })];
    expect(captionLabels(rows, "Liga X")).toEqual(["Clausura"]);
    expect(
      captionLabels([row({ table: "Clausura - Group A", stage: "Clausura" })], "Liga X"),
    ).toEqual(["Clausura - Group A"]);
  });

  test("accents and case do not matter when matching the stage", () => {
    expect(captionLabels([row({ table: "TORNEO APERTURA", stage: "Apertura" })], "Liga")).toEqual([
      "TORNEO APERTURA",
    ]);
  });

  test("groups, rankings, aggregates and several tables keep the provider's wording", () => {
    for (const kind of ["group", "ranking", "aggregate", "other"] as const) {
      expect(
        captionLabels(
          [row({ table: "Group A", table_kind: kind, stage: "Regular Season" })],
          "Cup",
        ),
      ).toEqual(["Group A"]);
    }
    const two = [
      row({ table: "East", stage: "Regular Season" }),
      row({ table: "West", stage: "Regular Season" }),
    ];
    expect(captionLabels(two, "Cup")).toEqual(["East", "West"]);
  });

  test("no competition name, no stage, or no label: nothing is invented", () => {
    expect(
      captionLabels([row({ table: "Premier League", stage: "Regular Season" })], null),
    ).toEqual(["Premier League"]);
    expect(captionLabels([row({ table: "Premier League" })], "UAE Pro League")).toEqual([
      "Premier League",
    ]);
    expect(captionLabels([row({ table: null })], "UAE Pro League")).toEqual([]);
  });
});

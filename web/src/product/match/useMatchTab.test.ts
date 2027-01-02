import { describe, expect, test } from "bun:test";
import { hashWithTab } from "@/lib/useUrlTab";
import { initialTab, sectionInHash, sectionsFor, tabFromLink, tabOf, tabsFor } from "./useMatchTab";

describe("the Match Center's tabs (decision 11)", () => {
  test("always six, whatever the match's state and whoever reads it", () => {
    expect(tabsFor()).toEqual(["summary", "analysis", "stats", "markets", "lineups", "news"]);
  });
  test("the research view is a section of the owner's alone, never a tab", () => {
    expect(sectionsFor(false)).toEqual(tabsFor());
    expect(sectionsFor(true)).toEqual([...tabsFor(), "advanced"]);
  });
  test("the Postpartido lives in the Análisis (UX-275): its old links open it there", () => {
    expect(tabOf("postmatch")).toBe("analysis");
    for (const link of ["postpartido", "Postpartido", "postmatch"]) {
      const named = tabFromLink(link);
      expect(named === null ? null : tabOf(named)).toBe("analysis");
    }
    for (const link of ["picks", "resumen"]) {
      const named = tabFromLink(link);
      expect(named === null ? null : tabOf(named)).toBe("summary");
    }
    expect(tabOf("markets")).toBe("markets");
  });
  test("a match opens on its Resumen, or on Estadísticas while it is played", () => {
    expect(initialTab("finished")).toBe("summary");
    expect(initialTab("live")).toBe("stats");
    expect(initialTab("scheduled")).toBe("summary");
    expect(initialTab(null)).toBe("summary");
  });
  test("while it is played, on its Resumen when it brings no figures (UX-646)", () => {
    expect(initialTab("live", true)).toBe("summary");
    expect(initialTab("live", false)).toBe("stats");
    expect(initialTab("finished", true)).toBe("summary");
  });
});

describe("a tab inside Avanzado (UX-435)", () => {
  test("writes its own name behind the section's, and the page stays on Avanzado", () => {
    expect(sectionInHash(hashWithTab("#advanced", "tab", "Lineage").slice(1))).toBe("advanced");
    expect(sectionInHash(hashWithTab("#advanced=&tab=Lineage", "tab", null).slice(1))).toBe(
      "advanced",
    );
  });

  test("every other section is read as before", () => {
    for (const hash of ["", "stats", "markets", "postmatch"])
      expect(sectionInHash(hash)).toBe(hash);
  });
});

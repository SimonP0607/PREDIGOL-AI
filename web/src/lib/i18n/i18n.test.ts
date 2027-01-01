/// <reference types="bun" />
/**
 * Every key exists in Spanish AND English, and every key the code asks for exists.
 * A missing key falls back (other language, then the key) instead of breaking a page.
 */
import { describe, expect, test } from "bun:test";
import { readdirSync, readFileSync, statSync } from "node:fs";
import { join } from "node:path";
import { CATALOGS, type Catalog } from "./catalogs";
import { hasKey, setLocale, translate } from "./index";
// The namespaces added when their screen loads (`addCatalog`): imported here so every check below sees them.
import "@/product/shared/availabilityText";
import "@/product/wellbeing/wellbeingText";
import "@/product/favorites/calendarFeedText";
import "@/product/profile/telegramText";
import "@/product/help/helpText";
import "@/components/analytics/evidenceText";
import "@/components/analytics/stats/readText";
import "@/admin/userText";
import "@/admin/usageText";
import "@/live/researchReasonText";
import "@/product/picks/pickWhyText";
import "@/product/picks/keptText";
import "@/product/parlays/moreText";
import "@/admin/parlaylab/labText";
import "@/admin/emailText";
import "@/admin/helpGapsText";
import "@/product/news/storyText";
import "@/product/news/frontText";
import "@/product/news/itemText";
import "@/product/match/marketsV3Text";
import "@/product/match/needs/needsText";
import "@/live/pipelineText";
import "@/product/competitions/text";
import "@/product/competitions/outlookText";
import "@/product/match/stats/matchvizText";
import "@/product/teams/stats/playerText";
import "@/product/teams/profileText";
import "@/product/match/refereeBlockText";
import "@/product/match/familyReaderText";
import "@/product/teams/difficultyText";
import "@/product/explain/probIconsText";
import "@/product/transparency/indexText";
import "@/product/odds/oddsText";
import "@/product/odds/exchangesText";
import "@/product/parlays/parlayHistText";
import "@/product/parlays/builderOptText";
import "@/product/teams/teamTableText";
import "@/product/picks/selectionsText";
import "@/product/houses/housesText";
import "@/product/ideas/ideasText";
import "@/product/shared/matchSheetsText";
import "@/product/players/hubText";
import "@/product/challenge/text";
import "@/product/pools/text";
import "@/product/streaks/text";
import "@/product/votes/text";
import "@/product/serves/text";
import "@/product/tv/text";
// The console's words travel with the console (UX-349).
import "@/live/texts/ai";
import "@/live/texts/analytics";
import "@/live/texts/catalog";
import "@/live/texts/families";
import "@/live/texts/intel";
import "@/live/texts/memory";
import "@/live/texts/ops";
import "@/live/texts/referees";
import "@/live/texts/research";
import "@/live/texts/storage";
import "@/live/texts/system";
import "@/live/texts/truth";

function keys(node: Catalog, prefix = ""): string[] {
  return Object.entries(node).flatMap(([k, v]) =>
    typeof v === "string" ? [`${prefix}${k}`] : keys(v, `${prefix}${k}.`),
  );
}

function sourceFiles(dir: string): string[] {
  return readdirSync(dir).flatMap((name) => {
    const path = join(dir, name);
    if (statSync(path).isDirectory()) return name === "locales" ? [] : sourceFiles(path);
    return /\.(ts|tsx)$/.test(name) && !name.endsWith(".test.ts") ? [path] : [];
  });
}

const PLURAL = /_(zero|one|two|few|many|other)$/;

describe("catalogs", () => {
  const es = new Set(keys(CATALOGS.es));
  const en = new Set(keys(CATALOGS.en));

  test("Spanish and English have exactly the same keys", () => {
    const onlyEs = [...es].filter((k) => !en.has(k));
    const onlyEn = [...en].filter((k) => !es.has(k));
    expect({ onlyEs, onlyEn }).toEqual({ onlyEs: [], onlyEn: [] });
  });

  test("placeholders use one brace: {name} (a {{name}} rendered as {value} on the player page)", () => {
    const doubled = [
      ...keys(CATALOGS.es).map((k) => `es ${k}`),
      ...keys(CATALOGS.en).map((k) => `en ${k}`),
    ].filter((entry) => {
      const [locale, key] = entry.split(" ") as ["es" | "en", string];
      return /\{\{\w+\}\}/.test(translate(key, undefined, locale));
    });
    expect(doubled).toEqual([]);
    expect(
      translate("catalog.players.detail.profile.clubFromSquad", { team: "Deportivo Pasto" }, "es"),
    ).toBe("Deportivo Pasto (nómina)");
  });

  test("no value is empty", () => {
    for (const locale of ["es", "en"] as const) {
      const empty = keys(CATALOGS[locale]).filter(
        (k) => translate(k, undefined, locale).trim() === "",
      );
      expect(empty).toEqual([]);
    }
  });

  test("every literal key used in the code exists in both languages", () => {
    const root = join(import.meta.dir, "..", "..");
    const missing: string[] = [];
    const call = /\bt\(\s*["'`]([a-zA-Z][\w-]*(?:\.[\w-]+)+)["'`]/g;
    for (const file of sourceFiles(root)) {
      const text = readFileSync(file, "utf8");
      for (const m of text.matchAll(call)) {
        const key = m[1] as string;
        const known = (k: string) =>
          es.has(k) || [...es].some((x) => PLURAL.test(x) && x.replace(PLURAL, "") === k);
        if (!known(key)) missing.push(`${file.replace(root, "src")}: ${key}`);
      }
    }
    expect(missing).toEqual([]);
  });
});

describe("translate", () => {
  test("Spanish and English", () => {
    expect(translate("nav.home", undefined, "es")).toBe("Inicio");
    expect(translate("nav.home", undefined, "en")).toBe("Home");
  });

  test("a name that ends in a point is not followed by another (UX-427)", () => {
    const removed = (team: string) => translate("onboarding.follow.removed", { team }, "es");
    expect(removed("Manisa F.K.")).toBe("Ya no sigues a Manisa F.K.");
    expect(removed("Bursaspor")).toBe("Ya no sigues a Bursaspor.");
  });

  test("placeholders and plurals", () => {
    expect(translate("admin.users.count", { count: 1 }, "es")).toBe("1 cuenta");
    expect(translate("admin.users.count", { count: 3 }, "es")).toBe("3 cuentas");
    expect(translate("admin.users.count", { count: 1 }, "en")).toBe("1 account");
    expect(translate("common.updated", { when: "ahora" }, "es")).toBe("Actualizado ahora");
  });

  test("a figure and its «%» are one piece, written in the text or filled in (UX-421)", () => {
    expect(translate("stats.implied", { pct: 52 }, "es")).toBe("impl. 52\u00a0%");
    expect(translate("transparency.said.intro", { days: 90 }, "es")).toStartWith(
      "Un 55\u00a0% no es una promesa: ",
    );
  });

  test("a leaf whose own name has dots (an audit action) is found", () => {
    expect(translate("profile.securityPanel.action.login.succeeded", undefined, "es")).toBe(
      "Entrada a tu cuenta",
    );
    expect(translate("profile.securityPanel.action.mfa.enrolled", undefined, "en")).toBe(
      "Two-step verification turned on",
    );
    expect(hasKey("profile.securityPanel.action.not.an.action")).toBe(false);
  });

  test("a missing key falls back to the key itself, never throws", () => {
    setLocale("en");
    expect(translate("nope.not.here")).toBe("nope.not.here");
    expect(hasKey("nope.not.here")).toBe(false);
    setLocale("es");
  });
});

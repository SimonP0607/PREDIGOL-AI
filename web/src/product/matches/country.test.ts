/// <reference types="bun" />
/**
 * A country is stored as the provider spells it («Spain», «Saudi-Arabia»): a reader sees it in their language, wherever it is
 * written (UX-468). The rule reads the reader's code: a place that paints the stored name goes through `countryLabel` or
 * `countryName` first. And a competition says its country where several are listed (UX-475).
 */
import { afterEach, describe, expect, test } from "bun:test";
import { readdirSync, readFileSync, statSync } from "node:fs";
import { join, relative } from "node:path";
import { setLocale } from "@/lib/i18n";
import { competitionLabel, domesticName } from "./country";

const SRC = join(import.meta.dir, "../..");

/**
 * Filters: its `country` is already the reader's word, `competitionOptions` (matches/model.ts) named it. The search's entries keep the stored
 * one, as its answer brings it, and `hitPlace` says it where the row is painted.
 */
const NAMED = new Set(["product/matches/Filters.tsx", "components/system/search/model.ts"]);

/** `${c.country}`, `· {c.country}`, `sub: x.country`, `const name = group.country ?? …` */
const PAINTED =
  /\$\{[\w.?]*\.country\}|[>·]\s*\{[\w.?]*\.country\}|\b(?:sub|sublabel|label|name)\s*[:=]\s*[\w.?]*\.country\b/g;

function files(dir: string): string[] {
  return readdirSync(dir).flatMap((name) => {
    const path = join(dir, name);
    if (statSync(path).isDirectory()) return files(path);
    return /\.tsx?$/.test(name) && !/\.test\.tsx?$/.test(name) ? [path] : [];
  });
}

/** What a pattern finds in the reader's code, but for the files that may say it. */
function said(pattern: RegExp, but: ReadonlySet<string>): string[] {
  return ["product", "components"]
    .flatMap((d) => files(join(SRC, d)))
    .map((path) => [relative(SRC, path).replace(/\\/g, "/"), readFileSync(path, "utf8")] as const)
    .filter(([path]) => !but.has(path))
    .flatMap(([path, code]) => [...code.matchAll(pattern)].map((m) => `${path}: ${m[0].trim()}`));
}

test("no page of the reader paints a country as it is stored", () => {
  expect(said(PAINTED, NAMED)).toEqual([]);
});

describe("a competition and its country (UX-475)", () => {
  afterEach(() => setLocale("es"));

  test("two that share a name are told apart, in the reader's language", () => {
    setLocale("es");
    expect(competitionLabel({ name: "Championship", country: "England" })).toBe(
      "Championship · Inglaterra",
    );
    expect(competitionLabel({ name: "Championship", country: "Scotland" })).toBe(
      "Championship · Escocia",
    );
    expect(competitionLabel({ name: "Premier League", country: "Egypt", country_code: "EG" })).toBe(
      "Premier League · Egipto",
    );
    setLocale("en");
    expect(competitionLabel({ name: "Primera División", country: "Peru" })).toBe(
      "Primera División · Peru",
    );
  });

  test("the name alone when it has no country, or says it already", () => {
    setLocale("es");
    expect(competitionLabel({ name: "UEFA Champions League", country: "World" })).toBe(
      "UEFA Champions League",
    );
    expect(competitionLabel({ name: "Copa Libertadores", country: null })).toBe(
      "Copa Libertadores",
    );
    expect(competitionLabel({ name: "Supercopa de España", country: "Spain" })).toBe(
      "Supercopa de España",
    );
    expect(competitionLabel({ name: "Copa de Bélgica", country: "Belgium" })).toBe(
      "Copa de Bélgica",
    );
  });

  test("a cup filed under a common noun is said with its country, in the reader's language (UX-557)", () => {
    setLocale("es");
    // one the dictionary has keeps its own name
    expect(domesticName("Super Cup", "Spain")).toBe("Supercopa de España");
    // one it does not have: the calendar of a club names the cups of any country
    expect(domesticName("Cup", "Bhutan")).toBe("Copa de Bután");
    expect(domesticName("Super Cup", "Dominican Republic")).toBe(
      "Supercopa de la República Dominicana",
    );
    expect(domesticName("League Cup", "Solomon Islands")).toBe(
      "Copa de la Liga de las Islas Salomón",
    );
    setLocale("en");
    expect(domesticName("Cup", "Bhutan")).toBe("Bhutan Cup");
    setLocale("es");
    // no country, or a name of its own: it is left as it is
    expect(domesticName("Cup", "World")).toBeNull();
    expect(domesticName("Cup", null)).toBeNull();
    expect(domesticName("Taça de Portugal", "Portugal")).toBeNull();
  });

  test("a page that mixes countries never prints the name on its own", () => {
    // The ones that may: one club, one player or one competition is the page, and its country is on it; a flag or the country
    // follows the name; or it is the piece that does it.
    const one = new Set([
      "components/football/Logos.tsx",
      "product/competitions/SeasonTables.tsx",
      "product/match/CalendarBlock.tsx",
      "product/match/ContextBlocks.tsx",
      "product/match/calendar.ts",
      "product/parlays/BuilderControls.tsx",
      "product/records/DailyItemCard.tsx",
      "product/teams/CompetitionTeams.tsx",
      "product/teams/PlayerPage.tsx",
      "product/teams/SheetBlocks.tsx",
      "product/teams/TeamPage.tsx",
      "product/teams/matchHead.ts",
      "product/teams/stats/Compare.tsx",
      "product/teams/stats/TeamStatsHub.tsx",
    ]);
    // `{m.competition.name}` or `{m.competition}` as text, and the same in a sentence: `${m.competition.name} · `
    const alone =
      /(?:>|^)\s*(?:· )?\{[\w.?]*[cC]ompetition(?:\.name)?\}|\$\{[\w.?]*[cC]ompetition(?:\.name)?\} ·/gm;
    expect(said(alone, one)).toEqual([]);
    // and the pattern still sees one
    expect("<span>{match.competition}</span>").toMatch(new RegExp(alone.source, "m"));
    expect("  · {m.competition.name} · {when}").toMatch(new RegExp(alone.source, "m"));
  });
});

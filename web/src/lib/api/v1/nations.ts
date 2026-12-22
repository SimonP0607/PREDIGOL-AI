/**
 * The provider names the national sides and their tournaments in English: «Denmark 2 – 3 Norway», «World Cup - Qualification South
 * America». They go in the reader's language as the answer arrives (UX-354), so every screen that names them says it.
 *
 * Only what is certainly a national side changes: the two sides of a match when both are countries, a list where every team is one (a
 * group of the World Cup), a side named after its own country or marked as national, and the rivals of such a side. A club keeps its
 * name, and so does a club's competition («Serie A»). The console reads what is stored.
 */
import { nationName, tournamentName } from "@/product/matches/country";

type Row = Record<string, unknown>;

const SIDES = [
  ["home", "away"],
  ["team", "opponent"],
] as const;
const TEAMS = ["team", "opponent", "home", "away"] as const;
const TITLES = ["competition", "competition_name", "last_competition"] as const;
/** A club with the name of a country that plays the competitions of the world. */
const CLUBS: ReadonlySet<string> = new Set(["Monaco"]);

const isRow = (x: unknown): x is Row => typeof x === "object" && x !== null && !Array.isArray(x);
const text = (x: unknown): string | null => (typeof x === "string" ? x : null);

/** A side's or a competition's name, written as text or as {name}. */
const read = (x: unknown): string | null => text(isRow(x) ? x["name"] : x);

function write(row: Row, key: string, name: string): void {
  const x = row[key];
  if (isRow(x)) x["name"] = name;
  else row[key] = name;
}

function rename(row: Row, key: string, word: (name: string | null) => string | null): void {
  const name = word(read(row[key]));
  if (name) write(row, key, name);
}

/** «Norway» or «Norway U19», of Norway: a side named after its own country. */
function ownCountry(row: Row): boolean {
  const country = nationName(text(row["country"]));
  const name = country && nationName(text(row["name"]));
  return !!name && (name === country || name.startsWith(`${country} `));
}

/** What hangs from this row is of a national side: its page, its season in a player's file, its statistics. */
function ofNation(row: Row): boolean {
  if (row["national"] === true || row["kind"] === "national_team") return true;
  const team = row["team"];
  if (!isRow(team)) return false;
  if (ownCountry(team)) return true;
  // C-13: the team of a competition of the world, inside its own block
  const where = row["competition"];
  const name = read(team["team"]);
  return (
    isRow(where) &&
    where["country"] === "World" &&
    name !== null &&
    !CLUBS.has(name) &&
    nationName(name) !== null
  );
}

/** «Denmark v Norway», the match as the search names it. */
function both(label: string | null): string | null {
  const sides = (label ?? "").split(" v ").map((s) => nationName(s));
  return sides.length === 2 && sides[0] && sides[1] ? sides.join(" v ") : null;
}

function walk(node: unknown, national: boolean): void {
  if (Array.isArray(node)) {
    // each row by itself first: a match says its two sides
    for (const x of node) walk(x, national);
    const teams = node.map((x) => (isRow(x) ? nationName(read(x["team"])) : null));
    // two countries at least: a list of one team alone may be Monaco's
    if (teams.every((name) => name !== null) && new Set(teams).size > 1)
      node.forEach((x, i) => write(x as Row, "team", teams[i] as string));
    return;
  }
  if (!isRow(node)) return;
  const inside = national || ofNation(node);
  if (inside) for (const key of TEAMS) rename(node, key, nationName);
  else
    for (const [a, b] of SIDES) {
      const one = nationName(read(node[a]));
      const other = one && nationName(read(node[b]));
      if (one && other) {
        write(node, a, one);
        write(node, b, other);
      }
    }
  if (node["kind"] === "national_team") {
    // a hit of the search, or the head of its page
    for (const key of ["name", "label", "sublabel"]) rename(node, key, nationName);
  } else if (ownCountry(node)) rename(node, "name", nationName);
  if ("kickoff_at" in node && "label" in node) {
    rename(node, "label", both);
    rename(node, "sublabel", tournamentName);
  }
  for (const key of TITLES) rename(node, key, tournamentName);
  if (node["country"] === "World") rename(node, "name", tournamentName);
  if (node["kind"] === "competition") rename(node, "label", tournamentName);
  for (const value of Object.values(node)) if (typeof value === "object") walk(value, inside);
}

/** The Admin Console: there a name is the one stored, as the provider gives it. */
function inConsole(): boolean {
  return typeof window !== "undefined" && (window.location?.pathname ?? "").startsWith("/admin");
}

/** An answer just parsed, with its national sides and their tournaments in the reader's language. It changes the answer itself. */
export function nationsInWords<T>(answer: T): T {
  if (!inConsole()) walk(answer, false);
  return answer;
}

/**
 * The provider names the national sides and their tournaments in English: «Denmark 2 – 3 Norway», «World Cup - Qualification South
 * America». They go in the reader's language as the answer arrives (UX-354), so every screen that names them says it.
 *
 * A side named after a country is one, but for the few clubs that share a country's name (`CLUBS`): there it changes only where the
 * answer leaves no doubt, in a match or a table of countries, on its own page or marked as national. A club keeps its name, but for the
 * mark of its women's and age-group sides («Arsenal W» is «Arsenal Femenino», UX-550), and so does
 * a club's competition («Serie A»), but for the ones the provider calls by a common noun: «Super Cup», of Spain, is «Supercopa de España»
 * (IA-511). The console reads what is stored.
 */
import { intlTag } from "@/lib/i18n";
import * as words from "@/product/matches/country";

type Row = Record<string, unknown>;
type Word = (name: string | null) => string | null;

/** A name is read once in each language: an answer repeats its teams and its leagues, and the live boards come back every minute. */
function once(word: Word): Word {
  let tag = "";
  let known = new Map<string, string | null>();
  return (name) => {
    if (name === null) return null;
    if (tag !== intlTag() || known.size > 5000) {
      tag = intlTag();
      known = new Map();
    }
    let said = known.get(name);
    if (said === undefined) known.set(name, (said = word(name)));
    return said;
  };
}
const nationName = once(words.nationName);
const clubSide = once(words.clubSide);
const tournamentName = once(words.tournamentName);
/** A competition of a country, by the two names the answer gives: «Belgium» and «Cup». */
const ofCountry = once((both) => {
  const [country, name] = (both ?? "").split("\u0000");
  return words.domesticName(name, country);
});
const domesticName =
  (country: string | null): Word =>
  (name) =>
    country !== null && name !== null ? ofCountry(`${country}\u0000${name}`) : null;

const SIDES = [
  ["home", "away"],
  ["team", "opponent"],
  ["team", "rival"],
  ["champion", "runner_up"], // the last final of a competition (UX-629)
  ["leader", "second"], // who goes first in each group of a match day (UX-625)
] as const;
const TEAMS = ["team", "opponent", "rival", "home", "away", "champion", "runner_up"] as const;
const TITLES = ["competition", "competition_name", "last_competition"] as const;
/**
 * The clubs that share their name with a country, their youth sides too. No other team of the provider does: its search was asked for
 * the 274 countries and territories on 22-dic-2026. («Costa Rica», of Brazil, reads the same in both languages.)
 */
const CLUBS = /^(Monaco|Guernsey|Isle of Man)\b|^San Marino W$/;

const isRow = (x: unknown): x is Row => typeof x === "object" && x !== null && !Array.isArray(x);
const text = (x: unknown): string | null => (typeof x === "string" ? x : null);

/** A side's or a competition's name, written as text or as {name}. */
const read = (x: unknown): string | null => text(isRow(x) ? x["name"] : x);

function write(row: Row, key: string, name: string): void {
  const x = row[key];
  if (isRow(x)) x["name"] = name;
  else row[key] = name;
}

function rename(row: Row, key: string, word: Word): void {
  const name = word(read(row[key]));
  if (name) write(row, key, name);
}

/** A side's name in the reader's language when it is a country's; null for a club. */
function sideName(name: string | null): string | null {
  return name !== null && !CLUBS.test(name) ? nationName(name) : null;
}

/** Any team's name in the reader's language: a country's, or the women's or age-group side of a club («Arsenal Femenino», UX-550). */
const teamName: Word = (name) => sideName(name) ?? clubSide(name);
/** The same inside what is of a national side, where a country's name leaves no doubt. */
const nationOrClub: Word = (name) => nationName(name) ?? clubSide(name);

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
  return isRow(where) && where["country"] === "World" && sideName(name) !== null;
}

/** Every team of a list, {id, name}: the ones a reader follows, the ones of a tournament. A filter's choice, without id, goes back as it came. */
function named(teams: unknown): void {
  if (!Array.isArray(teams)) return;
  const rows = teams.filter((x): x is Row => isRow(x) && "id" in x);
  const countries = rows.length > 1 && rows.every((x) => nationName(text(x["name"])) !== null);
  for (const x of rows) rename(x, "name", countries ? nationName : teamName);
}

/** «Denmark v Norway» and «Arsenal W v Brighton W», the match as the search names it. */
function both(label: string | null): string | null {
  const sides = (label ?? "").split(" v ");
  if (sides.length !== 2) return null;
  const nations = sides.map((s) => nationName(s));
  if (nations.every(Boolean)) return nations.join(" v ");
  const clubs = sides.map((s) => clubSide(s));
  return clubs.some(Boolean) ? sides.map((s, i) => clubs[i] ?? s).join(" v ") : null;
}

function walk(node: unknown, national: boolean): void {
  if (Array.isArray(node)) {
    const teams = node.map((x) => (isRow(x) ? nationName(read(x["team"])) : null));
    // two countries at least: a list of one team alone may be Monaco's
    if (teams.every((name) => name !== null) && new Set(teams).size > 1)
      node.forEach((x, i) => write(x as Row, "team", teams[i] as string));
    for (const x of node) walk(x, national);
    return;
  }
  if (!isRow(node)) return;
  const inside = national || ofNation(node);
  if (!inside)
    for (const [a, b] of SIDES) {
      const one = nationName(read(node[a]));
      const other = one && nationName(read(node[b]));
      if (one && other) {
        write(node, a, one);
        write(node, b, other);
      }
    }
  for (const key of TEAMS) rename(node, key, inside ? nationOrClub : teamName);
  named(node["teams"]);
  const names = node["names"];
  // whom a piece of news names (C-06): {type, id, name, role}
  if (node["type"] === "team" && "role" in node) rename(node, "name", sideName);
  if (Array.isArray(names) && (node["kind"] === "team" || node["kind"] === "league")) {
    // why a match is the reader's: the teams or the leagues they follow
    const word = node["kind"] === "team" ? teamName : tournamentName;
    node["names"] = names.map((x) => word(text(x)) ?? x);
  }
  if (node["kind"] === "national_team") {
    // a hit of the search, or the head of its page
    for (const key of ["name", "label", "sublabel"]) rename(node, key, nationName);
  } else if (ownCountry(node)) rename(node, "name", nationName);
  // a youth side the provider does not mark as national, and the team of a player
  if (node["kind"] === "team") rename(node, "label", teamName);
  if (node["kind"] === "player") rename(node, "sublabel", teamName);
  if ("kickoff_at" in node && "label" in node) {
    rename(node, "label", both);
    rename(node, "sublabel", tournamentName);
  }
  for (const key of TITLES) rename(node, key, tournamentName);
  const country = text(node["country"]) ?? text(node["competition_country"]);
  if (country === "World") rename(node, "name", tournamentName);
  else if (country !== null) {
    // a competition of a country: by itself, or named in the row that says its country - as text, or as {id, name} in the season of a
    // competition (the list a club's statistics choose from), where the country is the competition's and nobody else's
    rename(node, "name", domesticName(country));
    for (const key of TITLES)
      if (text(node[key]) !== null || (isRow(node[key]) && "competition_season_id" in node))
        rename(node, key, domesticName(country));
  }
  if (node["kind"] === "competition") {
    // a hit of the search has its country under it
    rename(node, "label", domesticName(text(node["sublabel"])));
    rename(node, "label", tournamentName);
  }
  // a club by itself: in a list of teams, on its own page, in a badge, named by a piece of news. After the competitions, that have a crest too: «World Cup - U20»
  if ("logo_url" in node || "image_url" in node) rename(node, "name", clubSide);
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

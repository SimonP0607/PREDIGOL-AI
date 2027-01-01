/** Markets, selections and reason codes in the reader's language. */
import { t, translateOr } from "@/lib/i18n";
import { fmtLine, toNumber } from "@/lib/i18n/format";
import type { CatalogueMarketKey } from "@/lib/api/v1/types_records";

export const MARKETS = ["1X2", "OU", "BTTS", "AH", "DC"] as const;
export type MarketKey = (typeof MARKETS)[number];

const CATALOGUE_KEY = /^[a-z0-9_]{3,48}\.(FT|1H|2H)\.(match|home|away)$/;

/** A market of the catalogue of prices by its stable key («corners_over_under.FT.match»): the server's own pattern. */
export function isCatalogueKey(key: string): key is CatalogueMarketKey {
  return CATALOGUE_KEY.test(key);
}

/** A catalogue market by its code: «Resultado final (1X2)», and of a half «Resultado (1X2)», which is not final (UX-524). */
export function catalogueMarket(code: string, period: string): string {
  const name = translateOr(`match.catalog.market.${code}`, t("match.catalog.market.other"));
  return period === "FT" ? name : translateOr(`match.catalog.market.${code}_half`, name);
}

/** The name of a catalogue market read back without its page (a saved parlay): the catalogue's words, its half if not 90'. */
function catalogueName(key: string): string {
  const [code = "", period = "FT", subject = "match"] = key.split(".");
  const name = catalogueMarket(code, period);
  const half = period === "FT" ? "" : ` · ${translateOr(`match.catalog.period.${period}`, period)}`;
  const side = subject === "match" ? "" : ` · ${t(`common.${subject}`)}`;
  return `${name}${side}${half}`;
}

export function marketName(key: string): string {
  if (isCatalogueKey(key)) return catalogueName(key);
  return translateOr(`markets.name.${key}`, key);
}

export function marketShort(key: string): string {
  return translateOr(`markets.short.${key}`, key);
}

function lineText(market: string, line: string | number | null | undefined): string {
  const n = toNumber(line);
  if (n === null) return "";
  if (market === "AH") return fmtLine(n, true);
  if (market === "OU") return fmtLine(n);
  if (isCatalogueKey(market) && n !== 0) return fmtLine(n, market.includes("handicap"));
  return "";
}

/** What the answers of a catalogue market mean, by how its code ends: the kinds of `match.catalog.selection`. */
const ANSWERS: ReadonlyArray<readonly [end: string, kind: string]> = [
  ["over_under", "over_under"],
  ["1x2", "one_x_two"],
  ["double_chance", "double_chance"],
  ["handicap", "asian_handicap"],
  ["draw_no_bet", "draw_no_bet"],
  ["btts", "both_teams_score"],
  ["odd_even", "odd_even"],
  ["highest_scoring_half", "highest_scoring_half"],
];

/**
 * A selection of a catalogue market read back without its page (a saved parlay), in the words of the match's own list: «Más de 9,5»,
 * «Junior o empate», «Impar», «1.ª parte», «Junior / Empate» - the provider's «Odd», «1X» or «Home/Draw» until UX-499.
 */
function catalogueSelection(
  key: string,
  selection: string,
  v: { line: string; home: string; away: string },
): string {
  const code = key.split(".")[0] ?? "";
  if (code === "half_time_full_time") {
    const side = (word: string | undefined) =>
      word === "Home" ? v.home : word === "Away" ? v.away : word === "Draw" ? t("common.draw") : "";
    const [ht, ft] = selection.split("/").map((word) => side(word.trim()));
    if (ht && ft) return t("match.catalog.selection.htft", { ht, ft });
  }
  const kind = ANSWERS.find(([end]) => code.endsWith(end))?.[1];
  const plain = v.line ? `${selection} ${v.line}` : selection;
  return translateOr(`match.catalog.selection.${kind}.${selection}`, plain, v).trim();
}

/**
 * "Gana Real Madrid", "Más de 2,5 goles", "Ambos marcan: Sí", "Barcelona −0,5", "Real Madrid o empate".
 * `short` gives the compact board form: "1", "X", "Más 2,5", "1 −0,5", "1X".
 */
export function selectionLabel(
  q: {
    market_key: string;
    selection: string;
    line?: string | number | null | undefined;
    home?: string | undefined;
    away?: string | undefined;
  },
  short = false,
): string {
  const line = lineText(q.market_key, q.line);
  const vars = {
    line,
    home: q.home ?? t("common.home"),
    away: q.away ?? t("common.away"),
  };
  if (isCatalogueKey(q.market_key)) return catalogueSelection(q.market_key, q.selection, vars);
  // «Menos de 1 gol», not «1 goles» (UX-437)
  const one = !short && q.market_key === "OU" && toNumber(q.line) === 1 ? "One" : "";
  const key = `markets.${short ? "selectionShort" : "selection"}.${q.market_key}.${q.selection}${one}`;
  const fallback = line ? `${q.selection} ${line}` : q.selection;
  return translateOr(key, fallback, vars);
}

/**
 * A selection where nothing names its market - a line of a list -: what the five say on their own, and of a catalogue market what it
 * counts too, «Más de 9,5 córners», or its name before it (UX-581).
 */
export function selectionAlone(q: Parameters<typeof selectionLabel>[0]): string {
  const label = selectionLabel(q);
  if (!isCatalogueKey(q.market_key)) return label;
  const [code = "", period, subject] = q.market_key.split(".");
  const counted =
    period === "FT" && subject === "match" ? translateOr(`markets.counted.${code}`, "") : "";
  return counted ? `${label} ${counted}` : `${marketName(q.market_key)}: ${label}`;
}

/** A handicap of these lines says one thing and no stake comes back: its words, by the line. */
const HANDICAP_WORDS: Readonly<Record<string, string>> = {
  "0.5": "notLose",
  "-0.5": "win",
  "-1.5": "by2",
  "-2.5": "by3",
  "-3.5": "by4",
};

type Chosen = Parameters<typeof selectionLabel>[0];

/** «Rangers gana por dos goles o más», for «Rangers −1,5»; null when the market's own words are the best there are. */
function handicapInWords(q: Chosen): string | null {
  if (q.market_key !== "AH") return null;
  const team = q.selection === "Home" ? q.home : q.selection === "Away" ? q.away : undefined;
  const words = HANDICAP_WORDS[String(toNumber(q.line))];
  return team && words ? t(`markets.handicap.${words}`, { team }) : null;
}

/** «West Brom saca más córners», for «Más córners (1X2): West Brom» (UX-602): as the page of the pick says it. Null for a draw and for a half. */
function mostInWords(q: Chosen): string | null {
  const [code = "", period, subject] = q.market_key.split(".");
  const team = q.selection === "Home" ? q.home : q.selection === "Away" ? q.away : undefined;
  if (period !== "FT" || subject !== "match" || !team) return null;
  return translateOr(`markets.most.${code}`, "", { team }) || null;
}

/**
 * What heads a pick PrediGol gives: its market and what was chosen, in the words of the pick's own page (UX-597). The line of a handicap goes
 * then beside the market, which is how a bookmaker lists it. A price of a market keeps its notation: it is what its reader looks for there.
 */
export function pickHeading(q: Chosen): { market: string; choice: string } {
  const words = handicapInWords(q);
  return words === null
    ? { market: marketName(q.market_key), choice: mostInWords(q) ?? selectionLabel(q) }
    : { market: `${marketName(q.market_key)} ${lineText(q.market_key, q.line)}`, choice: words };
}

/** The same in a line of a list, where nothing names its market. */
export function pickAlone(q: Chosen): string {
  return handicapInWords(q) ?? mostInWords(q) ?? selectionAlone(q);
}

/** Why a selection did not pass the value gate. */
export function gateReason(code: string | null | undefined): string {
  return code ? translateOr(`markets.gate.${code}`, code) : "";
}

/** Why a block is empty (no_qualified_picks, no_value_now, ...). */
export function emptyReason(code: string | null | undefined): string {
  return code ? translateOr(`markets.reason.${code}`, code) : "";
}

export function riskLabel(risk: string | null | undefined): string {
  return risk ? translateOr(`markets.risk.${risk}`, risk) : "";
}

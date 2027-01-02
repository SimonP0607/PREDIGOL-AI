/**
 * The pure rules behind the product's records on screen: which selection is which, what a
 * result means, and the parlay slip a user is assembling (from one match or from several, at most twenty) and
 * what it adds up to - arithmetic only: the user's own parlay is never sent to an AI.
 *
 * Several selections of one match are one bet (IA-726): they share what happens in it, so neither their odds nor their chances are
 * multiplied. Only the server can count them, on the goals of the match: until it answers, this device says no total and no probability.
 */
import type {
  LegMarketKey,
  MarketKey,
  ParlayProgress,
  ParlayStatus,
  ParlayValidation,
  ResultStatus,
} from "@/lib/api/v1/types_records";
import type { TermKey } from "@/lib/glossary";
import { isCatalogueKey } from "@/product/shared/markets";

export const MAX_SLIP_LEGS = 20;
export const MIN_SLIP_LEGS = 2;

/** "2.50" / 2.5 / "2.5" are one line: compare lines as numbers, never as text. */
export function normLine(line: string | number | null | undefined): string {
  const n = Number(line ?? 0);
  return Number.isFinite(n) ? String(n === 0 ? 0 : n) : "0";
}

export interface SelectionRef {
  fixture_id: number;
  market_key: string;
  selection: string;
  line?: string | number | null | undefined;
}

export function selectionKey(s: SelectionRef): string {
  return `${s.fixture_id}|${s.market_key}|${s.selection}|${normLine(s.line)}`;
}

/** A quarter line (.25 / .75): a half-won leg has no clean meaning inside a parlay. */
export function isQuarterLine(line: string | number | null | undefined): boolean {
  const n = Math.abs(Number(line ?? 0) * 4);
  return Number.isFinite(n) && Math.round(n) % 2 === 1;
}

export type Tone = "pending" | "win" | "loss" | "neutral" | "live";

export function resultTone(status: ResultStatus): Tone {
  if (status === "WIN" || status === "HALF_WIN") return "win";
  if (status === "LOSS" || status === "HALF_LOSS") return "loss";
  if (status === "PUSH" || status === "VOID") return "neutral";
  return "pending";
}

/** The results a tick or a cross does not say by itself - given back, void, half won or half lost - with the term that explains each. */
export const RESULT_TERM: Partial<Record<ResultStatus, TermKey>> = {
  PUSH: "push",
  VOID: "void",
  HALF_WIN: "halfWon",
  HALF_LOSS: "halfLost",
};

export type ParlayOutcome =
  "scheduled" | "playing" | "winning" | "won" | "lost" | "void" | "building";

/**
 * One state for a parlay's result (plan Inicio 1.3): Por empezar (built, no leg has kicked off), En juego (a leg has
 * kicked off and nothing is decided), Va ganando (legs won, none lost, some still to play), Ganado, Perdido - plus
 * Anulado when it happens. A lost leg decides it at once, even with legs still to play. The state only turns ACTIVE
 * at the first kick-off (``picks/product_settlement.py``), so READY is never "en juego".
 */
export function parlayOutcome(
  status: ParlayStatus,
  progress?: ParlayProgress | null,
): ParlayOutcome {
  if (status === "WON" || status === "PARTIAL_VOID") return "won";
  if (status === "LOST") return "lost";
  if (status === "VOID") return "void";
  if (status === "BUILDING") return "building";
  if (progress === "LOST" || progress === "PARTIAL_LOST") return "lost";
  if (progress === "WON") return "won";
  if (status === "READY") return "scheduled";
  if (progress === "PARTIAL_WON") return "winning";
  return "playing";
}

export interface LegsCount {
  won: number;
  lost: number;
  pending: number;
  void: number;
  total: number;
}

/** How the legs stand, counted from their own results (a half win counts as won, a half loss as lost). */
export function countLegs(legs: ReadonlyArray<{ status: ResultStatus }>): LegsCount {
  const c: LegsCount = { won: 0, lost: 0, pending: 0, void: 0, total: legs.length };
  for (const l of legs) {
    if (l.status === "WIN" || l.status === "HALF_WIN") c.won += 1;
    else if (l.status === "LOSS" || l.status === "HALF_LOSS") c.lost += 1;
    else if (l.status === "PUSH" || l.status === "VOID") c.void += 1;
    else c.pending += 1;
  }
  return c;
}

/** A match that has kicked off cannot be saved, edited or added any more. */
export function hasStarted(
  m: { kickoff_at: string; status_group?: string | null | undefined },
  now: number = Date.now(),
): boolean {
  if (m.status_group && m.status_group !== "scheduled") return true;
  return Date.parse(m.kickoff_at) <= now;
}

// ── the slip ────────────────────────────────────────────────────────────────

export interface SlipLeg {
  key: string;
  fixture_id: number;
  market_key: LegMarketKey;
  selection: string;
  line: string;
  home: string;
  away: string;
  kickoff_at: string;
  /** A catalogue market's own words, as its page showed them (plan EA, EA-503): the five name theirs from the key. */
  label?: string | undefined;
  market_label?: string | undefined;
  /** The best price we showed when it was added (null: none known). */
  odds: string | null;
  bookmaker: string | null;
  /** PrediGol's probability for it when it was added (null or absent: not known). Shown, never sent to a model. */
  p_model?: string | null;
  /** The PrediGol pick it was taken from, if it was one: kept on its own, it goes to Mis picks as that pick. */
  pick_id?: number | undefined;
}

export type SlipAction =
  | { type: "toggle"; leg: Omit<SlipLeg, "key"> }
  | { type: "remove"; key: string }
  | { type: "clear" }
  | { type: "load"; legs: SlipLeg[] };

export interface SlipChange {
  legs: SlipLeg[];
  /** What happened, for the UI to say so: added, removed, replaced (the one it had in that market of the match), full. */
  effect: "added" | "removed" | "replaced" | "full" | "cleared" | "loaded";
}

/** The selection of `legs` in the same market of the same match: two of one market are a change of mind, two of two markets are one bet more. */
export function rivalOf(
  legs: readonly SlipLeg[],
  leg: Pick<SelectionRef, "fixture_id" | "market_key">,
): number {
  return legs.findIndex((l) => l.fixture_id === leg.fixture_id && l.market_key === leg.market_key);
}

/**
 * The selections by match, in the order each match came in, and each with its place in the parlay. Two or more of one match are one bet
 * (IA-726), and they are shown as one (UX-650).
 */
export function byMatch<L>(
  legs: readonly L[],
  matchOf: (leg: L) => number,
  placeOf: (leg: L, i: number) => number = (_, i) => i + 1,
): Array<{ match: number; legs: Array<{ leg: L; n: number }> }> {
  const all = new Map<number, Array<{ leg: L; n: number }>>();
  legs.forEach((leg, i) => {
    const match = matchOf(leg);
    const of = all.get(match) ?? [];
    of.push({ leg, n: placeOf(leg, i) });
    all.set(match, of);
  });
  return [...all].map(([match, of]) => ({ match, legs: of }));
}

/** Those of one match side by side: as they are shown, as the server numbers them and as they are saved. */
const besideTheirMatch = (legs: readonly SlipLeg[]): SlipLeg[] =>
  byMatch(legs, (l) => l.fixture_id).flatMap((m) => m.legs.map((x) => x.leg));

/** One leg per market of a match: adding a second selection of the same market replaces the first; another market of the match goes beside it. */
export function slipReduce(legs: readonly SlipLeg[], action: SlipAction): SlipChange {
  switch (action.type) {
    case "toggle": {
      const key = selectionKey(action.leg);
      if (legs.some((l) => l.key === key)) {
        return { legs: legs.filter((l) => l.key !== key), effect: "removed" };
      }
      const leg: SlipLeg = { ...action.leg, line: normLine(action.leg.line), key };
      const rival = rivalOf(legs, leg);
      if (rival >= 0) {
        const next = [...legs];
        next[rival] = leg;
        return { legs: next, effect: "replaced" };
      }
      if (legs.length >= MAX_SLIP_LEGS) return { legs: [...legs], effect: "full" };
      return { legs: besideTheirMatch([...legs, leg]), effect: "added" };
    }
    case "remove":
      return { legs: legs.filter((l) => l.key !== action.key), effect: "removed" };
    case "clear":
      return { legs: [], effect: "cleared" };
    case "load":
      return {
        legs: besideTheirMatch(action.legs.slice(0, MAX_SLIP_LEGS)),
        effect: "loaded",
      };
  }
}

/** How long taking legs out of the slip can be undone (plan UX, A1, defect F53: it happened at the first tap). */
export const UNDO_MS = 5_000;

/** What a change took out of the slip and can be put back: the legs exactly as they were before it. */
export interface SlipUndo {
  effect: "removed" | "cleared";
  before: SlipLeg[];
  /** How many legs went. */
  count: number;
}

/**
 * The undo a change offers: one that took legs out (a leg removed, the slip cleared), never one that added or
 * replaced. Any later change withdraws it, so putting it back is putting `before` back, as it was.
 */
export function undoOf(before: readonly SlipLeg[], change: SlipChange): SlipUndo | null {
  if (change.effect !== "removed" && change.effect !== "cleared") return null;
  const count = before.length - change.legs.length;
  return count > 0 ? { effect: change.effect, before: [...before], count } : null;
}

const MARKETS: readonly string[] = ["1X2", "OU", "BTTS", "AH", "DC"];

/** A slip read back from storage: anything malformed is dropped, never trusted. */
export function parseSlip(raw: string | null): SlipLeg[] {
  if (!raw) return [];
  let data: unknown;
  try {
    data = JSON.parse(raw);
  } catch {
    return [];
  }
  if (!Array.isArray(data)) return [];
  const out: SlipLeg[] = [];
  for (const x of data as Array<Record<string, unknown>>) {
    if (
      typeof x !== "object" ||
      x === null ||
      typeof x["fixture_id"] !== "number" ||
      typeof x["market_key"] !== "string" ||
      !(MARKETS.includes(x["market_key"]) || isCatalogueKey(x["market_key"])) ||
      typeof x["selection"] !== "string" ||
      typeof x["kickoff_at"] !== "string"
    ) {
      continue;
    }
    const leg = {
      fixture_id: x["fixture_id"],
      market_key: x["market_key"] as LegMarketKey,
      selection: x["selection"],
      line: normLine(x["line"] as string | number | undefined),
      home: typeof x["home"] === "string" ? x["home"] : "",
      away: typeof x["away"] === "string" ? x["away"] : "",
      kickoff_at: x["kickoff_at"],
      odds: typeof x["odds"] === "string" ? x["odds"] : null,
      bookmaker: typeof x["bookmaker"] === "string" ? x["bookmaker"] : null,
      p_model: typeof x["p_model"] === "string" ? x["p_model"] : null,
      ...(Number.isInteger(x["pick_id"]) ? { pick_id: x["pick_id"] as number } : {}),
      ...(typeof x["label"] === "string" ? { label: x["label"] } : {}),
      ...(typeof x["market_label"] === "string" ? { market_label: x["market_label"] } : {}),
    };
    out.push({ ...leg, key: selectionKey(leg) });
  }
  return slipReduce([], { type: "load", legs: dedupe(out) }).legs;
}

function dedupe(legs: SlipLeg[]): SlipLeg[] {
  return legs.filter((l, i) => rivalOf(legs, l) === i);
}

/** What the server answered for a selection: the odds it priced and when it captured them. */
export interface SeenLeg {
  odds?: string | null | undefined;
  odds_captured_at?: string | null | undefined;
}

/**
 * What is saved: each selection with the exact odds the screen showed and when the server captured them (plan CUOTAS,
 * phase 6). A selection the server has not priced goes without odds, so the server keeps its own newest price.
 */
export function savedBody(legs: readonly SlipLeg[], server: ReadonlyMap<string, SeenLeg>) {
  return legs.map((l) => {
    const seen = server.get(l.key);
    const odds = seen?.odds ?? null;
    const at = seen?.odds_captured_at ?? null;
    return {
      fixture_id: l.fixture_id,
      market_key: l.market_key,
      selection: l.selection,
      line: l.line,
      ...(odds && at ? { odds, odds_captured_at: at } : {}),
    };
  });
}

/** Whether two legs are of one match: what they pay and how likely they are together is for the server to say. */
export function sharesMatch(legs: readonly { fixture_id?: number | undefined }[]): boolean {
  const ids = legs.flatMap((l) => (l.fixture_id === undefined ? [] : [l.fixture_id]));
  return new Set(ids).size < ids.length;
}

/** The combined price of the legs that have one; null when any leg has none, or when two are of one match (their odds are not multiplied). */
export function slipOdds(legs: readonly SlipLeg[]): number | null {
  if (legs.length === 0 || sharesMatch(legs)) return null;
  let product = 1;
  for (const l of legs) {
    const o = l.odds === null ? NaN : Number(l.odds);
    if (!Number.isFinite(o) || o <= 1) return null;
    product *= o;
  }
  return Math.round(product * 1000) / 1000;
}

// ── what the slip adds up to: arithmetic on numbers already known, never a model call ──

export type DependencyLevel = "low" | "medium" | "high";
export type DependencyReason = "shared_team" | "measured_dependence" | "same_competition_day";
export const DEPENDENCY_LEVELS: readonly DependencyLevel[] = ["low", "medium", "high"] as const;
export const DEPENDENCY_REASONS: readonly DependencyReason[] = [
  "shared_team",
  "measured_dependence",
  "same_competition_day",
] as const;

/** A probability as the API sends it ("0.5432"): a number in (0, 1], otherwise null. */
export function toProbability(value: string | number | null | undefined): number | null {
  if (value === null || value === undefined || value === "") return null;
  const n = Number(value);
  return Number.isFinite(n) && n > 0 && n <= 1 ? n : null;
}

/**
 * Every leg wins, were the legs independent: the product of their PrediGol probabilities.
 * Null when there is no leg or any leg's probability is missing or invalid.
 */
export function slipProbability(
  legs: readonly { p_model?: string | number | null | undefined }[],
): number | null {
  if (legs.length === 0) return null;
  let product = 1;
  for (const l of legs) {
    const p = toProbability(l.p_model);
    if (p === null) return null;
    product *= p;
  }
  return product;
}

function teamKey(name: string): string {
  return name.trim().replace(/\s+/g, " ").toLowerCase();
}

/** Two legs of different matches share a team (by name, ignoring case and spacing): their results are linked. */
export function sharedTeamHint(
  legs: readonly { fixture_id?: number | undefined; home: string; away: string }[],
): boolean {
  const seen = new Set<string>();
  const matches = new Set<number>();
  for (const l of legs) {
    if (l.fixture_id !== undefined) {
      if (matches.has(l.fixture_id)) continue;
      matches.add(l.fixture_id);
    }
    const teams = new Set([teamKey(l.home), teamKey(l.away)].filter((k) => k !== ""));
    for (const team of teams) if (seen.has(team)) return true;
    for (const team of teams) seen.add(team);
  }
  return false;
}

export function isDependencyLevel(value: unknown): value is DependencyLevel {
  return (DEPENDENCY_LEVELS as readonly unknown[]).includes(value);
}

export function isDependencyReason(value: unknown): value is DependencyReason {
  return (DEPENDENCY_REASONS as readonly unknown[]).includes(value);
}

export interface DependencyView {
  level: DependencyLevel;
  /** Known reasons only, each once, in the server's order. */
  reasons: DependencyReason[];
}

/** What the server checked (POST /me/parlays/validate: rules and arithmetic, no AI). */
export type ServerCheck = Pick<
  ParlayValidation,
  "estimated_probability" | "dependency" | "correlation"
>;

/** The server's word on dependence; an answer without a level only said whether legs are independent. */
export function dependencyOf(server: ServerCheck): DependencyView | null {
  const level = server.dependency?.level;
  if (isDependencyLevel(level)) {
    const reasons = [...new Set(server.dependency?.reasons ?? [])].filter(isDependencyReason);
    return { level, reasons };
  }
  const independent = server.correlation?.independent;
  if (independent === false) return { level: "medium", reasons: [] };
  if (independent === true) return { level: "low", reasons: [] };
  return null;
}

/**
 * A probability said in parlays: of every hundred like this, how many would be right - of every thousand when they are fewer than one in a
 * hundred, and null when not even that: it is almost impossible.
 */
export function inHundreds(p: number): { of: 100 | 1000; count: number } | null {
  if (p >= 0.01) return { of: 100, count: Math.round(p * 100) };
  const count = Math.round(p * 1000);
  return count >= 1 ? { of: 1000, count } : null;
}

export interface SlipEstimate {
  /** Null: not known yet. "hint": the client saw two legs share a team; the server's answer replaces it. */
  dependency: (DependencyView & { source: "server" | "hint" }) | null;
  /**
   * Every leg wins. "server": PrediGol's estimate adjusted for the measured dependence; "product": the
   * plain product of the legs' probabilities, given only while nothing says the legs depend on each other.
   * Null: not known, or only a blind product of dependent legs was available.
   */
  probability: { value: number; source: "server" | "product" } | null;
}

/**
 * What the slip's summary may honestly say. The server's answer wins once it has one. Before it,
 * the client says what it can at once: a shared team means high dependence (and no product), and
 * otherwise the product of the legs' probabilities stands as a provisional figure. Never a blind
 * product when the dependence is medium or high, or could not be checked.
 */
export function slipEstimate(
  legs: readonly {
    fixture_id?: number | undefined;
    home: string;
    away: string;
    p_model?: string | number | null | undefined;
  }[],
  server: ServerCheck | null,
  failed = false,
): SlipEstimate {
  const oneMatch = sharesMatch(legs);
  const hint: SlipEstimate["dependency"] = sharedTeamHint(legs)
    ? { level: "high", reasons: ["shared_team"], source: "hint" }
    : oneMatch
      ? { level: "medium", reasons: [], source: "hint" }
      : null;
  const product = oneMatch ? null : slipProbability(legs);
  if (server) {
    const told = dependencyOf(server);
    const dependency: SlipEstimate["dependency"] = told ? { ...told, source: "server" } : hint;
    const estimated = toProbability(server.estimated_probability);
    if (estimated !== null)
      return { dependency, probability: { value: estimated, source: "server" } };
    const independent = dependency?.level === "low";
    return {
      dependency,
      probability: independent && product !== null ? { value: product, source: "product" } : null,
    };
  }
  return {
    dependency: hint,
    probability:
      !failed && hint === null && product !== null ? { value: product, source: "product" } : null,
  };
}

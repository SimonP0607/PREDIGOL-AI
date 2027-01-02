/**
 * A parlay's leg as every full parlay view draws it (LegRow): from PrediGol's recorded parlays (frozen when built)
 * and from the automatic builder (priced now). Pure, so the shapes are tested apart from the components.
 */
import type { Dec } from "@/lib/api/v1/types";
import type { BuilderLeg } from "@/lib/api/v1/types_builder";
import type { ReadingFact } from "@/lib/api/v1/types_reading";
import type {
  MarketKey,
  MatchRef,
  ParlayRecordLeg,
  ResultStatus,
} from "@/lib/api/v1/types_records";
import type { Pickable } from "@/product/records/pickable";
import { selectionLabel } from "@/product/shared/markets";
import { serverWhy } from "@/product/shared/serverWhy";
import type { WhyNumbers } from "./LegWhy";

export interface LegView {
  n: number;
  match: MatchRef;
  /** How it ended; the builder's are always still to be decided. */
  status: ResultStatus;
  market_key: string;
  selection: string;
  line: Dec;
  odds: Dec;
  bookmaker: string | null;
  pick_id?: number | null | undefined;
  why: WhyNumbers;
  /** A fact of the match's reading that stands behind the leg (a recorded parlay's, plan de Inicio 2.4b); none: no line. */
  fact?: ReadingFact | null | undefined;
  /** IA-295: Intelligence's short why of the leg, in the reader's language; it replaces the reading's fact when present. */
  serverWhy?: string | null | undefined;
  /** IA-726: whether the reading of its match still holds it, while it is to be played. */
  now?: ParlayRecordLeg["reading_now"] | undefined;
}

export function legLabel(leg: Pick<LegView, "market_key" | "selection" | "line" | "match">) {
  return selectionLabel({
    market_key: leg.market_key,
    selection: leg.selection,
    line: leg.line,
    home: leg.match.home.name,
    away: leg.match.away.name,
  });
}

export function pickableOfView(leg: LegView): Pickable {
  return {
    fixture_id: leg.match.fixture_id,
    market_key: leg.market_key as MarketKey,
    selection: leg.selection,
    line: leg.line,
    kickoff_at: leg.match.kickoff_at,
    status_group: leg.match.status_group,
    home: leg.match.home.name,
    away: leg.match.away.name,
    odds: leg.odds,
    bookmaker: leg.bookmaker,
    pick_id: leg.pick_id ?? null,
    p_model: leg.why.p_model,
  };
}

export function viewOfRecord(leg: ParlayRecordLeg): LegView {
  return {
    n: leg.leg_no,
    match: leg.match,
    status: leg.status,
    market_key: leg.market_key,
    selection: leg.selection,
    line: leg.line,
    odds: leg.odds,
    bookmaker: leg.bookmaker,
    pick_id: leg.pick_id,
    why: {
      p_model: leg.p_model,
      p_low: leg.p_low,
      p_market: leg.p_market,
      odds: leg.odds,
      bookmaker: leg.bookmaker,
      ai: leg.ai ?? null,
    },
    fact: leg.why ?? null,
    serverWhy: serverWhy(leg.why_short),
    now: leg.reading_now,
  };
}

export function viewOfBuilt(leg: BuilderLeg, n: number): LegView {
  return {
    n,
    match: {
      fixture_id: leg.fixture_id,
      kickoff_at: leg.kickoff_at,
      status_group: "scheduled",
      competition: leg.competition,
      home: leg.home,
      away: leg.away,
      score_home: null,
      score_away: null,
    } as MatchRef,
    status: "PENDING",
    market_key: leg.market_key,
    selection: leg.selection,
    line: leg.line,
    odds: leg.odds,
    bookmaker: leg.bookmaker,
    pick_id: leg.pick_id,
    why: {
      p_model: leg.p_model,
      p_low: leg.p_low,
      p_market: leg.p_market,
      odds: leg.odds,
      bookmaker: leg.bookmaker,
      books: leg.n_bookmakers,
      ai: leg.ai ?? null,
    },
    serverWhy: serverWhy(leg.why),
  };
}

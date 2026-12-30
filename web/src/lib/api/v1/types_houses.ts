/**
 * Which houses and markets have each match (UX-568, «Mis casas y mercados»), as GET /odds/houses returns it. Mirrors
 * fbi.api.contracts.houses. The same answer for every reader: the page keeps the ones they chose.
 */
import type { Dec } from "./types";
import type { ExchangeKey } from "./types_exchanges";
import type { OddsBookmaker, OddsExchange } from "./types_odds_explorer";

export interface MatchHouses {
  fixture_id: number;
  /** The bookmakers that price who wins the match, by the provider's id (`BookmakerBadge.provider_id`). */
  bookmakers: number[];
  exchanges: ExchangeKey[];
}

export interface DayHouses {
  matches: MatchHouses[];
  bookmakers: OddsBookmaker[];
  exchanges: OddsExchange[];
  generated_at: string;
}

/** What a house pays now, by PrediGol's id (`BookmakerBadge.id`). */
export interface HousePrice {
  bookmaker_id: number;
  name: string;
  odds: Dec;
}

/** What a market pays now, after its fee. */
export interface ExchangePrice {
  key: ExchangeKey;
  name: string;
  odds: Dec;
}

/** GET /picks/{id}/houses: every house and every market that prices a pick's selection now; none once its match starts. */
export interface PickHouses {
  pick_id: number;
  houses: HousePrice[];
  exchanges: ExchangePrice[];
}

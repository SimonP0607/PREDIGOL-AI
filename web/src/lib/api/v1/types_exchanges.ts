/**
 * The prices of a match at the exchanges (IA-603; `GET /matches/{id}/exchanges`, 404 unless FBI_EXCHANGES is `on`): Kalshi and
 * Polymarket, two prediction markets, and Smarkets, a betting exchange, where people trade with each other. They stand beside the
 * houses and apart from them: none counts in the best price, in the consensus nor in Mi parlay.
 *
 * A market is named as in `MatchOddsBook`: the same `key`, `period`, `line` (the home team's in a handicap) and `selection`, so a row
 * of an exchange goes under the houses' of the same line. Without any price: `empty` with `sin_cuotas_de_mercados`. Read with
 * `getJson` from the lazy chunk of the tab that draws it (UX-178).
 */
export type ExchangeKey = "kalshi" | "polymarket" | "smarkets";

export interface ExchangeSeen {
  key: ExchangeKey;
  /** As it is written: Kalshi, Polymarket, Smarkets. */
  name: string;
  /** `prediction`: a prediction market. `betting`: an exchange where people bet with each other. */
  kind: "prediction" | "betting";
  /** The hour of all its prices: a match is read whole. */
  read_at: string;
  /** `stale`: a reading was missed since. After the kick-off, `current` is the last price before it. */
  state: "current" | "stale";
  prices: number;
}

export interface ExchangeSelection {
  /** As in the book of prices; `Player` in a player market, with the name in `player`. */
  selection: string;
  player: string | null;
}

export interface ExchangePrices {
  exchange: ExchangeKey;
  /** What each selection pays after the exchange's fee, in the order of `selections`: what can be set against a house's. */
  odds: (string | null)[];
  /** The same before the fee: the price as it stands there. */
  asked: (string | null)[];
}

export interface ExchangeLine {
  line: string | null;
  selections: ExchangeSelection[];
  exchanges: ExchangePrices[];
}

export interface ExchangeMarket {
  key: string;
  family: string;
  period: "FT" | "1H" | "2H" | "INTERVAL";
  lines: ExchangeLine[];
}

export interface MatchExchanges {
  fixture_id: number;
  kickoff_at: string;
  exchanges: ExchangeSeen[];
  markets: ExchangeMarket[];
}

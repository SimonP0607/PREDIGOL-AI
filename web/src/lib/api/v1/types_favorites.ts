/**
 * A reader's favourite leagues, teams, players and markets, the welcome and the hints (plan UX, A13 and 3.1), as the API
 * returns them. Mirrors fbi.api.contracts.favorites. The favourites order and filter what a reader is shown; they never
 * change a pick, a probability, a state or a price.
 */
import type { ExchangeKey } from "./types_exchanges";
import type { CompetitionBadge, TeamBadge } from "./types_product";
import type { FollowedMarketKey } from "./types_records";

/** A player the reader follows or can follow: the id the line-ups carry (`player_id`). */
export interface PlayerBadge {
  id: number;
  name: string;
  position: string | null;
  /** The team of the player's latest line-up in a league PrediGol follows, to tell two of one name apart. */
  team: string | null;
}

/**
 * A house of «Mis casas» (BE-132; AP-P10; DM-08). Two ids: PrediGol's (`id`, the one Mercados gives in `books[].bookmaker_id`
 * and the one `PUT /me/favorites` takes) and the provider's (`provider_id`, the one Cuotas gives).
 */
export interface BookmakerBadge {
  id: number;
  provider_id: number;
  name: string;
  /** A closing price in a match of the last 30 days; a house the reader keeps stays when it stops pricing. */
  recent: boolean;
  /** In Coljuegos' list of authorised operators (UX-568). Absent from an API older than the page. */
  licensed?: boolean;
}

/** A prediction market or a betting exchange: people trade with each other there, beside the houses and apart from them (UX-568). */
export interface ExchangeBadge {
  key: ExchangeKey;
  name: string;
  kind: "prediction" | "betting";
}

export interface FavoritesView {
  /** The followed teams whose bell is off (decision 8): no line-up notice, out of the day's summary. Absent from an older API. */
  muted_teams?: number[];
  /** The leagues the reader follows, in the order chosen. */
  leagues: CompetitionBadge[];
  teams: TeamBadge[];
  /** The players the reader follows, in the order chosen. */
  players: PlayerBadge[];
  /** The markets the reader follows (the ones they read most), in the order chosen. */
  markets: FollowedMarketKey[];
  /**
   * The markets of a match's catalogue the reader follows (`corners_over_under.FT.match`: code, period, subject), in the
   * order chosen (CUOTAS, BE-025). Apart from `markets`, the five classic ones. Absent from an older API.
   */
  catalog_markets?: string[];
  /** The followed teams with no match of a league PrediGol follows in the window (AP-B06): Home says why they do not appear. */
  idle_teams?: number[];
  /** True while the reader has chosen none: the ones suggested for Colombia, labelled as suggested. */
  suggested: boolean;
  max_leagues: number;
  max_teams: number;
  max_players: number;
  max_markets: number;
  max_catalog_markets?: number;
  /** FBI_PERSONALIZATION: false gives every reader the common view (Home without «Hoy en tus ligas»). */
  personalization: boolean;
  /** «Mis casas» (BE-132), in the order chosen; empty while FBI_MY_BOOKS is off. Absent from an older API. */
  bookmakers?: BookmakerBadge[];
  max_bookmakers?: number;
  /** The markets the reader uses beside their houses (UX-568), in the order chosen. Absent from an older API. */
  exchanges?: ExchangeBadge[];
}

export interface FavoritesIn {
  leagues: number[];
  teams: number[];
  /** Left out: the players the reader follows stay (a page from before 3.1 never clears them); [] clears them. */
  players?: number[];
  /** Left out: the markets the reader follows stay; [] clears them. */
  markets?: FollowedMarketKey[];
  /** Left out: the catalogue markets the reader follows stay (a page from before BE-025 never clears them); [] clears them. */
  catalog_markets?: string[];
  /** «Mis casas» (BE-132), PrediGol's ids: left out, the houses stay; [] clears them. Ignored while FBI_MY_BOOKS is off. */
  bookmakers?: number[];
  /** The markets the reader uses (UX-568): left out, they stay; [] clears them. */
  exchanges?: ExchangeKey[];
}

export interface FavoriteOptions {
  /** Every league PrediGol follows, by country and name. */
  leagues: CompetitionBadge[];
  /**
   * Teams whose name matches the search (two letters or more, without accents or case), at most 20: the ones with matches of
   * a league PrediGol follows first, then the rest (AP-B06).
   */
  teams: TeamBadge[];
  /** Among `teams`, the ones with no match of those leagues: the picker says «Todavía sin partidos que sigamos». */
  idle_teams?: number[];
  /** Players who appeared in a line-up of those leagues whose name matches the search (three letters or more), at most 20. */
  players: PlayerBadge[];
  /** «Mis casas» (BE-132): the houses with a price in the last 30 days, by name, and the kept ones that no longer price. */
  bookmakers?: BookmakerBadge[];
  /** The markets a reader may keep beside their houses (UX-568); none while they are off. */
  exchanges?: ExchangeBadge[];
}

export type WelcomeStep = "football" | "houses" | "about";
export type HintKey = "picks" | "match" | "parlay" | "my_picks";

export interface OnboardingState {
  welcome_due: boolean;
  /** football: the favourites; houses: «Mis casas y mercados», and about: «Qué es PrediGol» - only for a new account. */
  welcome_steps: WelcomeStep[];
  onboarded_at: string | null;
  hints_seen: string[];
}

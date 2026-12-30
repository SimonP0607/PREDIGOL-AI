/**
 * «Cómo funciona PrediGol» (plan de cierre UX, 1.6; UX-516): the cards that explain the app - what each part is, how it is read, an
 * example and where to see it - in the order of the menu, and after them what its numbers mean. The words live in the catalogue
 * (helpbook.howItWorks.cards.<id>); this file says which cards there are, in what order, where each one leads and which glossary
 * terms it shows inside, so that the welcome, the tour, the help and the empty states can all point to one place instead of
 * repeating the explanation.
 */
import type { TermKey } from "@/lib/glossary";

export const HOW_PATH = "/help/how-it-works";

/** The parts of PrediGol, as the menu orders them. */
export const HOW_PARTS = [
  "home",
  "matches",
  "analysis",
  "news",
  "picks",
  "parlays",
  "odds",
  "myPicks",
  "stats",
  "streaks",
  "favorites",
] as const;

/** What its numbers and its words mean. */
export const HOW_NUMBERS = ["probabilities", "markets", "states"] as const;

export const HOW_CARD_IDS = [...HOW_PARTS, ...HOW_NUMBERS] as const;

export type HowCardId = (typeof HOW_CARD_IDS)[number];

export interface HowCard {
  id: HowCardId;
  /** The page that shows it. */
  to: string;
  /** The glossary term the card opens at the foot. */
  term: TermKey;
  /** The terms shown inside the card with their one definition: the kinds of bet and how a pick ends. */
  shows?: readonly TermKey[];
}

const CARDS: Record<HowCardId, Omit<HowCard, "id">> = {
  home: { to: "/home", term: "pick" },
  matches: { to: "/matches", term: "forecast" },
  analysis: { to: "/matches", term: "forecast" },
  news: { to: "/news", term: "pick" },
  picks: { to: "/picks", term: "value" },
  parlays: { to: "/parlays", term: "parlay" },
  odds: { to: "/odds", term: "bestOdds" },
  myPicks: { to: "/my-picks", term: "settlement" },
  // Plan EA, EA-602: how a team's and a player's statistics are read, with the words of their pages (UX-511).
  stats: { to: "/teams", term: "percentile" },
  // what already happened (UX-522): the term at its foot says what a forecast is, which this is not
  streaks: { to: "/streaks", term: "forecast" },
  favorites: { to: "/profile", term: "forecast" },
  probabilities: { to: "/matches", term: "probability" },
  markets: {
    to: "/odds",
    term: "market",
    shows: ["market1x2", "overUnder", "btts", "asianHandicap", "doubleChance"],
  },
  states: {
    to: "/my-picks",
    term: "settlement",
    shows: ["pending", "inPlay", "won", "lost", "push", "halfWon", "halfLost", "void"],
  },
};

export const HOW_CARDS: readonly HowCard[] = HOW_CARD_IDS.map((id) => ({ id, ...CARDS[id] }));

/** The anchor of a card on its page: /help/how-it-works#card-picks. */
export function cardAnchor(id: HowCardId): string {
  return `card-${id}`;
}

/**
 * The structured reading of a match (plan UX, A9), as the API returns it. Mirrors fbi.api.contracts.reading: six sections of
 * facts, each a stable code with its parameters and a reference to where it comes from. The page writes every fact in the
 * reader's language from its own templates (src/product/reading) - and, when the API sends one, shows the chronicle (A11,
 * UX-025): the story of the match - the lead, a paragraph for each side, the head-to-head and what could go wrong - written in
 * Spanish and English by PrediGol's AI and checked sentence by sentence against the match's facts and news.
 */
import type { Iso, TeamRef } from "./types";

/** The six sections of the structured reading. */
export type BaseSectionKey = "summary" | "context" | "data" | "market" | "risks" | "conclusion";
/** The six, then the three derived from them (UX-011): key points, why there is value, the factors that stand out. */
export type ReadingSectionKey = BaseSectionKey | "key_points" | "value" | "factors";
/**
 * The sections of the chronicle, in order: the lead, a paragraph for each side, the head-to-head, the markets to watch (IA-535: counts of
 * matches played, written by the code; only while FBI_NARRATIVE_MARKETS is on) and the risks.
 */
export type NarrativeSectionKey =
  | "summary"
  | "home"
  | "away"
  | "h2h"
  | "markets"
  /** What may be expected: the calibrated forecast of the page's conclusion, in words (IA-546; only with FBI_NARRATIVE_OUTLOOK on). */
  | "outlook"
  | "risks";
export type ReadingParam = string | number | boolean | string[] | null;

export interface ReadingFact {
  code: string;
  params: Record<string, ReadingParam>;
  /** packet:<block> (the match packet PrediGol Intelligence stored), forecast:<market> or pick:<id> (a pick PrediGol published). */
  ref: string;
}

export interface ReadingSection {
  key: ReadingSectionKey;
  facts: ReadingFact[];
}

export interface NarrativeSentence {
  text: string;
  /** What it rests on: P:<fact> (a fact of the match's story) or E:<id> (a news item of the match). Never empty. */
  refs: string[];
}

export interface NarrativeSection {
  key: NarrativeSectionKey;
  sentences: NarrativeSentence[];
}

/** The outlet of a piece of news the chronicle tells. */
export interface NarrativeSource {
  name: string;
}

export interface ReadingNarrative {
  version: string;
  /** When PrediGol's AI wrote it. */
  written_at: Iso;
  /** The moment of the data it was written from: «Escrito con datos de las 12:30». */
  data_at: Iso;
  /** In order: summary, home, away, h2h, markets, risks - each only when the match has something to say there. */
  es: NarrativeSection[];
  en: NarrativeSection[];
  /** The outlets of the news it tells, once each («Fuentes»). Older answers omit it. */
  sources?: NarrativeSource[];
  /**
   * True once the match has started and the last pre-match data told a slightly different story: the newest chronicle written
   * before kick-off, kept as it was (IA-261). Older answers omit it.
   */
  kept_from_before_kickoff?: boolean;
  /**
   * IA-589: true for the minutes in which the match's data already say something this chronicle does not: it is the one written before,
   * with its own `data_at`, and the next is on its way. Before, the reader had none in the meantime. Older answers omit it.
   */
  refreshing?: boolean;
  /**
   * IA-343: `full` (by default) is the chronicle PrediGol's AI wrote; `basic` is what the match's data say, sentence by sentence,
   * written by the code (FBI_USER_NARRATIVE_BASIC): the same sections, no sources - shown as a data summary, never as the AI's.
   * Its `risks`, and the last sentence of the other's, say only what PrediGol does not have of the match (IA-533). Older answers omit it.
   */
  level?: "full" | "basic";
}

/** Where a rival ends against a side: behind it on points, level with it, or above it. */
export type CombinationStanding = "behind" | "level" | "above";

/** A club whose order with the side is still open. */
export interface CombinationRival {
  team: TeamRef;
  /** The points it has, before the matches it has left. */
  points: number;
  /** The matches it has left in this table: 1 almost always. */
  left: number;
  /** The one match it has left; null when it has more than one. */
  match: { fixture_id: number; home: TeamRef; away: TeamRef; kickoff_at: Iso | null } | null;
  /** Where each result of that match leaves it, against the side with THIS result of its own; null with more than one match left. */
  if_wins: CombinationStanding | null;
  if_draws: CombinationStanding | null;
  if_loses: CombinationStanding | null;
  /** The points from its matches left that leave it level (null: it cannot end level), and the fewest that put it above (null: it cannot). */
  level_with: number | null;
  above_with: number | null;
}

/** What one result of the side's gives it. */
export interface CombinationResult {
  result: "win" | "draw" | "loss";
  /**
   * `in`: reached whatever the others do; `out`: lost whatever they do; `level`: it ends level on points for the place with clubs that have
   * no match left, and only the regulation's criteria decide (`ties`); `others`: it depends on the matches of `rivals`.
   */
  state: "in" | "out" | "level" | "others";
  /** The points it ends with. This and the rest, only with `others`. */
  points: number | null;
  /**
   * At least so many of `rivals` have to end BEHIND the side: then the objective is reached for sure, whatever the tie-breaks. Null when no
   * combination does it (`certain` false) - and with `others` and no `rivals`: it was not counted exactly, and nothing more than «it depends
   * on other results» can be said.
   */
  behind: number | null;
  /**
   * At least so many of `rivals` have to end NOT ABOVE it (behind or level), or it is lost. With enough not above and not enough behind,
   * clubs end level on points for the place and the regulation's criteria decide (`ties`).
   */
  not_above: number | null;
  /** False: no combination puts enough of them behind - the most the side can get is to end level on points and win on the criteria. */
  certain: boolean | null;
  rivals: CombinationRival[];
}

export interface CombinationObjective {
  /** The `_direct` ones: another way stays open below that line (a play-off). `advance_playoff`: a place in the play-off at least. */
  code:
    | "title"
    | "promotion"
    | "promotion_direct"
    | "stay_up"
    | "stay_up_direct"
    | "advance"
    | "advance_direct"
    | "advance_playoff";
  phase:
    | "final"
    | "semi_finals"
    | "quarter_finals"
    | "round_of_16"
    | "round_of_32"
    | "semi_final_groups"
    | "title_group"
    | null;
  /** Finishing within the first so many places of the table. */
  within: number;
  /** The objective as something to reach, in the chronicle's own words: «clasificarse para la final» / "go through to the final". */
  es: string;
  en: string;
  /** win, draw, loss: always the three, in this order. */
  results: CombinationResult[];
}

export interface CombinationSide {
  team: TeamRef;
  place: number | null;
  /** Level with another club after every criterion: the place is not decided. */
  place_shared: boolean;
  points: number;
  /** Those still open, the tightest first. */
  objectives: CombinationObjective[];
}

/** What each side's last match of its table needs of the other matches (IA-525). No probability, nor how many combinations serve. */
export interface MatchCombinations {
  computed_at: Iso;
  /** The regulation's criteria for clubs level on points, with the codes of the «Formato» tab. */
  ties: string[];
  /** Its other list when only two clubs are level; empty: the same. */
  ties_of_two: string[];
  home: CombinationSide | null;
  away: CombinationSide | null;
}

export interface MatchReading {
  fixture_id: number;
  version: string;
  /** False: PrediGol has not gathered the match's context yet; the reading has the forecast and says so in its risks. */
  complete: boolean;
  data_at: Iso | null;
  forecast_at: Iso | null;
  /**
   * In order: the six (a section without facts is left out, risks never is), then - each only when it has facts - the
   * derived ones: key_points, value, factors (UX-011). The narrative never reads those three.
   */
  sections: ReadingSection[];
  /**
   * The chronicle of THIS match's story (A11, UX-025), or null: none written for it yet, the owner keeps it off, or it failed
   * its checks - the facts above are then the whole reading. Older answers omit it.
   */
  narrative?: ReadingNarrative | null;
  /**
   * Proposed by Intelligence on 11-dic-2026 and accepted by UX: `written` (there is a narrative), `pending` (the match has a story and
   * its chronicle does not exist yet or is being rewritten) or `insufficient` (a side lacks its latest results: there is no story to
   * tell - said as such, never as a chronicle). Not sent yet: absent, the page reads `narrative` alone, as before.
   */
  narrative_state?: "written" | "pending" | "insufficient";
  /**
   * IA-525: the combinations of results, as a table - only where this match is a side's LAST in its table and what it plays for depends on
   * other matches too; null (nearly always) or absent (older answers) otherwise. As the chronicle, it is of before kick-off.
   */
  combinations?: MatchCombinations | null;
}

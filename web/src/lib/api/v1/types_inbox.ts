/** «Avisos»: the reader's inbox (plan maestro UX/UI 2026, decision 1). Mirrors fbi.api.contracts.push (BE-041). */
import type { Iso } from "./types";
import type { NoticeCategory } from "./types_push";
import type { ResultStatus } from "./types_records";

export type InboxFilter = "all" | "picks" | "matches" | "account";
export type InboxCategory = Exclude<NoticeCategory, "test">;

export interface InboxSide {
  id: number;
  name: string;
  logo_url: string | null;
  is_national: boolean;
}

/** The match a notice is about, as it stands now (UX-594): what is written above everything that was told of it. */
export interface InboxMatch {
  fixture_id: number;
  home: InboxSide;
  away: InboxSide;
  status_group: string;
  status_short: string;
  kickoff_at: Iso;
  goals_home: number | null;
  goals_away: number | null;
}

export interface InboxItem {
  id: number;
  category: InboxCategory;
  title: string;
  body: string;
  /** How what a «result» notice tells ended (UX-517); absent from an API of before, null for the other kinds. */
  outcome?: Exclude<ResultStatus, "PENDING"> | null;
  /** The page of PrediGol it opens: a path. */
  url: string;
  at: Iso;
  read: boolean;
  /** The match it is about, in `matches`. */
  match_id: number | null;
  /** The minute it tells, «78'»; null for what has only its hour. */
  moment: string | null;
  /** What it adds under its match, whose name and score are already there. */
  line: string | null;
}

export interface Inbox {
  items: InboxItem[];
  matches: InboxMatch[];
  total: number;
  /** Unread cards in all, whatever the filter, a match being one: the bell's figure. */
  unread: number;
  next_offset: number | null;
}

export interface InboxUnread {
  unread: number;
}

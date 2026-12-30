/** «Avisos»: the reader's inbox (plan maestro UX/UI 2026, decision 1). Mirrors fbi.api.contracts.push (BE-041). */
import type { Iso } from "./types";
import type { ResultStatus } from "./types_records";

export type InboxFilter = "all" | "picks" | "matches" | "account";
export type InboxCategory =
  "result" | "goals" | "lineup" | "digest" | "picks" | "pools" | "reminder" | "account";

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
}

export interface Inbox {
  items: InboxItem[];
  total: number;
  /** Unread ones in all, whatever the filter: the bell's figure. */
  unread: number;
  next_offset: number | null;
}

export interface InboxUnread {
  unread: number;
}

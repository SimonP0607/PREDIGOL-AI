/**
 * The readers' notices on their devices (plan UX, B7; section 34; UX-594): whether they can be offered, the browsers a reader
 * allowed, how much they are told, of which team and at what hours, the bell of a match, and the owner's counts in
 * /admin/product. Mirrors backend/src/fbi/api/contracts/push.py. A device never comes back with its push service's address
 * nor its keys.
 */
import type { Iso } from "./types";

export type PushFamily = "chrome" | "firefox" | "safari" | "edge" | "other";
export type PushSystem = "android" | "ios" | "windows" | "macos" | "linux" | "other";
/** What a team tells. `lineup` brings its match that changes hour or is put off too; `story` is the chronicle. */
export type TeamTopic = "lineup" | "start" | "goals" | "reds" | "half" | "end" | "story";
/** What a reader switches on and off. The bell's reminders exist only when they ring it, and their security is always told. */
export type PushCategory =
  TeamTopic | "saved_goals" | "result" | "picks" | "pools" | "challenge" | "digest" | "account";
export type NoticeCategory = PushCategory | "change" | "security" | "reminder" | "test";
/** «Lo importante», «Todo» or «Elijo yo»: what matters until the reader says otherwise. */
export type PushLevel = "important" | "all" | "mine";
/** Of one team: as in their profile, what they chose for it, or nothing. */
export type TeamMode = "profile" | "own" | "none";

export interface PushTeam {
  team_id: number;
  mode: TeamMode;
  /** What they get of it, whichever way it was decided. */
  topics: TeamTopic[];
}

export interface PushDevice {
  id: number;
  family: PushFamily;
  system: PushSystem;
  /** Subscribed from the installed app (an iPhone needs it). */
  installed: boolean;
  created_at: Iso;
  /** The last notice its push service took. */
  last_ok_at: Iso | null;
}

/** What they get, whichever level says it. */
export type PushCategories = Record<PushCategory, boolean>;

export interface PushState {
  /** FBI_PUSH on and PrediGol's VAPID key set (P12): false hides every invitation. */
  available: boolean;
  /** The application server key the browser subscribes with (base64url). */
  public_key: string | null;
  devices: PushDevice[];
  level: PushLevel;
  categories: PushCategories;
  /** The teams they follow, in their order. */
  teams: PushTeam[];
  /** The quiet hours, in the reader's zone ("22:00", "07:00"): what falls inside waits. From one to the same: none. */
  quiet_start: string;
  quiet_end: string;
}

/** What «¿No te llegan los avisos?» looks at on the server's side; the browser's own permission, the page sees itself. */
export interface PushCheck {
  devices: number;
  /** The last notice that left for a device, or that could not reach any. */
  last_title: string | null;
  last_at: Iso | null;
  last_arrived: boolean | null;
  teams: number;
  teams_muted: number;
  quiet_now: boolean;
  quiet_start: string;
  quiet_end: string;
}

/** PushSubscription.toJSON() of the browser, with what the page knows of it. */
export interface PushSubscribeIn {
  endpoint: string;
  keys: { p256dh: string; auth: string };
  family: PushFamily;
  system: PushSystem;
  installed: boolean;
}

/** This browser (its address) or another of the list (its id). */
export interface PushUnsubscribeIn {
  endpoint?: string | null;
  device_id?: number | null;
}

export type PushCategoriesIn = Partial<PushCategories>;

export type AlertMinutes = 15 | 30 | 60;

/** The bell of a match for this reader. */
export interface MatchAlert {
  fixture_id: number;
  on: boolean;
  minutes_before: AlertMinutes | null;
  kickoff_at: Iso | null;
  /** Also each of its goals and its end (UX-594). */
  goals: boolean;
  /** Also when it starts and its half-time. */
  more: boolean;
  /** Nothing of it, even if they follow one of its teams or saved something in it. */
  muted: boolean;
}

export type MatchAlertIn = Pick<MatchAlert, "minutes_before" | "goals" | "more" | "muted">;

export interface PushFamilyCount {
  family: PushFamily;
  system: PushSystem;
  devices: number;
}

export interface PushCategoryCount {
  category: NoticeCategory;
  sent: number;
  dropped: number;
}

/** The owner's view: live devices and the last 7 days of notices - counts, never who. */
export interface PushOverview {
  available: boolean;
  /** Readers with at least one live device. */
  readers: number;
  devices: PushFamilyCount[];
  notices: PushCategoryCount[];
  /** Devices their push service dropped in the last 7 days (404/410). */
  gone: number;
}

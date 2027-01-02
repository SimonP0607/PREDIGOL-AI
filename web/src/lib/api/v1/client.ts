import { reportApiFailure } from "@/lib/observability";
import { API_BASE_URL } from "@/lib/api/mode";
import { noteRefreshing, REFRESHING } from "@/lib/api/freshen";
import { takeEarly } from "@/lib/early";
import { ownWords } from "@/lib/i18n/ownWords";
import { keeperFiguresHeld } from "./keeperFigures";
import { markTrouble } from "@/lib/feedback/session";
import type { KeptExplanation } from "./types_kept_explanation";
import type { IdeaPicks } from "./types_idea_picks";
import type { MatchMarkets, MatchProfile } from "./types_profile";
import type { CatalogCategory, MarketCatalog } from "./types_market_catalog";
import type {
  MatchOddsBook,
  MatchOddsBookQuery,
  OddsBoardPage,
  OddsBoardQuery,
  OddsFamilies,
  OddsFamiliesQuery,
  OddsHealth,
  OddsStatus,
  OddsMovement,
  OddsMovementQuery,
} from "./types_odds_explorer";
import type { BuilderQuery, BuiltParlay } from "./types_builder";
import type { MarketProbs, StatsContext, StatsProfile, StatsScope } from "./types_stats";
import type { Availability, AvailabilityPrivate } from "./types_availability";
import type { MatchPeriodStats } from "./types_period_stats";
import type { CalendarFeedMade, CalendarFeedStatus } from "./types_calendar_feed";
import type { SearchV2 } from "./types_search";
import type { ProviderUsage } from "./types_provider_usage";
import type { EvaluationBoard } from "./types_evaluation_board";
import type { SelectionFunnel } from "./types_funnel";
import type { AgentsOverview, MatchState } from "./types_ai_agents";
import type { AttributionOverview } from "./types_ai_attribution";
import type { EntityResearchOverview } from "./types_ai_research";
import type {
  AdminPrivacyRequest,
  ConsentPurpose,
  ConsentState,
  ConsentsIn,
  ExportDocument,
  LegalDocument,
  LegalDocumentName,
  PrivacyAnswerIn,
  PrivacyRequest,
  PrivacyRequestIn,
  ReauthIn,
} from "./types_customer";
import type {
  NotificationPreferences,
  NotificationPreferencesIn,
  MessageStatus,
  MessagePreviewIn,
  MessageTestOut,
  OutboxPreview,
  OutboxSummary,
  UnsubscribeResult,
} from "./types_messaging";
import type { ProductOverview } from "./types_events";
import type {
  AdminCoupon,
  AdminCoupons,
  AdminMembership,
  CouponCreateIn,
  CouponRedeemed,
  MyMembership,
  PaymentIn,
  PaymentRecorded,
  PlanPrice,
} from "./types_membership";
import type {
  AdminPaymentRequest,
  AdminPaymentRequests,
  ApproveIn,
  MyPaymentRequests,
  PaymentRequestIn,
  PaymentRequestView,
  RejectIn,
} from "./types_payment_requests";
import type {
  AgentRuns,
  AgentRunsQuery,
  ContraCode,
  Contradictions,
  ShadowArms,
  ShadowFile,
} from "./types_ai_shadow";
import type { StorageOverview } from "./types_storage";
import type {
  IntelCalibration,
  IntelCosts,
  IntelDay,
  IntelDecisionDetail,
  IntelDecisionRow,
  IntelDossier,
  IntelFactorsRegistry,
  IntelMarketMatrix,
  IntelMarketRow,
  IntelMemoryRow,
  IntelPicker,
  IntelPriceClock,
  IntelRun,
  IntelState,
} from "./types_intel";
import type { IntelFamilies } from "./types_families";
import type { DayHouses, PickHouses } from "./types_houses";
import type { ScheduleDifficultyOut } from "./types_difficulty";
import type {
  MatchStreaks,
  StreakBoard,
  StreakDetail,
  StreakHighlight,
  StreakKey,
  StreakWindow,
} from "./types_streaks";
import type { MatchNeedsOut, TeamNeeds } from "./types_team_needs";
import type { Challenge, ChallengeName } from "./types_challenge";
import type { MatchVote, VoteChoice } from "./types_votes";
import type {
  PoolGame,
  PoolIn,
  PoolInvite,
  PoolOptions,
  PoolPeople,
  Pools,
  PoolScore,
  PoolSheet,
  PoolTable,
} from "./types_pools";
import type { ExpectedTableOut } from "./types_expected";
import type { PlayerMatchesOut } from "./types_playermatches";
import type { PlayerCareer } from "./types_career";
import type {
  PairStatus,
  RefereeActionResult,
  RefereeBlockOut,
  RefereeDetail,
  RefereeList,
  RefereeMergeBody,
  RefereePairBody,
  RefereeQueue,
  RefereeRenameBody,
  RefereeSplitBody,
} from "./types_referees";

import type {
  AiFlags,
  AiReport,
  AiRunKind,
  AiRunRow,
  AiStatus,
  CodePromotions,
  EvolutionOverview,
  HypothesisDecision,
  HypothesisTarget,
  SetSource,
} from "./types_ai";
import type {
  AiComparison,
  AiCosts,
  AiDecision,
  AiEngine,
  DailyReview,
  DailyReviewDay,
  MatchMemory,
  MemoryFilters,
  AiEvidenceRow,
  AiMemoryEvent,
  AiOverview,
  AiPacketView,
  AiResearchRow,
  AiReviewDetail,
  AiReviewRow,
  AiRunQueued,
  AiRunRequest,
  AiSourceRow,
  AiToday,
  EvidenceStatus,
  EvolutionDashboard,
  MatchAnalysis,
  PickPostmortem,
  ShadowReportRow,
} from "./types_ai_layer";
import type { MatchCalendar } from "./types_calendar";
import type { MatchForecast } from "./types_forecast";
import type { MatchKnowledge } from "./types_knowledge";
import type { PostMatch } from "./types_postmatch";
import type { MyPicksFilter, PicksSummary } from "./types_mypicks";
import type {
  FeedbackContext,
  FeedbackOverview,
  FeedbackSubject,
  HelpfulIn,
  HelpfulVote,
  SurveyIn,
  SurveyState,
  UpdatesSeen,
} from "./types_feedback";
import type {
  MatchAlert,
  MatchAlertIn,
  PushCategories,
  PushCategoriesIn,
  PushCheck,
  PushDevice,
  PushLevel,
  PushOverview,
  PushState,
  PushSubscribeIn,
  PushTeam,
  PushUnsubscribeIn,
  TeamMode,
  TeamTopic,
} from "./types_push";
import type { MatchReading } from "./types_reading";
import type { TelegramLink, TelegramLinkIn, TelegramState } from "./types_telegram";
import type { ExplainIntent, Explanation, SlipLegBody } from "./types_explain";
import type { PickExplanation } from "./types_explanation";
import type { Inbox, InboxFilter, InboxUnread } from "./types_inbox";
import type { MatchNews, NewsDiagnosis, NewsFeed, NewsFeedQuery, TodayNews } from "./types_news";
import type { NoPick, Today } from "./types_today";
import type { MeToday } from "./types_me_today";
import type {
  FavoriteOptions,
  FavoritesIn,
  FavoritesView,
  HintKey,
  OnboardingState,
} from "./types_favorites";
import type { GuideIn, GuideKey, GuideState } from "./types_guides";
import type { PublishedPick, Transparency } from "./types_transparency";
import type { AccountSummary } from "./types_account";
import type { PersonalView, Suggestion } from "./types_personal";
import type {
  AdminInbox,
  AdminTicket,
  InboxQuery,
  SupportContact,
  SupportState,
  SupportTicket,
  TicketAnswerIn,
  TicketIn,
} from "./types_support";
import type {
  ActiveAnnouncements,
  Announcement,
  AnnouncementIn,
  AnnouncementList,
  AnnouncementLogLine,
  AnnouncementPreview,
  AnnouncementPublished,
} from "./types_announcements";
import type {
  Arrivals,
  AuditActionCount,
  ConsentRecord,
  Customer,
  CustomerEmailChange,
  CustomerList,
  CustomerNote,
  CustomerView,
  EmailChangeIn,
  TicketReview,
} from "./types_customers";
import type {
  AnalystReply,
  AnalystStatus,
  CompetitionDetail,
  CompetitionProfile,
  CompetitionSummary,
  CoverageCell,
  CoverageRow,
  Envelope,
  ExperimentSummary,
  FixtureOdds,
  JobHealth,
  MarketAnalytics,
  MatchAudit,
  MatchDetail,
  MatchSummary,
  MatchView,
  MigrationProgress,
  ModelsOverview,
  NotificationsOverview,
  OddsIntelligence,
  NationRef,
  Overview,
  PerformanceSummary,
  PicksOverview,
  QualityIssue,
  QualityReport,
  Rankings,
  RatingPool,
  RunSummary,
  SearchHit,
  SystemHealth,
  TeamAnalytics,
  TeamDetail,
  TeamSummary,
  ToolResult,
} from "./types";
import type {
  AdminOverview,
  CompetitionReference,
  CompetitionTable,
  LiveBoard,
  MatchCenter,
  PlayerDetail,
  PlayerSummary,
  ProviderPredictionView,
} from "./types_center";
import type {
  Accepted,
  AccessEvent,
  AccountOptions,
  ActivateIn,
  ActivationInfo,
  AdminAnonymised,
  AdminInviteIn,
  AdminPasswordResult,
  AdminUser,
  AdminUserCreate,
  AuditEvent,
  IdentityIn,
  Me,
  MfaEnrolled,
  MfaEnrollment,
  NewEmailDone,
  NewEmailInfo,
  PreferencesIn,
  ResetIn,
  ResetInfo,
  SelfServiceState,
  SessionInfo,
  SignupIn,
  VerifyInfo,
  VerifyIn,
  WellbeingState,
} from "./types_auth";
import type {
  CompetitionScoreRow,
  DataRepair,
  FindingsQuery,
  DatasetRegister,
  FreshnessReport,
  GateReport,
  OddsCoverageReport,
  QuarantinedFixture,
  ScoresQuery,
  StandingsAuditRow,
  TruthFinding,
  TruthRun,
  TruthV2Overview,
  EvidenceEntry,
  TruthSummary,
  ValidationSummary,
} from "./types_truth";
import type {
  Home,
  Parlay,
  ParlayWhy,
  ParlayKind,
  PicksBoard,
  PicksQuery,
  StartedPick,
  SettlementLatency,
} from "./types_product";
import type {
  DailyBoard,
  History,
  HistoryPeriod,
  LegIn,
  ParlayIn,
  ParlayValidation,
  SavePickIn,
  UserParlay,
  UserPick,
} from "./types_records";
import { nationsInWords } from "./nations";
import type { ResearchOverview } from "./types_research";
import type {
  LabCalibration,
  LabComboDetail,
  LabCombos,
  LabExperiments,
  LabFilters,
  LabGeneration,
  LabHealth,
  LabLearning,
  LabPatterns,
  LabResults,
  LabSummary,
} from "./types_parlaylab";

/** An error the API itself reported, or a transport failure. `code` is machine-readable. */
export class LiveApiError extends Error {
  constructor(
    message: string,
    readonly status: number,
    readonly code: string,
    readonly requestId: string | null,
    readonly problems: string[] = [],
    /** Extra fields of the error: attempts_left, retry_after (seconds). */
    readonly details: Record<string, unknown> = {},
  ) {
    super(message);
    this.name = "LiveApiError";
  }

  get retryAfter(): number | null {
    const v = this.details["retry_after"];
    return typeof v === "number" ? v : null;
  }

  get attemptsLeft(): number | null {
    const v = this.details["attempts_left"];
    return typeof v === "number" ? v : null;
  }
}

/** Fired when the API says the session is gone; the auth layer sends the reader to sign in. */
export const UNAUTHENTICATED_EVENT = "predigol:unauthenticated";
/**
 * Fired when the API says a step of signing in is still owed, that the current consents are (plan UX, A4), or that
 * the membership has ended, is suspended or was never given (A8); the auth layer asks /auth/me which.
 */
export const STAGE_EVENT = "predigol:stage";
const STAGE_CODES = new Set([
  "mfa_required",
  "mfa_enrollment_required",
  "password_change_required",
  "consent_required",
  "membership_expired",
  "membership_suspended",
  "membership_required",
]);

/** How long the last error's request id rides along with a report (plan UX, A14): an older one is not «the» error. */
const LAST_ERROR_MS = 30 * 60 * 1000;
let lastError: { requestId: string; at: number } | null = null;

/**
 * The request id of the last API error this page met in the last half hour, or null (plan UX, A14): «Reportar un
 * problema» attaches it, so the owner finds the server's log line of that error. Never a body, a path or a value.
 */
export function lastApiError(now = Date.now()): string | null {
  return lastError && now - lastError.at <= LAST_ERROR_MS ? lastError.requestId : null;
}

/** For tests: forget the last error. */
export function resetLastApiError(): void {
  lastError = null;
}

/** The filter of Mis picks as query parameters (plan UX, B5): what is not set is left out. */
export function filterParams(
  filter: MyPicksFilter | undefined,
): Record<string, string | number | undefined> {
  const f = filter ?? {};
  return {
    result: f.result ?? undefined,
    market: f.market ?? undefined,
    competition: f.competition ?? undefined,
    origin: f.origin ?? undefined,
    band: f.band ?? undefined,
    since: f.since ?? undefined,
    until: f.until ?? undefined,
    q: f.q?.trim() ? f.q.trim() : undefined,
  };
}

/**
 * The address of the file of the reader's own records (plan UX, B5): a plain download from the page's own origin, with
 * the session cookie, the filter of Mis picks for the picks. A GET: nothing to protect from another site's form. A sheet, in the
 * words of the page (UX-499); the server keeps the CSV with its codes for a program.
 */
export function exportUrl(kind: "picks" | "parlays", filter?: MyPicksFilter): string {
  const params = new URLSearchParams();
  if (kind === "picks") {
    for (const [k, v] of Object.entries(filterParams(filter))) {
      if (v !== undefined && v !== "") params.set(k, String(v));
    }
  }
  params.set("format", "xlsx");
  return `/api/v1/me/${kind}/export?${params.toString()}`;
}

/**
 * The address of the file of the published picks (plan PM, PM-14-08): a plain download from the page's own origin, with the session
 * cookie. A GET, like the files of Mis picks. `picks` and `calibration` are the two CSV files; `json` holds both.
 */
export function transparencyExportUrl(
  kind: "picks" | "calibration" | "json",
  preview?: "shadow" | undefined,
): string {
  const params = new URLSearchParams();
  if (kind === "json") params.set("format", "json");
  else if (kind === "calibration") params.set("part", "calibration");
  if (preview) params.set("preview", preview);
  const query = params.toString();
  return `/api/v1/transparency/export${query ? `?${query}` : ""}`;
}

/** A repeated parameter (`?market=1X2&market=OU`) is an array; an empty one is left out. */
type Params = Record<
  string,
  string | number | boolean | undefined | null | ReadonlyArray<string | number>
>;

/**
 * An answer's text with the provider's apostrophes as the reader writes them (UX-374): it stores «N. O&apos;Reilly», and React draws a
 * string as it is, so every page that did not clean the name itself showed the entity. Read here, before the JSON is parsed: an
 * apostrophe and an ampersand mean nothing in a JSON string, so the answer keeps its shape.
 */
export function plainQuotes(json: string): string {
  return json.includes("&")
    ? json.replace(/&amp;/g, "&").replace(/&(?:apos|#0?39|#x27);/gi, "'")
    : json;
}

/**
 * Every request: same origin, the session cookie (HttpOnly - never readable here), and
 * the same-site header the API requires on anything that changes state.
 */
async function request<T>(
  method: "GET" | "POST" | "PUT" | "PATCH" | "DELETE",
  path: string,
  { params, body }: { params?: Params | undefined; body?: unknown } = {},
): Promise<T> {
  // Always the page's own origin in the browser: the session cookie belongs to it, and the
  // web server forwards /api/v1 (vite.config.ts locally, the reverse proxy when deployed).
  const base = typeof window !== "undefined" ? window.location.origin : API_BASE_URL;
  const url = new URL(`${base}/api/v1${path}`);
  for (const [k, v] of Object.entries(params ?? {})) {
    if (Array.isArray(v)) {
      for (const item of v as ReadonlyArray<string | number>)
        url.searchParams.append(k, String(item));
    } else if (v !== undefined && v !== null && v !== "") {
      url.searchParams.set(k, String(v));
    }
  }
  const headers: Record<string, string> = {
    accept: "application/json",
    "x-requested-with": "predigol",
  };
  if (body !== undefined) headers["content-type"] = "application/json";
  let res: Response;
  try {
    res =
      (method === "GET" ? await takeEarly(url.href) : null) ??
      (await fetch(url, {
        method,
        headers,
        credentials: "same-origin",
        ...(body !== undefined ? { body: JSON.stringify(body) } : {}),
      }));
  } catch {
    markTrouble(); // plan UX, B6: no survey after the API was out of reach
    throw new LiveApiError("The API is not reachable.", 0, "unreachable", null);
  }
  if (res.status === 204) return undefined as T;
  const text = ownWords(plainQuotes(await res.text()), path);
  let parsed: unknown = null;
  try {
    parsed = text ? JSON.parse(text) : null;
  } catch {
    markTrouble();
    throw new LiveApiError(`Unexpected response from ${path}.`, res.status, "bad_response", null);
  }
  if (!res.ok) {
    const err = (parsed ?? {}) as {
      error?: { code?: string; message?: string; problems?: string[] } & Record<string, unknown>;
      request_id?: string;
    };
    const code = err.error?.code ?? "error";
    // A wrong code of the second factor answers 401 too, and the session is still alive (UX-545): the form says it.
    if (
      res.status === 401 &&
      code !== "invalid_code" &&
      typeof window !== "undefined" &&
      !path.startsWith("/auth/")
    ) {
      window.dispatchEvent(new Event(UNAUTHENTICATED_EVENT));
    }
    if (res.status === 403 && STAGE_CODES.has(code) && typeof window !== "undefined") {
      window.dispatchEvent(new Event(STAGE_EVENT));
    }
    const { code: _c, message: _m, problems, ...details } = err.error ?? {};
    const requestId = err.request_id ?? res.headers.get("x-request-id");
    // the last error a report can point at (plan UX, A14); a sign-in that is simply over is not one
    if (requestId && /^[A-Za-z0-9]{1,32}$/.test(requestId) && res.status !== 401) {
      lastError = { requestId, at: Date.now() };
    }
    // A server error reaches Sentry with its request id, the one in the server's log line (plan UX, A2), and keeps the
    // monthly survey away for the rest of the visit (B6: never after an error).
    if (res.status >= 500) {
      reportApiFailure({ status: res.status, code, requestId, method, path });
      markTrouble();
    }
    throw new LiveApiError(
      err.error?.message ?? `${method} ${path} failed (${res.status})`,
      res.status,
      code,
      requestId,
      (problems as string[] | undefined) ?? [],
      details,
    );
  }
  const answer = nationsInWords(parsed as T);
  if (res.headers.has(REFRESHING)) noteRefreshing(answer); // the one there was: the page asks again in a moment
  return answer;
}

/** Exported for the screens that keep their own fetchers in their lazy chunk (plan PM, UX-178: the first visit's JS cannot grow). */
export const getJson = <T>(path: string, params?: Params) => request<T>("GET", path, { params });
const postJson = <T>(path: string, body: unknown) => request<T>("POST", path, { body });
const putJson = <T>(path: string, body: unknown) => request<T>("PUT", path, { body });
const patchJson = <T>(path: string, body: unknown) => request<T>("PATCH", path, { body });
const deleteJson = <T>(path: string) => request<T>("DELETE", path);

export interface MatchQuery {
  date_from?: string;
  date_to?: string;
  status?: string;
  competition_id?: number;
  team_id?: number;
  order?: "asc" | "desc";
  limit?: number;
  offset?: number;
}

export interface MatchQuery {
  date_from?: string;
  date_to?: string;
  /** Inclusive instant: with kickoff_before, a day in the reader's own time zone. */
  kickoff_after?: string;
  kickoff_before?: string;
  status?: string;
  competition_id?: number;
  team_id?: number;
  order?: "asc" | "desc";
  limit?: number;
  offset?: number;
}

/** `preview: "shadow"` is the Admin Console's labelled preview; the API refuses it to a USER. */
type Preview = { preview?: "shadow" | undefined };

/** The families the console reads the audit trail by (plan maestro UX/UI 2026, decision 12). */
export type AuditFamily = "access" | "accounts" | "membership" | "console";

export const v1 = {
  // ── auth ──────────────────────────────────────────────────────────────────
  login: (email: string, password: string) => postJson<Me>("/auth/login", { email, password }),
  logout: () => postJson<void>("/auth/logout", {}),
  me: () => getJson<Me>("/auth/me"),
  updatePreferences: (prefs: PreferencesIn) => patchJson<Me>("/auth/me/preferences", prefs),
  /** «Solo fútbol» and the pause (plan PM, PM-14-07): what the reader chose, and the choice (a field left out stays). */
  putWellbeing: (body: { football_only?: boolean; pause_days?: 0 | 1 | 7 | 30 }) =>
    putJson<WellbeingState>("/me/wellbeing", body),
  changePassword: (current_password: string, new_password: string) =>
    postJson<void>("/auth/me/password", { current_password, new_password }),
  // the steps of signing in
  verifyMfa: (body: { code?: string; recovery_code?: string }) =>
    postJson<Me>("/auth/mfa/verify", body),
  startMfaEnrollment: (password?: string) =>
    postJson<MfaEnrollment>("/auth/mfa/enroll/start", password ? { password } : {}),
  confirmMfaEnrollment: (code: string) =>
    postJson<MfaEnrolled>("/auth/mfa/enroll/confirm", { code }),
  setRequiredPassword: (new_password: string) =>
    postJson<Me>("/auth/password/required", { new_password }),
  // my security
  disableMfa: (password: string, code: string) =>
    postJson<void>("/auth/me/mfa/disable", { password, code }),
  renewRecoveryCodes: (password: string, code: string) =>
    postJson<{ recovery_codes: string[] }>("/auth/me/mfa/recovery-codes", { password, code }),
  mySessions: () => getJson<SessionInfo[]>("/auth/me/sessions"),
  /** Ending another session asks for the password or a code (ASVS 7.5.2); ending this one is signing out. */
  revokeMySession: (id: string, identity: IdentityIn = {}) =>
    postJson<void>(`/auth/me/sessions/${id}/revoke`, identity),
  revokeMyOtherSessions: (identity: IdentityIn) =>
    postJson<{ revoked: number }>("/auth/me/sessions/revoke-others", identity),
  myAccess: (limit = 50) => getJson<AccessEvent[]>("/auth/me/access", { limit }),
  /** The reader's membership: its state now, its periods with their payments and how to renew (plan UX, A8). */
  myMembership: () => getJson<MyMembership>("/me/membership"),
  /** The reader holds a coupon by its code (UX-005). */
  redeemCoupon: (code: string) => postJson<CouponRedeemed>("/me/membership/coupon", { code }),
  /** The reader's «ya pagué» (UX-090): whether a notice can be sent, how to pay, the price and their notices. */
  myPaymentRequests: () => getJson<MyPaymentRequests>("/me/payment-request"),
  sendPaymentRequest: (body: PaymentRequestIn) =>
    postJson<PaymentRequestView>("/me/payment-request", body),
  cancelPaymentRequest: (id: number) =>
    postJson<PaymentRequestView>(`/me/payment-request/${id}/cancel`, {}),
  /** The profile's eight blocks, folded: one read of the reader's own account (plan UX, B1). */
  myAccount: () => getJson<AccountSummary>("/me/account"),
  // ── what the reader's own use orders and suggests (plan UX, B2) ─────
  myPersonal: () => getJson<PersonalView>("/me/personal"),
  dismissSuggestion: (kind: Suggestion["kind"], id: number) =>
    postJson<PersonalView>("/me/personal/suggestion/dismiss", { kind, id }),
  setMarketOrder: (common: boolean) => putJson<PersonalView>("/me/personal/markets", { common }),
  // getting in without the owner (plan UX, A7): public; a link's token goes in the body, never in a URL
  accountOptions: () => getJson<AccountOptions>("/auth/options"),
  checkInvitation: (token: string) => postJson<ActivationInfo>("/auth/activate/check", { token }),
  activate: (body: ActivateIn) => postJson<Me>("/auth/activate", body),
  renewInvitation: (token: string) => postJson<Accepted>("/auth/activate/renew", { token }),
  // a person opens their own account (UX-038): public, only while the registration is open
  signupConsents: (lang: "es" | "en") =>
    getJson<{ purposes: ConsentPurpose[]; trial_days: number; prices: PlanPrice[] }>(
      "/auth/signup/consents",
      { lang },
    ),
  signup: (body: SignupIn) => postJson<Accepted>("/auth/signup", body),
  checkVerification: (token: string) => postJson<VerifyInfo>("/auth/verify/check", { token }),
  verifyEmail: (body: VerifyIn) => postJson<Me>("/auth/verify", body),
  resendVerification: (email: string) => postJson<Accepted>("/auth/verify/resend", { email }),
  forgotPassword: (email: string) => postJson<Accepted>("/auth/password/forgot", { email }),
  checkReset: (token: string) => postJson<ResetInfo>("/auth/password/reset/check", { token }),
  resetPassword: (body: ResetIn) => postJson<void>("/auth/password/reset", body),
  requestUnlock: (email: string) => postJson<Accepted>("/auth/unlock/request", { email }),
  unlock: (token: string) => postJson<void>("/auth/unlock", { token }),
  /** Which address the link of a change of address confirms (UX-544); looking changes nothing. */
  checkNewEmail: (token: string) => postJson<NewEmailInfo>("/auth/email-change/check", { token }),
  confirmNewEmail: (token: string) => postJson<NewEmailDone>("/auth/email-change", { token }),
  /** «No fui yo»: from the address in use, while nobody has confirmed the new one. */
  keepEmail: (token: string) => postJson<void>("/auth/email-change/keep", { token }),
  /** The weekly summary's way out (plan UX, B8): public, the link's token in the body - never in a URL. */
  leaveWeeklySummary: (token: string) =>
    postJson<UnsubscribeResult>("/email/unsubscribe/link", { token }),

  // ── legal texts, consents and the reader's rights (plan UX, A4) ───────────
  /** Public: anyone may read the texts before having an account. */
  legalDocument: (document: LegalDocumentName, lang: "es" | "en") =>
    getJson<LegalDocument>(`/legal/${document}`, { lang }),
  myConsents: (lang: "es" | "en") => getJson<ConsentState>("/me/consents", { lang }),
  decideConsents: (body: ConsentsIn) => postJson<ConsentState>("/me/consents", body),
  /** Everything PrediGol keeps about the reader: the password first (and the code with a second factor). */
  exportMyData: (body: ReauthIn) => postJson<ExportDocument>("/me/export", body),
  myPrivacyRequests: () => getJson<PrivacyRequest[]>("/me/privacy-requests"),
  openPrivacyRequest: (body: PrivacyRequestIn) =>
    postJson<PrivacyRequest>("/me/privacy-requests", body),
  /** Which e-mails the reader receives, by category, and whether their address can receive them (plan UX, A5). */
  myNotificationPreferences: () => getJson<NotificationPreferences>("/me/preferences"),
  updateNotificationPreferences: (body: NotificationPreferencesIn) =>
    patchJson<NotificationPreferences>("/me/preferences", body),

  // ── the reader's favourites, the welcome and the hints (plan UX, A13) ─────
  /** The leagues and teams the reader follows - the suggested ones for Colombia, labelled, while they chose none. */
  myFavorites: () => getJson<FavoritesView>("/me/favorites"),
  /** They become exactly these: 422 too_many_leagues / too_many_teams / unknown_league / unknown_team otherwise. */
  saveFavorites: (body: FavoritesIn) => putJson<FavoritesView>("/me/favorites", body),
  /** PM-14-06: whether the reader's calendar link is live. 404 while FBI_CALENDAR_FEED is off. */
  calendarFeed: () => getJson<CalendarFeedStatus>("/me/calendar-feed"),
  /** A new secret link; the previous one stops working. Its secret comes in this answer and never again. */
  makeCalendarFeed: () => postJson<CalendarFeedMade>("/me/calendar-feed", {}),
  revokeCalendarFeed: () => deleteJson<CalendarFeedStatus>("/me/calendar-feed"),
  /** Every league PrediGol follows, and the teams of those leagues whose name matches `q` (two letters or more). */
  favoriteOptions: (q = "") => getJson<FavoriteOptions>("/me/favorites/options", { q }),
  myOnboarding: () => getJson<OnboardingState>("/me/onboarding"),
  /** The welcome done or skipped: recorded once, never shown again. */
  completeOnboarding: () => postJson<OnboardingState>("/me/onboarding", {}),
  /** A first-visit hint dismissed: it never comes back. */
  dismissHint: (hint: HintKey) => postJson<OnboardingState>("/me/hints", { hint }),
  /**
   * What the reader did with a guide (UX-032): idempotent; within a version the status never goes down; 422 outside the closed
   * lists; 409 guide_mandatory for skipping the first guide of Perfil before it is done.
   */
  saveGuide: (guide: GuideKey, body: GuideIn) => putJson<GuideState>(`/me/guides/${guide}`, body),

  // ── what readers think of PrediGol (plan UX, B6) ──────────────────────────
  /** Whether the monthly survey is owed now (once every 30 days from the last answer or skip). */
  mySurvey: () => getJson<SurveyState>("/me/feedback/survey"),
  /** 409 survey_not_due when it was answered or closed in the last 30 days; 404 feedback_off. */
  answerSurvey: (body: SurveyIn) => postJson<{ id: number }>("/me/feedback/survey", body),
  /** The survey closed without an answer: not again for 30 days. */
  skipSurvey: (context: FeedbackContext) => postJson<void>("/me/feedback/survey/skip", { context }),
  myHelpfulVote: (subject: FeedbackSubject, subjectId: number) =>
    getJson<HelpfulVote>("/me/feedback/helpful", { subject, subject_id: subjectId }),
  /** «¿Te sirvió?» answered (the last answer counts): 429 too_many_votes, 404 feedback_off. */
  voteHelpful: (body: HelpfulIn) => putJson<HelpfulVote>("/me/feedback/helpful", body),
  /** The newest entry of Novedades the reader has seen. */
  myUpdatesSeen: () => getJson<UpdatesSeen>("/me/updates/seen"),
  markUpdatesSeen: (id: string) => postJson<UpdatesSeen>("/me/updates/seen", { id }),

  // ── the readers' notices on their devices (plan UX, B7) ───────────────────
  /** Whether notices can be offered (FBI_PUSH and PrediGol's key, P12), the key to subscribe with, devices, categories. */
  myPush: () => getJson<PushState>("/me/push"),
  /** A browser the reader allowed: 422 unknown_push_service or bad_key, 404 push_off. */
  subscribePush: (body: PushSubscribeIn) => postJson<PushDevice>("/me/push/devices", body),
  /** This browser (its address, in the body) or another of the list (its id) stops. */
  unsubscribePush: (body: PushUnsubscribeIn) => postJson<void>("/me/push/devices/stop", body),
  /** From then on, «Elijo yo». */
  updatePushCategories: (body: PushCategoriesIn) =>
    putJson<PushCategories>("/me/push/categories", body),
  updatePushLevel: (level: PushLevel) => putJson<PushState>("/me/push/level", { level }),
  /** From one o'clock to another, in the reader's zone; from one to the same: no quiet hours. */
  updatePushQuiet: (start: number, end: number) =>
    putJson<PushState>("/me/push/quiet", { start, end }),
  /** 404 not_followed. `topics` is read only with `own`. */
  updatePushTeam: (teamId: number, mode: TeamMode, topics: TeamTopic[] = []) =>
    putJson<PushTeam>(`/me/push/teams/${teamId}`, { mode, topics }),
  pushCheck: () => getJson<PushCheck>("/me/push/check"),
  /** «Así se verán tus avisos», now: 409 no_device, 429 too_many_tests (3 a day). */
  sendTestPush: () => postJson<{ id: number }>("/me/push/test", {}),
  /** The bell of a match. */
  myMatchAlert: (fixtureId: number) => getJson<MatchAlert>(`/me/match-alerts/${fixtureId}`),
  /** 422 match_started, too_far (more than 7 days ahead) or too_many_alerts; 404 not_found or push_off. */
  setMatchAlert: (fixtureId: number, body: MatchAlertIn) =>
    putJson<MatchAlert>(`/me/match-alerts/${fixtureId}`, body),
  clearMatchAlert: (fixtureId: number) => deleteJson<void>(`/me/match-alerts/${fixtureId}`),

  // ── the reader's chat with PrediGol's bot in Telegram (UX-537) ─────────────
  myTelegram: () => getJson<TelegramState>("/me/telegram"),
  /** A link that works once, for ten minutes; the previous one stops working. 404 telegram_off while there is no bot; the owner's asks who he is (`identity`). */
  linkTelegram: (who?: TelegramLinkIn) => postJson<TelegramLink>("/me/telegram/link", who ?? {}),
  unlinkTelegram: () => deleteJson<void>("/me/telegram"),

  // ── help and support (plan UX, A14) ───────────────────────────────────────
  /** Public: the WhatsApp number and the reply address, for whoever cannot sign in; nulls until the owner gives them. */
  supportContact: () => getJson<SupportContact>("/support/contact"),
  /** Whether tickets are on, the contact, the categories and the reader's own tickets with their threads. */
  mySupport: () => getJson<SupportState>("/me/support"),
  /** 409 too_many_open (3), 429 too_many_tickets (10 a day), 404 not_available while FBI_SUPPORT is off. */
  openTicket: (body: TicketIn) => postJson<SupportTicket>("/me/support/tickets", body),
  replyTicket: (id: number, text: string) =>
    postJson<SupportTicket>(`/me/support/tickets/${id}/messages`, { text }),
  /** «Ya está resuelto», with how easy it was (1-5) if the reader says. */
  closeTicket: (id: number, effort?: number) =>
    postJson<SupportTicket>(
      `/me/support/tickets/${id}/close`,
      effort === undefined ? {} : { effort },
    ),
  rateTicket: (id: number, effort: number) =>
    postJson<SupportTicket>(`/me/support/tickets/${id}/effort`, { effort }),

  // ── product ───────────────────────────────────────────────────────────────
  home: (q: Preview = {}) => getJson<Envelope<Home>>("/home", q),
  productPicks: (q: PicksQuery & Preview = {}) =>
    getJson<Envelope<PicksBoard>>("/picks", q as Params),
  /** Today's pre-match picks that already kicked off, unfiltered: the page filters them (REVIEW pt 14). */
  startedPicks: (q: Preview = {}) => getJson<Envelope<StartedPick[]>>("/picks/started", q),
  /** «¿Por qué PrediGol eligió este pick?» (plan UX, B3): one published pick in five layers. 404: not a pick a reader sees. */
  /** The six-part explanation Intelligence kept before the match (IA-255, owner only); 404 when none was kept. */
  keptExplanation: (pickId: number) =>
    getJson<Envelope<KeptExplanation>>(`/admin/intelligence/explanations/${pickId}`),
  pickExplanation: (pickId: number, q: Preview = {}) =>
    getJson<Envelope<PickExplanation>>(`/picks/${pickId}/explanation`, q),
  /** What every house and every market pays now for a pick's selection (UX-568; 60 s on the server). */
  pickHouses: (pickId: number, q: Preview = {}) =>
    getJson<Envelope<PickHouses>>(`/picks/${pickId}/houses`, q),
  /** «Explícame» (plan UX, B9): one question of a match or a pick. */
  explain: (entity: "match" | "pick", id: number, intent: ExplainIntent, q: Preview = {}) =>
    getJson<Envelope<Explanation>>("/explain", { entity, id, intent, ...q }),
  /** «¿Por qué baja la probabilidad de mi parlay?» for the legs the slip holds (nothing is stored). */
  explainParlay: (legs: SlipLegBody[]) =>
    postJson<Envelope<Explanation>>("/explain/parlay", { legs }),
  parlay: (kind: ParlayKind, q: Preview = {}) => getJson<Envelope<Parlay>>(`/parlays/${kind}`, q),
  parlayWhy: (kind: ParlayKind) => getJson<Envelope<ParlayWhy>>(`/parlays/${kind}/why`),
  /** The automatic parlay builder (REVIEW pt 15): nothing is stored - saving it is createParlay. */
  buildParlay: (q: BuilderQuery & Preview) =>
    getJson<Envelope<BuiltParlay>>("/parlays/build", q as unknown as Params),
  // ── the odds explorer (plan Cuotas, BE-011): the current-price book, shared by every reader ──
  /** The families and markets with prices in the window (60 s on the server). */
  oddsFamilies: (q: OddsFamiliesQuery = {}) =>
    getJson<Envelope<OddsFamilies>>("/odds/families", q as Params),
  /** One market's board: a row per match, filtered, ordered and paged on the server (`cursor` from `next_cursor`). */
  oddsBoard: (q: OddsBoardQuery & { cursor?: string | undefined }) =>
    getJson<Envelope<OddsBoardPage>>("/odds/board", q as unknown as Params),
  /** Which houses and markets have each match that starts between two instants (UX-568; 60 s on the server). */
  dayHouses: (kickoff_after: string, kickoff_before: string) =>
    getJson<Envelope<DayHouses>>("/odds/houses", { kickoff_after, kickoff_before }),
  /** A match's whole book in force, or one family of it. */
  matchOddsBook: (fixtureId: number | string, q: MatchOddsBookQuery = {}) =>
    getJson<Envelope<MatchOddsBook>>(`/matches/${fixtureId}/odds-book`, q as Params),
  /** The best price of each selection of one line over the stored history (`available: false` without one). */
  oddsMovement: (fixtureId: number | string, q: OddsMovementQuery) =>
    getJson<Envelope<OddsMovement>>(`/odds/fixtures/${fixtureId}/movement`, q as unknown as Params),
  /** The owner's «Salud de cuotas» (SUPER_ADMIN). */
  adminOddsHealth: () => getJson<Envelope<OddsHealth>>("/admin/odds/health"),
  oddsStatus: () => getJson<Envelope<OddsStatus>>("/odds/status"),

  // ── records: the day as persisted, and the user's own ──────────────────────
  daily: (q: { day?: string | undefined } & Preview = {}) =>
    getJson<Envelope<DailyBoard>>("/daily", q as Params),
  /**
   * A page of the user's saved picks: `meta.total` counts them all, `meta.next_cursor` leads on - under the filter of
   * Mis picks when one is given (plan UX, B5).
   */
  myPicks: (
    q: {
      status?: "open" | "settled" | undefined;
      limit?: number;
      cursor?: string | undefined;
      filter?: MyPicksFilter | undefined;
    } = {},
  ) =>
    getJson<Envelope<UserPick[]>>("/me/picks", {
      status: q.status,
      limit: q.limit ?? 500,
      cursor: q.cursor,
      ...filterParams(q.filter),
    }),
  /** The reader's saved picks under the filter: totals, breakdown and line value, with their sample (plan UX, B5). */
  myPicksSummary: (filter?: MyPicksFilter) =>
    getJson<Envelope<PicksSummary>>("/me/picks/summary", filterParams(filter)),
  savePick: (body: SavePickIn) =>
    postJson<Envelope<{ id: number; snapshot: unknown }>>("/me/picks", body),
  setPickOdds: (id: number, userOdds: string | number | null) =>
    patchJson<void>(`/me/picks/${id}`, { user_odds: userOdds }),
  removePick: (id: number) => deleteJson<void>(`/me/picks/${id}`),
  validateParlay: (legs: LegIn[]) =>
    postJson<Envelope<ParlayValidation>>("/me/parlays/validate", { legs }),
  createParlay: (body: ParlayIn) =>
    postJson<Envelope<{ id: number; combined_odds: string | null }>>("/me/parlays", body),
  /** A page of the user's parlays, all of them or only the open or the settled ones (`meta.total`, `meta.next_cursor`). */
  myParlays: (
    q: {
      limit?: number;
      cursor?: string | undefined;
      status?: "open" | "settled" | undefined;
    } = {},
  ) =>
    getJson<Envelope<UserParlay[]>>("/me/parlays", {
      status: q.status,
      limit: q.limit ?? 200,
      cursor: q.cursor,
    }),
  removeParlay: (id: number) => deleteJson<void>(`/me/parlays/${id}`),
  history: (period: HistoryPeriod, q: Preview = {}) =>
    getJson<Envelope<History>>("/me/history", { period, ...q }),

  // ── football (any signed-in account) ───────────────────────────────────────
  health: () => getJson<SystemHealth>("/health"),
  matches: (q: MatchQuery = {}) => getJson<Envelope<MatchSummary[]>>("/matches", q as Params),
  matchView: (id: number | string) => getJson<Envelope<MatchView>>(`/matches/${id}`),
  /** The API gives 200 at a time, the followed ones first: the next page while there may be more of those (UX-351). */
  competitions: async (tracked?: boolean) => {
    const page = (offset: number) =>
      getJson<Envelope<CompetitionSummary[]>>("/competitions", {
        tracked: tracked === undefined ? undefined : String(tracked),
        limit: 200,
        offset: offset || undefined,
      });
    const first = await page(0);
    const data = [...first.data];
    while (data.length < (first.meta.total ?? 0) && data.at(-1)?.is_tracked) {
      const next = (await page(data.length)).data;
      if (next.length === 0) break;
      data.push(...next);
    }
    return { ...first, data };
  },
  competition: (id: number | string) => getJson<Envelope<CompetitionDetail>>(`/competitions/${id}`),
  teams: (competitionId?: number, q?: string) =>
    getJson<Envelope<TeamSummary[]>>("/teams", { competition_id: competitionId, q, limit: 200 }),
  /** UX-630: the national side of each country named, in English and in the order asked; one without a side is left out. */
  nations: (names: readonly string[]) =>
    getJson<Envelope<NationRef[]>>(
      `/teams/nations?${names.map((n) => `name=${encodeURIComponent(n)}`).join("&")}`,
    ),
  team: (id: number | string) => getJson<Envelope<TeamDetail>>(`/teams/${id}`),
  /** C-13 (plan EA): a team's statistics in one competition season, scope and context. 404 while FBI_STATS_V2 is off. */
  teamStats: (
    id: number | string,
    q: { season?: number; scope?: StatsScope; context?: StatsContext } = {},
  ) => getJson<Envelope<StatsProfile>>(`/teams/${id}/stats`, q),
  playerStats: (id: number | string, season?: number) =>
    getJson<Envelope<StatsProfile>>(`/players/${id}/stats`, { season }).then(keeperFiguresHeld),
  compareTeams: (a: number, b: number, q: { scope?: StatsScope; context?: StatsContext } = {}) =>
    getJson<Envelope<StatsProfile>>("/stats/compare/teams", { a, b, ...q }),
  comparePlayers: (a: number, b: number) =>
    getJson<Envelope<StatsProfile>>("/stats/compare/players", { a, b }).then(keeperFiguresHeld),
  matchStatsPreview: (id: number | string, scope?: StatsScope) =>
    getJson<Envelope<StatsProfile>>(`/matches/${id}/stats-preview`, { scope }),
  /** C-14: the three marks of every price in force; the owner reads the private projection (models in calibration). */
  matchMarketProbs: (id: number | string, owner = false) =>
    getJson<Envelope<MarketProbs>>(
      owner ? `/admin/intelligence/matches/${id}/market-probs` : `/matches/${id}/market-probs`,
    ),
  /** C-16 (plan PM): the seven states of a match's blocks and markets. 404 while FBI_AVAILABILITY is off. */
  matchAvailability: (id: number | string) =>
    getJson<Envelope<Availability>>(`/matches/${id}/availability`),
  /** PM-10-03: the statistics of a match by half. 404 while FBI_MATCH_HALVES is off. */
  matchPeriodStats: (id: number | string) =>
    getJson<Envelope<MatchPeriodStats>>(`/matches/${id}/period-stats`),
  /** BE-122 (PM-08-02): the block «Árbitro designado». 404 while FBI_REFEREE_BLOCK is off; `not_available` when nothing may be drawn. */
  matchReferee: (id: number | string) =>
    getJson<Envelope<RefereeBlockOut>>(`/matches/${id}/referee`),
  /** BE-123 (PM-08-05): the difficulty of a team's coming matches. 404 while FBI_SCHEDULE_DIFFICULTY is off; `not_available` without a rated rival. */
  teamScheduleDifficulty: (id: number | string) =>
    getJson<Envelope<ScheduleDifficultyOut>>(`/teams/${id}/schedule-difficulty`),
  /** Rachas (UX-522): the teams that play in the window with a run, the longest first. */
  streaks: (window: StreakWindow) => getJson<Envelope<StreakBoard>>("/streaks", { window }),
  /** One of today's, for Inicio: of a team the reader follows if there is one. */
  streakHighlight: () => getJson<Envelope<StreakHighlight>>("/streaks/highlight"),
  /** The matches of one run of a team. */
  teamStreak: (id: number | string, key: StreakKey) =>
    getJson<Envelope<StreakDetail>>(`/streaks/teams/${id}`, { key }),
  /** What the two teams of a match arrive with. */
  matchStreaks: (id: number | string) => getJson<Envelope<MatchStreaks>>(`/matches/${id}/streaks`),
  /** «Qué le sirve» (UX-532): what each result of its next league match does to a club's place; null with nothing to tell. */
  teamNeeds: (id: number | string) => getJson<Envelope<TeamNeeds | null>>(`/teams/${id}/needs`),
  /** The same for the two clubs of a match. */
  matchNeeds: (id: number | string) => getJson<Envelope<MatchNeedsOut>>(`/matches/${id}/needs`),
  /** The clubs the reader follows, the first to play first. */
  myNeeds: () => getJson<Envelope<TeamNeeds[]>>("/me/needs"),
  /** El reto del día (UX-526): today's, as the reader has it; null on a day without one. */
  challenge: () => getJson<Envelope<Challenge | null>>("/me/challenge"),
  /** Says a player. 409 `challenge_over` when that game is no longer today's. */
  challengeGuess: (day: string, player_id: number) =>
    postJson<Envelope<Challenge | null>>("/me/challenge/guess", { day, player_id }),
  /** ¿Quién gana? (UX-527): the reader's vote; the others' only once they voted or the match started. */
  matchVote: (id: number | string) => getJson<Envelope<MatchVote>>(`/matches/${id}/vote`),
  /** Votes, or changes the vote. 409 `match_started` once it started. */
  castVote: (id: number | string, choice: VoteChoice) =>
    putJson<Envelope<MatchVote>>(`/matches/${id}/vote`, { choice }),
  /** La polla (UX-563): the reader's groups, the scores they have still to say and PrediGol's own while they are not in it. */
  pools: () => getJson<Envelope<Pools>>("/pools"),
  /** A round of a group with the reader's scores; without `round`, the one that asks for something. */
  pool: (id: number | string, round?: string) =>
    getJson<Envelope<PoolSheet>>(`/pools/${id}`, { round }),
  poolTable: (id: number | string) => getJson<Envelope<PoolTable>>(`/pools/${id}/table`),
  poolPeople: (id: number | string) => getJson<Envelope<PoolPeople>>(`/pools/${id}/people`),
  /** What each one said of a match, once it started: 409 `match_not_started` until then. */
  poolGame: (id: number | string, fixtureId: number | string) =>
    getJson<Envelope<PoolGame>>(`/pools/${id}/matches/${fixtureId}`),
  /** The competitions a group may be of, the reader's before. */
  poolOptions: () => getJson<Envelope<PoolOptions>>("/pools/options"),
  /** Makes one. 409 `name_needed`, `nothing_to_play`, `too_many_made`, `too_many_in`; 422 `invalid_name`, `name_goes_elsewhere`. */
  makePool: (body: PoolIn) => postJson<Envelope<{ id: number }>>("/pools", body),
  /** Says the score of a match, or changes it. 409 `match_started`, `not_in_a_pool`. */
  poolScore: (fixtureId: number, said: PoolScore) =>
    putJson<Envelope<{ fixture_id: number; said: PoolScore }>>(`/pools/scores/${fixtureId}`, said),
  /** What a link says, without a session: nobody's name. */
  poolInvite: (code: string) =>
    getJson<Envelope<PoolInvite>>(`/pools/invites/${encodeURIComponent(code)}`),
  /** Enters the group of a link. 403 `put_out`; 409 `name_needed`, `pool_over`, `pool_full`, `too_many_in`. */
  joinPool: (code: string) =>
    postJson<Envelope<{ id: number }>>(`/pools/invites/${encodeURIComponent(code)}`, {}),
  renamePool: (id: number, name: string) => patchJson<void>(`/pools/${id}`, { name }),
  /** Another link: the one before leads nowhere, and whoever is in it stays (UX-569). */
  newPoolLink: (id: number) => postJson<void>(`/pools/${id}/link`, {}),
  closePool: (id: number) => postJson<void>(`/pools/${id}/close`, {}),
  /** Puts somebody out, or lets them back. */
  putOutOfPool: (id: number, member: number, out: boolean) =>
    patchJson<void>(`/pools/${id}/people/${member}`, { out }),
  leavePool: (id: number) => deleteJson<void>(`/pools/${id}/people/me`),
  /** The players whose name goes with what is typed. */
  challengePlayers: (q: string) => getJson<Envelope<ChallengeName[]>>("/challenge/players", { q }),
  /** BE-124 (PM-09-06): a competition's expected table with the provider's xG. 404 while FBI_EXPECTED_TABLE is off; `not_available` without rows. */
  competitionExpectedTable: (id: number | string, season?: number) =>
    getJson<Envelope<ExpectedTableOut>>(
      `/competitions/${id}/expected-table${season === undefined ? "" : `?season=${season}`}`,
    ),
  /** C-16, private: the matrix of every graded competition and the last week of changes and shadow discrepancies. */
  adminAvailabilityMatrix: () =>
    getJson<Envelope<AvailabilityPrivate>>("/admin/availability/matrix"),
  /** BE-076 (plan PM, PM-04-05): the provider's requests by lane, endpoint and competition. 404 while FBI_USAGE_CONSOLE is off. */
  adminProviderUsage: (q: { until?: string | undefined; days?: number | undefined } = {}) =>
    getJson<Envelope<ProviderUsage>>("/admin/monitoring/provider-usage", q),
  /** IA-153 (plan PM, PM-12-01): the owner's private evaluation board. 404 while FBI_EVALUATION_BOARD is off. */
  adminEvaluationBoard: () => getJson<Envelope<EvaluationBoard>>("/admin/evaluation/board"),
  odds: () => getJson<Envelope<MatchSummary[]>>("/odds"),
  fixtureOdds: (id: number | string, market?: string) =>
    getJson<Envelope<FixtureOdds>>(`/odds/fixtures/${id}`, { market }),
  search: (q: string) => getJson<Envelope<SearchHit[]>>("/search", { q, limit: 8 }),
  /** C-10 (AP-B07): the readers' search in groups - teams, national teams, players, competitions, matches. C-10 1.2: with the reader's
   *  country («CO») or their time zone («America/Bogota»), its own teams go first: «nacional» is Atlético Nacional. */
  searchV2: (q: string, country?: string) =>
    getJson<Envelope<SearchV2>>("/search/v2", { q, country }),
  center: (id: number | string) => getJson<Envelope<MatchCenter | null>>(`/matches/${id}/center`),
  /** The two teams before the match, each figure with how many matches carry its data (REVIEW pt 5). */
  matchProfile: (id: number | string) =>
    getJson<Envelope<MatchProfile | null>>(`/matches/${id}/profile`),
  /** Every price captured for the match, with the Cronología's numbers (REVIEW pt 10). */
  matchMarkets: (id: number | string) =>
    getJson<Envelope<MatchMarkets | null>>(`/matches/${id}/markets`),
  /**
   * The structured markets by category, each price the one IN FORCE (plan Partidos y Match Center, F4a). Without
   * `category`, only the categories that have prices; with it, that category's markets. Read when a category is opened.
   */
  matchMarketCatalog: (id: number | string, category?: CatalogCategory) =>
    getJson<Envelope<MarketCatalog>>(`/matches/${id}/markets/catalog`, { category }),
  /** ANÁLISIS PREDIGOL: up to three cards, computed once per match by the worker and read by everyone. */
  matchAnalysis: (id: number | string, q: Preview = {}) =>
    getJson<Envelope<MatchAnalysis | null>>(`/matches/${id}/analysis`, q),
  /**
   * PRONÓSTICO PREDIGOL (plan F5): what PrediGol expects of the match, apart from its value and its picks. Null data
   * with `not_available`: users do not see it yet. `preview: "shadow"` (the Admin Console) adds the fair odds and the
   * decision layer's value and picks beside it.
   */
  matchForecast: (id: number | string, q: Preview = {}) =>
    getJson<Envelope<MatchForecast | null>>(`/matches/${id}/forecast`, q),
  /**
   * CALENDARIO (plan F4): what each team has played and has coming in every competition, and whether the list behind it is
   * whole. Null data with `not_available`: users do not see it yet. `preview: "shadow"` (the Admin Console) shows it either way.
   */
  matchCalendar: (id: number | string, q: Preview = {}) =>
    getJson<Envelope<MatchCalendar | null>>(`/matches/${id}/calendar`, q),
  /**
   * POSTPARTIDO (plan F7): a finished match put together in layers - the result, the statistics of the teams, the events, the
   * players, the tactics and the story of the score, the market from its opening to its close. Facts only. Null data with
   * `not_available`: users do not see it yet (or the match has none, and the section says why). `preview: "shadow"` (the Admin
   * Console) shows it either way, with the row as stored and the chain of rebuilds.
   */
  matchKnowledge: (id: number | string, q: Preview = {}) =>
    getJson<Envelope<MatchKnowledge | null>>(`/matches/${id}/knowledge`, q),
  /**
   * POSTPARTIDO (plan UX, B4): how what the reader saved on the match ended, and how and why each of PrediGol's published picks
   * did - the match's own facts, never what the post-mortem judges. Null data with `not_available`: readers do not see the
   * after-match yet (FBI_KNOWLEDGE_USERS=0). `preview: "shadow"` (the Admin Console) adds the shadow picks.
   */
  matchPostmatch: (id: number | string, q: Preview = {}) =>
    getJson<Envelope<PostMatch | null>>(`/matches/${id}/postmatch`, q),
  /**
   * LECTURA PREDIGOL (plan UX, A9): six sections of facts with their references - summary, context, data, market, risks and
   * the conclusion. Null data with `not_available`: the owner turned it off (FBI_READING_USERS=0).
   */
  matchReading: (id: number | string, q: Preview = {}) =>
    getJson<Envelope<MatchReading | null>>(`/matches/${id}/reading`, q),
  /** HOY (plan UX, A9): the matches around today with the forecast and a line of the reading, and the day's picks state. */
  today: () => getJson<Envelope<Today>>("/today"),
  /** «PARA TI» (closing plan 3.2): the reader's players, which of the day's picks are theirs and their notices. */
  meToday: () => getJson<MeToday>("/me/today"),
  /** The day's picks state and its reason alone, for the Picks page (the same as /today's no_pick). */
  noPick: () => getJson<Envelope<NoPick>>("/today/no-pick"),
  /** «Avisos» (decision 1): the notices decided for the reader in the last 30 days, newest first. */
  inbox: (filter: InboxFilter = "all", offset = 0) =>
    getJson<Inbox>("/me/inbox", {
      ...(filter === "all" ? {} : { filter }),
      ...(offset ? { offset: String(offset) } : {}),
    }),
  inboxUnread: () => getJson<InboxUnread>("/me/inbox/unread"),
  /** Mark notices read - these, or all of them - and learn what is left unread. */
  markInboxRead: (ids?: number[]) => postJson<InboxUnread>("/me/inbox/read", ids ? { ids } : {}),
  /** NOTICIAS (plan UX, A10): the match's verified news, confirmed first, rumours and the outdated last. */
  matchNews: (id: string) => getJson<Envelope<MatchNews | null>>(`/matches/${id}/news`),
  /**
   * Home's «Noticias» as a summary (plan de Inicio, 3.3): the reader's own - two at most - or, with `general`, the suggested
   * matches' - three at most, the same for everyone.
   */
  /** The Noticias section (decision 2): a page of the matches' news, newest first, with the page's filters. */
  newsFeed: (q: NewsFeedQuery = {}) =>
    getJson<Envelope<NewsFeed | null>>("/news", {
      ...(q.mine ? { mine: "true" } : {}),
      ...(q.status ? { status: q.status } : {}),
      ...(q.team ? { team: String(q.team) } : {}),
      ...(q.by ? { by: q.by } : {}),
      ...(q.offset ? { offset: String(q.offset) } : {}),
      ...(q.limit ? { limit: String(q.limit) } : {}),
    }),
  todayNews: (scope: "mine" | "general" = "mine") =>
    getJson<Envelope<TodayNews | null>>(
      scope === "general" ? "/today/news?scope=general" : "/today/news",
    ),
  /**
   * CÓMO LE VA A PREDIGOL (plan UX, A12): the published picks and how they went, the days without picks and why, the line
   * value, the forecast's calibration and what is in evaluation - always with its sample. Null data with `not_available`:
   * readers do not see it yet (FBI_TRANSPARENCY). `preview: "shadow"` (the owner) shows it either way.
   */
  transparency: (q: Preview = {}) => getJson<Envelope<Transparency | null>>("/transparency", q),
  /** A page of the published picks, newest kick-off first (`meta.total`, `meta.next_cursor`; plan de cierre UX, 1.5). */
  transparencyPicks: (q: { limit?: number; cursor?: string | undefined } & Preview = {}) =>
    getJson<Envelope<PublishedPick[]>>("/transparency/picks", {
      limit: q.limit ?? 20,
      cursor: q.cursor,
      preview: q.preview,
    }),
  liveBoard: () => getJson<Envelope<LiveBoard>>("/live"),
  players: (q: { q?: string | undefined; team_id?: number | undefined; limit?: number } = {}) =>
    getJson<Envelope<PlayerSummary[]>>("/players", {
      q: q.q,
      team_id: q.team_id,
      limit: q.limit ?? 100,
    }),
  player: (id: number | string) => getJson<Envelope<PlayerDetail | null>>(`/players/${id}`),
  /** BE-126: his matches of one competition season, sheet by sheet, and their sums. 404 while FBI_PROFILES is off. */
  playerMatches: (id: number | string, competitionId?: number, season?: number) =>
    getJson<Envelope<PlayerMatchesOut>>(`/players/${id}/matches`, {
      competition_id: competitionId,
      season,
    }),
  /** BE-152: what he did in each season of his career, wherever he played. 404 while FBI_PROFILES is off. */
  playerCareer: (id: number | string) => getJson<Envelope<PlayerCareer>>(`/players/${id}/career`),
  /** BE-133: his latest `limit` matches of every competition (1 to 20). Before BE-133 the API ignores `scope`. */
  playerMatchesAll: (id: number | string, limit: number) =>
    getJson<Envelope<PlayerMatchesOut>>(`/players/${id}/matches`, { scope: "all", limit }),
  /** Referees as people (plan F3): the list, the queue of doubts, one person and the decisions on them. */
  referees: (q: { q?: string | undefined; limit?: number; offset?: number } = {}) =>
    getJson<Envelope<RefereeList>>("/admin/referees", {
      q: q.q,
      limit: q.limit ?? 50,
      offset: q.offset ?? 0,
    }),
  refereeQueue: (
    q: { status?: PairStatus; reason?: string | undefined; limit?: number; offset?: number } = {},
  ) =>
    getJson<Envelope<RefereeQueue>>("/admin/referees/queue", {
      status: q.status ?? "open",
      reason: q.reason,
      limit: q.limit ?? 50,
      offset: q.offset ?? 0,
    }),
  referee: (id: number | string) => getJson<Envelope<RefereeDetail>>(`/admin/referees/${id}`),
  refereeMerge: (id: number, body: RefereeMergeBody) =>
    postJson<Envelope<RefereeActionResult>>(`/admin/referees/${id}/merge`, body),
  refereeUndo: (eventId: number) =>
    postJson<Envelope<RefereeActionResult>>(`/admin/referees/events/${eventId}/undo`, {}),
  refereeSplit: (id: number, body: RefereeSplitBody) =>
    postJson<Envelope<RefereeActionResult>>(`/admin/referees/${id}/split`, body),
  refereeReject: (id: number, body: RefereePairBody) =>
    postJson<Envelope<RefereeActionResult>>(`/admin/referees/${id}/reject`, body),
  refereeReopen: (id: number, body: RefereePairBody) =>
    postJson<Envelope<RefereeActionResult>>(`/admin/referees/${id}/reopen`, body),
  refereeRename: (id: number, body: RefereeRenameBody) =>
    postJson<Envelope<RefereeActionResult>>(`/admin/referees/${id}/rename`, body),
  standings: (competitionId: number | string, season?: number) =>
    getJson<Envelope<CompetitionTable | null>>(`/competitions/${competitionId}/standings`, {
      season,
    }),
  competitionReference: (competitionId: number | string, season?: number) =>
    getJson<Envelope<CompetitionReference | null>>(`/competitions/${competitionId}/reference`, {
      season,
    }),

  // ── Admin Console (SUPER_ADMIN) ───────────────────────────────────────────
  overview: () => getJson<Envelope<Overview>>("/admin/overview"),
  quality: () => getJson<Envelope<QualityReport>>("/admin/health/quality"),
  coverage: () => getJson<Envelope<CoverageRow[]>>("/admin/data-quality/coverage"),
  issues: () => getJson<Envelope<QualityIssue[]>>("/admin/data-quality/issues"),
  runs: (limit = 20) => getJson<Envelope<RunSummary[]>>("/admin/ingestion/runs", { limit }),
  jobs: () => getJson<Envelope<JobHealth[]>>("/admin/ops/jobs"),
  /** The owner's test of error reporting (plan UX, A2): always answers 500, with the request id to look for. */
  monitoringTestError: () => postJson<void>("/admin/monitoring/test-error", {}),
  match: (id: number | string) => getJson<Envelope<MatchDetail>>(`/admin/matches/${id}`),
  audit: (id: number | string) => getJson<Envelope<MatchAudit>>(`/admin/matches/${id}/audit`),
  providerPrediction: (id: number | string) =>
    getJson<Envelope<ProviderPredictionView | null>>(`/admin/matches/${id}/provider-prediction`),
  /** Why a match has news or not (IA-019): the owner's diagnosis in «Avanzado / Auditoría». */
  newsDiagnosis: (id: number | string) =>
    getJson<Envelope<NewsDiagnosis>>(`/admin/matches/${id}/news/diagnostics`),
  oddsIntelligence: () => getJson<Envelope<OddsIntelligence>>("/admin/odds/intelligence"),
  analyst: () => getJson<Envelope<AnalystStatus>>("/admin/analyst"),
  analystTool: (name: string, args: Record<string, string | number | undefined>) =>
    getJson<ToolResult>(`/admin/analyst/tools/${encodeURIComponent(name)}`, args),
  ask: (question: string) =>
    postJson<Envelope<AnalystReply | null>>("/admin/analyst/ask", { question }),
  aiStatus: () => getJson<Envelope<AiStatus>>("/admin/ai/status"),
  aiRuns: (kind?: AiRunKind) =>
    getJson<Envelope<AiRunRow[]>>("/admin/ai/runs", { kind, limit: 50 }),
  aiReport: (day?: string) => getJson<Envelope<AiReport | null>>("/admin/ai/report", { day }),
  aiFlags: (source: SetSource, day?: string) =>
    getJson<Envelope<AiFlags>>("/admin/ai/flags", { day, source }),
  aiReportRun: (day?: string) =>
    postJson<Envelope<AiReport | null>>("/admin/ai/report/run", day ? { day } : {}),
  aiReviewRun: (source: SetSource, day?: string) =>
    postJson<Envelope<AiFlags>>("/admin/ai/review/run", day ? { day, source } : { source }),
  evolution: () => getJson<Envelope<EvolutionOverview>>("/admin/evolution"),
  evolutionDashboard: (day?: string) =>
    getJson<Envelope<EvolutionDashboard>>("/admin/evolution/dashboard", { day }),
  /** The model code against its promotions (plan F12); the server keeps an answer five minutes. */
  codePromotions: (days?: number) =>
    getJson<Envelope<CodePromotions>>("/admin/evolution/code-promotions", { days }),
  proposeHypothesis: (body: {
    title: string;
    hypothesis: string;
    rationale: string;
    target?: HypothesisTarget;
  }) => postJson<Envelope<{ id: number }>>("/admin/evolution/hypotheses", body),
  /** RECHAZAR, INVESTIGAR or APROBAR EXPERIMENTO. None of them changes a rule, a model or a pick. */
  decideHypothesis: (id: number, decision: HypothesisDecision | "accept", note?: string) =>
    postJson<Envelope<{ status: string }>>(`/admin/evolution/hypotheses/${id}/decision`, {
      decision,
      note: note || null,
    }),
  /** Only a DONE experiment whose gate passed; the owner types PROMOTE. */
  promoteHypothesis: (id: number, note?: string) =>
    postJson<Envelope<{ status: string }>>(`/admin/evolution/hypotheses/${id}/promote`, {
      confirm: "PROMOTE",
      note: note || null,
    }),

  // ── the AI decision layer (Admin Console) ─────────────────────────────────
  aiOverview: () => getJson<Envelope<AiOverview>>("/admin/ai/overview"),
  aiReviews: (
    q: {
      day?: string | undefined;
      engine?: AiEngine;
      decision?: AiDecision | undefined;
      fixture_id?: number | undefined;
      limit?: number;
    } = {},
  ) => getJson<Envelope<AiReviewRow[]>>("/admin/ai/reviews", q as Params),
  aiReview: (id: number) => getJson<Envelope<AiReviewDetail>>(`/admin/ai/reviews/${id}`),
  aiPacket: (fixtureId: number | string) =>
    getJson<Envelope<AiPacketView | null>>(`/admin/ai/packets/${fixtureId}`),
  aiEvidence: (q: { fixture_id?: number | undefined; status?: EvidenceStatus | undefined } = {}) =>
    getJson<Envelope<AiEvidenceRow[]>>("/admin/ai/evidence", q as Params),
  aiCosts: () => getJson<Envelope<AiCosts>>("/admin/ai/costs"),
  /** The agents (plan IA, phase 1): the registry, the engine of each family, what the state job wrote, the queue and the audit. Reading only. */
  aiAgents: (days = 7) => getJson<Envelope<AgentsOverview>>("/admin/ai/agents", { days }),
  /** Research by entity and topic (plan IA, phase 2): what research v2 kept, found, spent and reused, v1 against v2, and its gate. Reading only. */
  aiResearchEntities: (days = 7) =>
    getJson<Envelope<EntityResearchOverview>>("/admin/ai/research/entities", { days }),
  /** The file of one match: its live state, every state it went through, and the tasks and attempts of the agents on it. */
  aiMatchState: (fixtureId: number | string) =>
    getJson<Envelope<MatchState>>(`/admin/ai/matches/${fixtureId}/state`),
  aiShadow: () => getJson<Envelope<ShadowReportRow[]>>("/admin/ai/shadow"),
  /** The seven arms of the shadow (plan IA phase 3) side by side over the last `days`, the assignments and the "enough data" counts. Reading only. */
  aiShadowArms: (days = 30) => getJson<Envelope<ShadowArms>>("/admin/ai/shadow/arms", { days }),
  /** Plan IA, phase 5: the attribution of the shadow, the coverage of Gate B and the hypotheses by agent and version. */
  aiAttribution: (days = 14) =>
    getJson<Envelope<AttributionOverview>>("/admin/ai/attribution", { days }),
  /** C01-C08 of the shadow: counts by code, what the Council did with what they touch, and the most recent ones. */
  aiContradictions: (q: { days?: number; code?: ContraCode | undefined; limit?: number } = {}) =>
    getJson<Envelope<Contradictions>>("/admin/ai/contradictions", q as Params),
  /** The attempts of the agents on a Bogotá day, with filters, and the day's Opus calls against the shadow's cap. */
  aiAgentRuns: (q: AgentRunsQuery = {}) =>
    getJson<Envelope<AgentRuns>>("/admin/ai/agent-runs", q as Params),
  /** The file of a match for the shadow: assignment, candidates, assessments, contradictions, verdicts side by side, calls. */
  aiMatchShadow: (fixtureId: number | string, pass?: string) =>
    getJson<Envelope<ShadowFile>>(`/admin/ai/matches/${fixtureId}/shadow`, { pass_kind: pass }),
  aiMemory: (kind?: string) => getJson<Envelope<AiMemoryEvent[]>>("/admin/ai/memory", { kind }),
  aiRunRequests: () => getJson<Envelope<AiRunRequest[]>>("/admin/ai/run-requests"),
  aiToday: (day?: string) => getJson<Envelope<AiToday>>("/admin/ai/today", { day }),
  aiResearch: (day?: string) => getJson<Envelope<AiResearchRow[]>>("/admin/ai/research", { day }),
  aiPostmortems: (
    q: {
      day?: string | undefined;
      verdict?: string | undefined;
      classification?: string | undefined;
      fixture_id?: number | undefined;
    } = {},
  ) => getJson<Envelope<PickPostmortem[]>>("/admin/ai/postmortems", q as Params),
  aiSources: (days = 7) => getJson<Envelope<AiSourceRow[]>>("/admin/ai/sources", { days }),
  aiDailyReviews: (days = 30) =>
    getJson<Envelope<DailyReviewDay[]>>("/admin/ai/daily-reviews", { days }),
  aiMatchMemory: (f: MemoryFilters, limit = 50) =>
    getJson<Envelope<MatchMemory[]>>("/admin/ai/match-memory", { ...f, limit } as Params),
  aiDailyReview: (day: string) =>
    getJson<Envelope<DailyReview | null>>(`/admin/ai/daily-reviews/${day}`),
  aiComparison: () => getJson<Envelope<AiComparison>>("/admin/ai/comparison"),
  requestAiRun: (body: { kind: "analysis" | "learning"; fixture_id?: number | null }) =>
    postJson<Envelope<AiRunQueued>>("/admin/ai/run-requests", body),
  // ── PrediGol Intelligence (Admin Console) ────────────────────────────────
  intelDay: (day?: string) => getJson<Envelope<IntelDay>>("/admin/intelligence/day", { day }),
  intelDecisions: (
    q: {
      day?: string | undefined;
      state?: IntelState | undefined;
      market?: string | undefined;
    } = {},
  ) =>
    getJson<Envelope<{ day: string; items: IntelDecisionRow[] }>>(
      "/admin/intelligence/decisions",
      q as Params,
    ),
  intelDecision: (id: number) =>
    getJson<Envelope<IntelDecisionDetail>>(`/admin/intelligence/decisions/${id}`),
  intelDossier: (fixtureId: number | string) =>
    getJson<Envelope<IntelDossier>>(`/admin/intelligence/matches/${fixtureId}/dossier`),
  /** The dossier's picker: a Bogotá day, or a text (team, competition or match id) within 45 days of it. */
  intelMatches: (
    q: { day?: string | undefined; q?: string | undefined; limit?: number | undefined } = {},
  ) => getJson<Envelope<IntelPicker>>("/admin/intelligence/matches", q as Params),
  /** The picks that come out of a match's reading (C-19): of the next hours and the last 36. 404 while they are not made. */
  ideaPicks: (hours = 48) =>
    getJson<Envelope<IdeaPicks>>("/admin/intelligence/idea-picks", { hours }),
  /** Those of its match, by the number of one of them, of any day: 404 when there is none with it. */
  ideaPick: (id: number) => getJson<Envelope<IdeaPicks>>(`/admin/intelligence/idea-picks/${id}`),
  /** Those of one match, with what its reading said of each idea and why there was no pick. */
  matchIdeaPicks: (fixtureId: number) =>
    getJson<Envelope<IdeaPicks>>(`/admin/intelligence/matches/${fixtureId}/idea-picks`),
  /** The registry of context factors as it stands. */
  intelFactors: () => getJson<Envelope<IntelFactorsRegistry>>("/admin/intelligence/factors"),
  intelCalibration: () => getJson<Envelope<IntelCalibration>>("/admin/intelligence/calibration"),
  intelMemory: (
    q: {
      entity_type?: string | undefined;
      q?: string | undefined;
      aspect?: string | undefined;
      limit?: number | undefined;
    } = {},
  ) =>
    getJson<Envelope<{ items: IntelMemoryRow[]; total: number }>>(
      "/admin/intelligence/memory",
      q as Params,
    ),
  intelReports: (day?: string) =>
    getJson<
      Envelope<{
        days: Array<{ day: string; revisions: number; built_at: string }>;
        report: {
          day: string;
          revision: number;
          built_at: string;
          text: string;
          content: Record<string, unknown>;
        } | null;
      }>
    >("/admin/intelligence/reports", { day }),
  intelMarkets: () =>
    getJson<
      Envelope<{
        run: { id: number; started_at: string; status: string } | null;
        by_status: Record<string, number>;
        items: IntelMarketRow[];
      }>
    >("/admin/intelligence/markets"),
  intelPriceClock: () => getJson<Envelope<IntelPriceClock>>("/admin/intelligence/price-clock"),
  intelMarketMatrix: () =>
    getJson<Envelope<IntelMarketMatrix>>("/admin/intelligence/market-matrix"),
  /** The families in shadow (plan F10.17, F11.11): what they decided, how each was graded, what became of it and what they remember. */
  intelFamilies: (
    q: {
      family?: string | undefined;
      state?: string | undefined;
      days?: number | undefined;
      limit?: number | undefined;
    } = {},
  ) => getJson<Envelope<IntelFamilies>>("/admin/intelligence/families", q as Params),
  /** The parlay laboratory (IA-258, IA-260): internal and in shadow; SUPER_ADMIN only. */
  parlayLabSummary: () => getJson<Envelope<LabSummary>>("/admin/intelligence/parlay-lab/summary"),
  parlayLabGeneration: (q: { day?: string | undefined; limit?: number | undefined } = {}) =>
    getJson<Envelope<LabGeneration>>("/admin/intelligence/parlay-lab/generation", q as Params),
  parlayLabResults: (q: LabFilters = {}) =>
    getJson<Envelope<LabResults>>("/admin/intelligence/parlay-lab/results", q as Params),
  parlayLabCombos: (
    q: LabFilters & { cursor?: number | undefined; limit?: number | undefined } = {},
  ) => getJson<Envelope<LabCombos>>("/admin/intelligence/parlay-lab/combos", q as Params),
  parlayLabCombo: (id: number) =>
    getJson<Envelope<LabComboDetail>>(`/admin/intelligence/parlay-lab/combos/${id}`),
  parlayLabCalibration: (q: { eligible?: boolean | undefined } = {}) =>
    getJson<Envelope<LabCalibration>>("/admin/intelligence/parlay-lab/calibration", q as Params),
  parlayLabHealth: () => getJson<Envelope<LabHealth>>("/admin/intelligence/parlay-lab/health"),
  parlayLabPatterns: () =>
    getJson<Envelope<LabPatterns>>("/admin/intelligence/parlay-lab/patterns"),
  parlayLabExperiments: () =>
    getJson<Envelope<LabExperiments>>("/admin/intelligence/parlay-lab/experiments"),
  parlayLabLearning: () =>
    getJson<Envelope<LabLearning>>("/admin/intelligence/parlay-lab/learning"),
  intelRuns: () =>
    getJson<
      Envelope<{
        items: IntelRun[];
        leakage_audit: Array<{
          day: string;
          rule: string;
          n_checked: number;
          n_violations: number;
          checked_at: string;
        }>;
      }>
    >("/admin/intelligence/runs"),
  intelCosts: () => getJson<Envelope<IntelCosts>>("/admin/intelligence/costs"),
  notifications: () => getJson<Envelope<NotificationsOverview>>("/admin/notifications"),
  rankings: (competitionId?: number, pool: RatingPool = "men") =>
    getJson<Envelope<Rankings | null>>("/admin/rankings", {
      competition_id: competitionId,
      pool,
      limit: 200,
    }),
  models: () => getJson<Envelope<ModelsOverview>>("/admin/models"),
  researchV2: () => getJson<Envelope<ResearchOverview>>("/admin/research/v2"),
  picks: () => getJson<Envelope<PicksOverview>>("/admin/picks"),
  /** The day's selection funnel (REVIEW B1): every stage of the daily set's rule, what stopped where. */
  selectionFunnel: (source: "evaluation" | "qualified") =>
    getJson<Envelope<SelectionFunnel>>("/admin/picks/funnel", { source }),
  settlementLatency: (days = 7) =>
    getJson<Envelope<SettlementLatency>>("/admin/picks/settlement", { days }),
  performance: () => getJson<Envelope<PerformanceSummary>>("/admin/performance"),
  competitionProfiles: () =>
    getJson<Envelope<CompetitionProfile[]>>("/admin/analytics/competitions"),
  teamAnalytics: (id: number | string) =>
    getJson<Envelope<TeamAnalytics>>(`/admin/analytics/teams/${id}`),
  marketAnalytics: () => getJson<Envelope<MarketAnalytics>>("/admin/analytics/market"),
  experiments: () => getJson<Envelope<ExperimentSummary[]>>("/admin/analytics/experiments"),
  dataCoverage: () => getJson<Envelope<CoverageCell[]>>("/admin/analytics/coverage"),
  migration: () => getJson<Envelope<MigrationProgress>>("/admin/analytics/migration"),
  admin: () => getJson<Envelope<AdminOverview>>("/admin/system"),
  /** Where the server's disk goes, the copies, the last cleanup and the retention policy (reading only). */
  adminStorage: () => getJson<Envelope<StorageOverview>>("/admin/storage"),
  users: () => getJson<Envelope<AdminUser[]>>("/admin/users"),
  /** The readers' privacy requests (plan UX, A4), open first by their legal deadline. */
  privacyRequests: (status: "open" | "all" = "open") =>
    getJson<AdminPrivacyRequest[]>("/admin/privacy-requests", { status }),
  answerPrivacyRequest: (id: number, body: PrivacyAnswerIn) =>
    postJson<AdminPrivacyRequest>(`/admin/privacy-requests/${id}/answer`, body),
  /** The support inbox (plan UX, A14): tickets and privacy requests, waiting first by priority, with their counts. */
  supportInbox: (q: InboxQuery = {}) =>
    getJson<AdminInbox>("/admin/support", {
      status: q.status ?? "open",
      category: q.category,
      priority: q.priority,
    }),
  answerTicket: (id: number, body: TicketAnswerIn) =>
    postJson<AdminTicket>(`/admin/support/${id}/answer`, body),
  /** The queue of messages to readers (plan UX, A5): sending on or off, today's count, the latest messages. */
  messageQueue: (status?: MessageStatus) =>
    getJson<OutboxSummary>("/admin/messages", status ? { status } : {}),
  messagePreview: (id: number) => getJson<OutboxPreview>(`/admin/messages/${id}/preview`),
  /** The exact e-mail of a template in a language, with its sample or the parameters given (AP-M02). Nothing is sent. */
  previewTemplate: (body: MessagePreviewIn) =>
    postJson<OutboxPreview>("/admin/messages/preview", body),
  /** «Enviarme una prueba»: the template queued for the administrator's own account. 429 test_limit, 422 test_unavailable. */
  sendTemplateTest: (body: MessagePreviewIn) =>
    postJson<MessageTestOut>("/admin/messages/test", body),
  // ── the owner's communiqués (closing plan 4.3) ────────────────────────────
  /** Public: what the owner has published and is in force now (the banners and Novedades' entries). */
  activeAnnouncements: () => getJson<ActiveAnnouncements>("/announcements/active"),
  announcements: () => getJson<AnnouncementList>("/admin/announcements"),
  createAnnouncement: (body: AnnouncementIn) =>
    postJson<Announcement>("/admin/announcements", body),
  /** 409 not_a_draft: only a draft is edited. */
  editAnnouncement: (id: number, body: AnnouncementIn) =>
    putJson<Announcement>(`/admin/announcements/${id}`, body),
  announcementLog: (id: number) => getJson<AnnouncementLogLine[]>(`/admin/announcements/${id}/log`),
  /** Step one: what each destination will say, and the code step two needs (ten minutes). */
  previewAnnouncement: (id: number) =>
    postJson<AnnouncementPreview>(`/admin/announcements/${id}/preview`, {}),
  /** Step two: the code and the typed word PUBLICAR. 409 confirmation_expired, 403 bad_code, 422 bad_phrase, 429 daily_cap. */
  publishAnnouncement: (id: number, body: { code: string; phrase: string }) =>
    postJson<AnnouncementPublished>(`/admin/announcements/${id}/publish`, body),
  retractAnnouncement: (id: number) => postJson<void>(`/admin/announcements/${id}/retract`, {}),
  /** Product analytics (plan UX, A6): activation, habit, usage, devices - only with enough readers. */
  productOverview: () => getJson<ProductOverview>("/admin/product"),
  /** The survey with its n, «¿Te sirvió?» per kind and the newest comments (never who wrote them) - plan UX, B6. */
  feedbackOverview: (days = 90) => getJson<FeedbackOverview>("/admin/product/feedback", { days }),
  /** Live devices by browser and a week of notices by category - counts, never who (plan UX, B7). */
  pushOverview: () => getJson<PushOverview>("/admin/product/push"),
  createUser: (body: AdminUserCreate) => postJson<Envelope<AdminUser>>("/admin/users", body),
  /** Invitations (plan UX, A7): whether they can be sent, sending one, sending it again. */
  selfServiceState: () => getJson<SelfServiceState>("/admin/users/self-service"),
  inviteUser: (body: AdminInviteIn) => postJson<Envelope<AdminUser>>("/admin/users/invite", body),
  resendInvitation: (id: number) =>
    postJson<Envelope<AdminUser>>(`/admin/users/${id}/invitation`, {}),
  // the membership (plan UX, A8): the owner records; every answer is the account's membership as the console reads it
  adminMembership: (id: number) => getJson<AdminMembership>(`/admin/users/${id}/membership`),
  // the notices of payment «ya pagué» (UX-090): the owner verifies and decides; every answer is the notice as the queue reads it
  adminPaymentRequests: (status: "submitted" | "all" = "submitted") =>
    getJson<AdminPaymentRequests>("/admin/payment-requests", { status }),
  approvePaymentRequest: (id: number, body: ApproveIn = {}) =>
    postJson<AdminPaymentRequest>(`/admin/payment-requests/${id}/approve`, body),
  rejectPaymentRequest: (id: number, body: RejectIn) =>
    postJson<AdminPaymentRequest>(`/admin/payment-requests/${id}/reject`, body),
  annulPaymentRequest: (id: number, reason: string) =>
    postJson<AdminPaymentRequest>(`/admin/payment-requests/${id}/annul`, { reason }),
  // the coupons of the membership (UX-005): the owner creates one when he wants and may disable it
  adminCoupons: () => getJson<AdminCoupons>("/admin/coupons"),
  createCoupon: (body: CouponCreateIn) => postJson<AdminCoupon>("/admin/coupons", body),
  disableCoupon: (id: number) => postJson<AdminCoupon>(`/admin/coupons/${id}/disable`, {}),
  recordPayment: (id: number, body: PaymentIn) =>
    postJson<PaymentRecorded>(`/admin/users/${id}/membership/payments`, body),
  grantCourtesy: (id: number, days: number, reason: string) =>
    postJson<AdminMembership>(`/admin/users/${id}/membership/courtesy`, { days, reason }),
  startTrial: (id: number, days: number) =>
    postJson<AdminMembership>(`/admin/users/${id}/membership/trial`, { days }),
  suspendMembership: (id: number, reason: string) =>
    postJson<AdminMembership>(`/admin/users/${id}/membership/suspend`, { reason }),
  liftMembership: (id: number, reason?: string) =>
    postJson<AdminMembership>(`/admin/users/${id}/membership/lift`, reason ? { reason } : {}),
  renewalIntent: (id: number, willRenew: boolean, reason?: string) =>
    postJson<AdminMembership>(`/admin/users/${id}/membership/renewal`, {
      will_renew: willRenew,
      ...(reason ? { reason } : {}),
    }),
  /** Deleting an account as anonymisation, with its address typed again (plan UX, A7). Cannot be undone. */
  anonymiseUser: (id: number, confirm: string) =>
    postJson<Envelope<AdminAnonymised>>(`/admin/users/${id}/anonymise`, { confirm }),
  resetUserPassword: (id: number, password?: string) =>
    postJson<Envelope<AdminPasswordResult>>(
      `/admin/users/${id}/password`,
      password ? { password } : {},
    ),
  resetUserMfa: (id: number) => postJson<Envelope<AdminUser>>(`/admin/users/${id}/mfa/reset`, {}),
  unlockUser: (id: number) => postJson<Envelope<AdminUser>>(`/admin/users/${id}/unlock`, {}),
  revokeUserSessions: (id: number) =>
    postJson<Envelope<{ revoked: number }>>(`/admin/users/${id}/sessions/revoke`, {}),
  updateUser: (
    id: number,
    body: { role?: string; status?: "active" | "disabled"; mfa_required?: boolean },
  ) => patchJson<Envelope<AdminUser>>(`/admin/users/${id}`, body),
  authAudit: (
    q: {
      action?: string | undefined;
      family?: AuditFamily | undefined;
      limit?: number;
      offset?: number;
    } = {},
  ) => getJson<Envelope<AuditEvent[]>>("/admin/audit", q as Params),
  /** Every kind of event the trail holds, with how many: the audit page's filter (plan UX, B10). */
  authAuditActions: (since?: string) =>
    getJson<Envelope<AuditActionCount[]>>("/admin/audit/actions", since ? { since } : undefined),
  /** One account's open sessions, for the owner: no cookie, only what names them (plan UX, B10). */
  userSessions: (id: number) => getJson<Envelope<SessionInfo[]>>(`/admin/users/${id}/sessions`),

  // ── the customer's card (plan UX, B10) ──────────────────────────────────────
  customers: (q: { view?: CustomerView; q?: string; limit?: number; offset?: number } = {}) =>
    getJson<CustomerList>("/admin/customers", q as Params),
  /** How many people open an account themselves, confirm it and pay (UX-633). */
  arrivals: () => getJson<Envelope<Arrivals>>("/admin/customers/arrivals"),
  customer: (id: number) => getJson<Customer>(`/admin/customers/${id}`),
  addCustomerNote: (id: number, note: string) =>
    postJson<Envelope<CustomerNote>>(`/admin/customers/${id}/notes`, { note }),
  /** Reading a reader's consents with their proof is recorded in the trail. */
  customerConsents: (id: number) =>
    getJson<Envelope<ConsentRecord[]>>(`/admin/customers/${id}/consents`),
  /** Reviewing a ticket is recorded in the trail. */
  customerTicket: (id: number, ticketId: number) =>
    getJson<TicketReview>(`/admin/customers/${id}/tickets/${ticketId}`),
  /** The copy of a reader's data, with the owner's password (and code) first; recorded in the trail. */
  exportCustomer: (id: number, body: { password: string; code?: string | null }) =>
    postJson<Record<string, unknown>>(`/admin/customers/${id}/export`, body),

  /** The owner asks to change a reader's address (UX-544): two e-mails leave and nothing changes until the new one confirms it. */
  askEmailChange: (id: number, body: EmailChangeIn) =>
    postJson<Envelope<CustomerEmailChange>>(`/admin/customers/${id}/email`, body),
  cancelEmailChange: (id: number) =>
    deleteJson<Envelope<CustomerEmailChange>>(`/admin/customers/${id}/email`),

  // ── data truth ────────────────────────────────────────────────────────────
  truthLatest: () => getJson<Envelope<TruthSummary | null>>("/admin/truth/latest"),
  truthRun: (id: number) => getJson<Envelope<TruthSummary | null>>(`/admin/truth/runs/${id}`),
  truthRuns: () => getJson<Envelope<TruthRun[]>>("/admin/truth/runs", { limit: 30 }),
  truthV2: () => getJson<Envelope<TruthV2Overview>>("/admin/truth/v2", { limit: 300 }),
  decideEvidence: (
    code: string,
    status: "OPEN" | "FIXED" | "ACCEPTED" | "MONITOR",
    note?: string,
  ) => postJson<Envelope<EvidenceEntry | null>>(`/admin/truth/v2/ledger/${code}`, { status, note }),
  truthFindings: (runId: number, q: FindingsQuery = {}) =>
    getJson<Envelope<TruthFinding[]>>(`/admin/truth/runs/${runId}/findings`, q as Params),
  freshness: () => getJson<Envelope<FreshnessReport>>("/admin/data/freshness"),
  datasets: () => getJson<Envelope<DatasetRegister>>("/admin/data/datasets"),
  gate: (hours = 72) => getJson<Envelope<GateReport>>("/admin/data/gate", { horizon_hours: hours }),
  standingsAudit: () => getJson<Envelope<StandingsAuditRow[]>>("/admin/data/standings"),
  repairs: () => getJson<Envelope<DataRepair[]>>("/admin/data/repairs", { limit: 200 }),
  validation: () => getJson<Envelope<ValidationSummary>>("/admin/data/validation"),
  competitionScores: (q: ScoresQuery = {}) =>
    getJson<Envelope<CompetitionScoreRow[]>>("/admin/data/validation/competitions", q as Params),
  quarantine: () =>
    getJson<Envelope<QuarantinedFixture[]>>("/admin/data/validation/quarantine", { limit: 200 }),
  oddsCoverage: (days = 14) =>
    getJson<Envelope<OddsCoverageReport>>("/admin/data/odds-coverage", { days }),
};

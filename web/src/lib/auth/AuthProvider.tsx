/**
 * Who is signed in, what they may do, and how they want things shown.
 *
 * The session lives in an HttpOnly cookie the browser never reads: this layer only
 * asks the API who it is (/auth/me). Permissions here decide what is PRESENTED; the
 * API enforces them independently on every request.
 */
import { setDisplay, setPricesOff } from "@/lib/display";
import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useState,
  type ReactNode,
} from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { apiAway } from "@/lib/api/comeBack";
import { LiveApiError, STAGE_EVENT, UNAUTHENTICATED_EVENT, v1 } from "@/lib/api/v1/client";
import { live } from "@/lib/api/v1/queries";
import type {
  Language,
  MatrixMode,
  MatrixModule,
  Me,
  PermissionKey,
  PreferencesIn,
} from "@/lib/api/v1/types_auth";
import { browserLocale, isLocale, rememberLocale, type Locale } from "@/lib/i18n";
import { forgetEarly, opensFor, rememberReader } from "@/lib/early";
import { setObservedUser } from "@/lib/observability";
import { detectTimeZone, isValidTimeZone } from "@/lib/time";

/** staged: the password was right, but a step of signing in is still owed (user.stage). */
export type AuthStatus = "loading" | "anonymous" | "staged" | "signed-in" | "error";

interface AuthValue {
  status: AuthStatus;
  user: Me | null;
  error: LiveApiError | null;
  /** True after the API said this browser's session ended (not after a plain sign-out). */
  sessionExpired: boolean;
  can: (permission: PermissionKey) => boolean;
  isSuperAdmin: boolean;
  /** SUPER_ADMIN looking at the product as a USER would. Presentation only. */
  previewAsUser: boolean;
  setPreviewAsUser: (on: boolean) => void;
  /** What the screen should show: admin chrome and admin-only controls. */
  showAdmin: boolean;
  /** Admin-only: lay unqualified shadow picks out as the product would (clearly labelled). */
  shadowPreview: boolean;
  setShadowPreview: (on: boolean) => void;
  locale: Locale;
  timeZone: string;
  signIn: (email: string, password: string) => Promise<Me>;
  /** A step of signing in answered with the next Me (a new session): store it. */
  completeStep: (who: Me) => void;
  signOut: () => Promise<void>;
  updatePreferences: (prefs: PreferencesIn) => Promise<Me>;
  setLocale: (locale: Locale) => Promise<void>;
  retry: () => void;
}

const AuthContext = createContext<AuthValue | null>(null);
/** The context itself, for tests that draw a component as a signed-in reader without the whole provider. */
export const AuthContextForTests = AuthContext;
const PREVIEW_KEY = "predigol.previewAsUser";
const SHADOW_KEY = "predigol.shadowPreview";

function readFlag(key: string): boolean {
  try {
    return window.sessionStorage.getItem(key) === "1";
  } catch {
    return false;
  }
}

function writeFlag(key: string, on: boolean): void {
  try {
    if (on) window.sessionStorage.setItem(key, "1");
    else window.sessionStorage.removeItem(key);
  } catch {
    /* storage unavailable: the flag lasts for this page only */
  }
}

export function AuthProvider({ children }: { children: ReactNode }) {
  const queryClient = useQueryClient();
  const me = useQuery({ ...live.me });
  const [previewAsUser, setPreview] = useState<boolean>(() => readFlag(PREVIEW_KEY));
  const [shadowOn, setShadowOn] = useState<boolean>(() => readFlag(SHADOW_KEY));
  const [sessionExpired, setSessionExpired] = useState(false);
  const [anonLocale, setAnonLocale] = useState<Locale>(browserLocale);

  const error = me.error instanceof LiveApiError ? me.error : null;
  const user = me.data ?? null;
  // The account's pseudonym on the errors the page reports (plan UX, A2); none once signed out.
  useEffect(() => setObservedUser(user?.observability_id ?? null), [user?.observability_id]);
  // While it asks again after the API was not there, the reader keeps what says so: not the opening screen, on and off (UX-362)
  const [away, setAway] = useState(false);
  useEffect(() => {
    if (!me.isPending) setAway(apiAway(error) && !user);
  }, [me.isPending, error, user]);
  const status: AuthStatus = me.isPending
    ? away
      ? "error"
      : "loading"
    : user
      ? user.stage && user.stage !== "full"
        ? "staged"
        : "signed-in"
      : error && error.status !== 401
        ? "error"
        : "anonymous";
  // The next visit asks ahead for the first answers of its page, only for who is reading (UX-609), or goes to the sign-in (UX-619)
  const reads = opensFor(user);
  useEffect(() => {
    if (status === "signed-in") rememberReader(reads);
    else if (status === "anonymous") rememberReader(null);
  }, [status, reads]);

  useEffect(() => {
    function onUnauthenticated() {
      setSessionExpired(true);
      forgetEarly();
      queryClient.setQueryData(["auth", "me"], null);
      void queryClient.invalidateQueries({ queryKey: ["auth", "me"] });
    }
    function onStage() {
      void queryClient.invalidateQueries({ queryKey: ["auth", "me"] });
    }
    window.addEventListener(UNAUTHENTICATED_EVENT, onUnauthenticated);
    window.addEventListener(STAGE_EVENT, onStage);
    return () => {
      window.removeEventListener(UNAUTHENTICATED_EVENT, onUnauthenticated);
      window.removeEventListener(STAGE_EVENT, onStage);
    };
  }, [queryClient]);

  const setPreviewAsUser = useCallback((on: boolean) => {
    setPreview(on);
    writeFlag(PREVIEW_KEY, on);
  }, []);

  const setShadowPreview = useCallback((on: boolean) => {
    setShadowOn(on);
    writeFlag(SHADOW_KEY, on);
  }, []);

  const completeStep = useCallback(
    (who: Me) => {
      // A new session (each step issues one): nothing cached under the old one is kept.
      forgetEarly();
      queryClient.removeQueries({ predicate: (q) => q.queryKey[0] !== "auth" });
      queryClient.setQueryData(["auth", "me"], who);
      setSessionExpired(false);
      rememberLocale(who.language);
    },
    [queryClient],
  );

  const signIn = useCallback(
    async (email: string, password: string) => {
      const who = await v1.login(email, password);
      completeStep(who);
      return who;
    },
    [completeStep],
  );

  const signOut = useCallback(async () => {
    try {
      await v1.logout();
    } finally {
      forgetEarly();
      setPreviewAsUser(false);
      setSessionExpired(false);
      queryClient.clear();
      queryClient.setQueryData(["auth", "me"], null);
    }
  }, [queryClient, setPreviewAsUser]);

  const updatePreferences = useCallback(
    async (prefs: PreferencesIn) => {
      const who = await v1.updatePreferences(prefs);
      queryClient.setQueryData(["auth", "me"], who);
      rememberLocale(who.language);
      return who;
    },
    [queryClient],
  );

  const setLocale = useCallback(
    async (locale: Locale) => {
      rememberLocale(locale);
      if (user) {
        await updatePreferences({ language: locale as Language });
      } else {
        setAnonLocale(locale);
      }
      // the countries of the answers already here are in the language they were asked in (UX-354)
      void queryClient.invalidateQueries();
    },
    [user, updatePreferences, queryClient],
  );

  const value = useMemo<AuthValue>(() => {
    const permissions = new Set(user?.permissions ?? []);
    const isSuperAdmin = permissions.has("admin");
    const locale: Locale = user && isLocale(user.language) ? user.language : anonLocale;
    const timeZone = user && isValidTimeZone(user.timezone) ? user.timezone : detectTimeZone();
    // how the reader wants PrediGol shown (decision 8): set before anything below is drawn, as the language is
    setDisplay(user?.display);
    // «solo fútbol» or a pause (PM-14-07): no price is written while it runs
    setPricesOff(user?.wellbeing?.active === true);
    return {
      status,
      user,
      error,
      sessionExpired,
      can: (p) => permissions.has(p),
      isSuperAdmin,
      previewAsUser: isSuperAdmin && previewAsUser,
      setPreviewAsUser,
      showAdmin: isSuperAdmin && !previewAsUser,
      shadowPreview:
        isSuperAdmin && !previewAsUser && permissions.has("admin.shadow_preview") && shadowOn,
      setShadowPreview,
      locale,
      timeZone,
      signIn,
      completeStep,
      signOut,
      updatePreferences,
      setLocale,
      retry: () => void me.refetch(),
    };
  }, [
    status,
    user,
    error,
    sessionExpired,
    previewAsUser,
    setPreviewAsUser,
    shadowOn,
    setShadowPreview,
    anonLocale,
    signIn,
    completeStep,
    signOut,
    updatePreferences,
    setLocale,
    me,
  ]);

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth(): AuthValue {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error("useAuth outside AuthProvider");
  return ctx;
}

/**
 * Whether the profiles of clubs, national teams and players are open (FBI_PROFILES, UX-154 to UX-157). Safe outside the
 * provider (a component drawn alone in a test): no session, no profiles.
 */
export function useProfilesOpen(): boolean {
  return useContext(AuthContext)?.user?.profiles === true;
}

/**
 * The switches of plan EA (advanced statistics, probabilities by market, Mi parlay's markets, players' markets) and whether the
 * reader is the owner, safe outside the provider (a component drawn alone in a test): no session, everything off.
 */
export function useStatsSwitches(): {
  stats: boolean;
  probs: boolean;
  parlayMarkets: boolean;
  playerMarkets: boolean;
  owner: boolean;
} {
  const ctx = useContext(AuthContext);
  const u = ctx?.user;
  return {
    stats: u?.stats_v2 === true,
    probs: u?.market_probs === true,
    parlayMarkets: u?.parlay_markets_v2 === true,
    playerMarkets: u?.player_markets === true,
    owner: ctx?.showAdmin === true,
  };
}

/**
 * Whether C-16 «Disponibilidad» is on (plan PM, PM-14-01; FBI_AVAILABILITY): the states «información no disponible» and the
 * owner's console of the matrix are drawn only then. Safe outside the provider (a component drawn alone in a test): off.
 */
export function useAvailabilityOn(): boolean {
  return useContext(AuthContext)?.user?.availability === true;
}

/**
 * Whether the download of the published picks is on (plan PM, PM-14-08; FBI_TRANSPARENCY_EXPORT). Safe outside the provider: off.
 */
export function useTransparencyExportOn(): boolean {
  return useContext(AuthContext)?.user?.transparency_export === true;
}

/**
 * What a module does with the availability matrix (plan PM, PM-14-04; FBI_MATRIX_ODDS, _PICKS, _NEWS, _PARLAY): `off` decides as it
 * always did, `show` reads C-16 and only says what it says, `on` lets it replace the module's own check. It is `off` while C-16 is off
 * (the API says so), while the API says nothing and outside the provider.
 */
export function useMatrixMode(module: MatrixModule): MatrixMode {
  const u = useContext(AuthContext)?.user;
  if (u?.availability !== true) return "off";
  return u.matrix_modules?.[module] ?? "off";
}

/**
 * What the reader chose about seeing prices (plan PM, PM-14-07; FBI_WELLBEING): `active` while «solo fútbol» or a pause runs. Safe
 * outside the provider (a component drawn alone in a test): nothing chosen, nothing hidden.
 */
export function useWellbeing(): {
  available: boolean;
  active: boolean;
  footballOnly: boolean;
  pausedUntil: string | null;
  canLift: boolean;
} {
  const w = useContext(AuthContext)?.user?.wellbeing;
  return {
    available: w?.available === true,
    active: w?.active === true,
    footballOnly: w?.football_only === true,
    pausedUntil: w?.paused_until ?? null,
    canLift: w?.pause_can_be_lifted === true,
  };
}

/** True while this reader sees no price, pick or parlay: every component that draws one asks this and draws nothing. */
export function useNoPrices(): boolean {
  return useContext(AuthContext)?.user?.wellbeing?.active === true;
}
/** Whether the owner's console of the provider's requests is on (plan PM, PM-04-05; FBI_USAGE_CONSOLE). Off outside the provider. */
export function useUsageConsoleOn(): boolean {
  return useContext(AuthContext)?.user?.usage_console === true;
}

/**
 * The Match Center's new pieces of plan PM, block 10, each behind its own switch (off by default and outside the provider):
 * the shot funnel and its two zones (PM-10-01; FBI_MATCH_SHOT_FUNNEL), the data layers of the line-up pitch (PM-10-04;
 * FBI_LINEUP_LAYERS), the Match Center adapted to the coverage levels of C-16 (PM-14-02; FBI_MATCH_COVERAGE, which needs
 * FBI_AVAILABILITY to read C-16), the result forecast in 100 icons with «Mito o dato» (PM-10-07, lámina I09; FBI_PROB_ICONS) and the
 * statistics of each half (PM-10-03; FBI_MATCH_HALVES). FBI_MATCH_BALANCE (PM-10-02) draws nothing since UX-505: its figures were the
 * ones of «Estadísticas del partido» a second time.
 */
export function useMatchVizSwitches(): {
  shotFunnel: boolean;
  lineupLayers: boolean;
  coverage: boolean;
  probIcons: boolean;
  halves: boolean;
} {
  const u = useContext(AuthContext)?.user;
  return {
    shotFunnel: u?.match_shot_funnel === true,
    lineupLayers: u?.lineup_layers === true,
    coverage: u?.match_coverage === true,
    probIcons: u?.prob_icons === true,
    halves: u?.match_halves === true,
  };
}

/**
 * The readers' pages of plan PM, wave 4 (PM-09-04, PM-09-05, PM-08-06, PM-09-03), each behind its switch: off outside the provider
 * and while the API says nothing.
 */
export function usePmReaderSwitches(): {
  shareCard: boolean;
  competitionPage: boolean;
  competitionTables: boolean;
  directory: boolean;
  playerExtras: boolean;
  whatIf: boolean;
  refereeBlock: boolean;
  scheduleDifficulty: boolean;
  expectedTable: boolean;
  calendarFeed: boolean;
  starters: boolean;
} {
  const u = useContext(AuthContext)?.user;
  return {
    shareCard: u?.share_card === true,
    competitionPage: u?.competition_page === true,
    competitionTables: u?.competition_tables === true,
    directory: u?.competition_directory === true,
    playerExtras: u?.player_profile_extras === true,
    whatIf: u?.what_if === true,
    refereeBlock: u?.referee_block === true,
    scheduleDifficulty: u?.schedule_difficulty === true,
    expectedTable: u?.expected_table === true,
    calendarFeed: u?.calendar_feed === true,
    starters: u?.starters === true,
  };
}

/**
 * The switches of the plan de correcciones UX (23-nov-2026), all born off: Mercados como casa de apuestas, «Lo más interesante de hoy»,
 * «Mis casas», unidades y armador por tendencias. Safe outside the provider (a component drawn alone in a test): everything off.
 * «Inicio único» (`home_unified`) is not one any more: since UX-506 there is only one Inicio.
 */
export function useUxFixSwitches(): {
  marketsV3: boolean;
  dayHighlights: boolean;
  myBooks: boolean;
  stakes: boolean;
  trendBuilder: boolean;
  playersHub: boolean;
  exchanges: boolean;
} {
  const u = useContext(AuthContext)?.user;
  return {
    marketsV3: u?.markets_v3 === true,
    dayHighlights: u?.day_highlights === true,
    myBooks: u?.my_books === true,
    stakes: u?.stakes === true,
    trendBuilder: u?.trend_builder === true,
    playersHub: u?.players_hub === true,
    exchanges: u?.exchanges === true,
  };
}

/** The `preview` value for product queries: "shadow" only while a SUPER_ADMIN has the shadow preview on. */
export function usePreviewParam(): "shadow" | undefined {
  return useAuth().shadowPreview ? "shadow" : undefined;
}

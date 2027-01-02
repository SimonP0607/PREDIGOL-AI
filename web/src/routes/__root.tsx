import { DEFAULT_DISPLAY, displayKey } from "@/lib/display";
import { QueryClient, QueryClientProvider, useIsFetching } from "@tanstack/react-query";
import {
  Outlet,
  createRootRouteWithContext,
  useNavigate,
  useRouter,
  useRouterState,
  HeadContent,
  Scripts,
} from "@tanstack/react-router";
import { Fragment, Suspense, useEffect, useState, type ReactNode } from "react";
import { RefreshCw, ShieldAlert, WifiOff } from "lucide-react";

import appCss from "../styles.css?url";
import { startObservability } from "../lib/observability";
import { startVitals } from "@/lib/perf/vitals";
import { AuthProvider, useAuth } from "@/lib/auth/AuthProvider";
import { I18nProvider, t, translate, useI18n } from "@/lib/i18n";
import type { Locale } from "@/lib/i18n/catalogs";
import { useLoadedLocale } from "@/lib/i18n/languages";
import { bringAhead, lazily, onDemand } from "@/lib/onDemand";
import { onFirstTab } from "@/lib/onTab";
import { requestLocale } from "@/lib/i18n/requestLocale";
import { Opening, Splash } from "@/components/layout/Splash";
import { RootError } from "@/components/system/PageError";
import { TitleTap } from "@/components/system/TitleTap";
import { setTimeZone } from "@/lib/time";
import { UserShell } from "@/components/layout/UserShell";
import { PublicShell } from "@/components/layout/PublicShell";
import { BrandMark } from "@/components/brand/Brand";
import { Button, buttonVariants } from "@/components/ui/button";
import { cn } from "@/lib/utils";
import {
  applyUpdate,
  captureInstallPrompt,
  isStandalone,
  markInstalledOnce,
  registerServiceWorker,
  UPDATE_EVENT,
} from "@/lib/pwa";
import { FIRST_FILES_AGAIN } from "@/lib/firstFiles";
import { STALE_EVENT } from "@/lib/staleModule";
import { isLegalPath } from "@/product/legal/links";
import { isAccountPath } from "@/product/auth/accountPaths";
import { isInvitePath } from "@/product/pools/paths";
import {
  frameOf,
  inConsole,
  usePageOnScreen,
  welcomeOwed,
  type Reader,
} from "@/components/layout/gate";
import { noteLocation, noteNoticeLanding, screenOf, startSession, track } from "@/lib/track";
import { dropNoticeMark, eventCategory } from "@/lib/push";
import { anyPage } from "@/lib/share/preview";
import { GuideProvider } from "@/product/guides/GuideProvider";
import { ReportProblemProvider } from "@/product/support/ReportProblem";

function NotFoundComponent() {
  return (
    <div className="flex min-h-[60vh] items-center justify-center px-4">
      <div className="max-w-md text-center">
        <h1 className="font-display text-6xl font-bold text-foreground">404</h1>
        <h2 className="mt-4 text-xl font-semibold text-foreground">{t("errors.pageNotFound")}</h2>
        <p className="mt-2 text-sm text-muted-foreground">{t("errors.pageNotFoundBody")}</p>
        <a href="/home" className={cn(buttonVariants({ variant: "primary" }), "mt-6")}>
          {t("auth.goHome")}
        </a>
      </div>
    </div>
  );
}

/** The page's title and description in a language: the head the server writes, and the one the browser keeps. */
function headText(locale: Locale): { title: string; description: string } {
  return {
    title: translate("common.meta.title", undefined, locale),
    description: translate("common.meta.description", undefined, locale),
  };
}

export const Route = createRootRouteWithContext<{ queryClient: QueryClient }>()({
  // The language the page is served in (plan UX, A1, F08): the server's from Accept-Language, then the reader's.
  loader: () => ({ locale: requestLocale() }),
  head: ({ loaderData }) => {
    const { title, description } = headText(loaderData?.locale ?? "es");
    return {
      meta: [
        { charSet: "utf-8" },
        { name: "viewport", content: "width=device-width, initial-scale=1, viewport-fit=cover" },
        { name: "theme-color", content: "#0d1512" },
        { title },
        { name: "description", content: description },
        { property: "og:title", content: title },
        { property: "og:type", content: "website" },
        // what a chat draws under a link; a match and a «polla» bring their own, which take the place of these (UX-632)
        ...anyPage(),
        // No page is indexed (plan PM, PM-14-10; DM-12 «mantener cerrado»): public/robots.txt lets search engines read this
        // line instead of blocking the pages, keeps /api/ out and AI crawlers out but for /llms.txt (crawlPolicy.test.ts).
        { name: "robots", content: "noindex, nofollow" },
        // Installed on a phone's home screen (PWA): full screen, its own name and status bar.
        { name: "mobile-web-app-capable", content: "yes" },
        { name: "apple-mobile-web-app-capable", content: "yes" },
        { name: "apple-mobile-web-app-title", content: "PrediGol" },
        { name: "apple-mobile-web-app-status-bar-style", content: "black-translucent" },
      ],
      links: [
        { rel: "stylesheet", href: appCss },
        { rel: "manifest", href: "/manifest.webmanifest" },
        { rel: "icon", href: "/favicon.ico", sizes: "any" },
        { rel: "apple-touch-icon", href: "/apple-touch-icon.png" },
        // The fonts are served from PrediGol, inside styles.css (plan UX, A4): no request to Google.
      ],
    };
  },
  shellComponent: RootShell,
  component: RootComponent,
  notFoundComponent: NotFoundComponent,
  errorComponent: RootError,
});

function RootShell({ children }: { children: ReactNode }) {
  const data = Route.useLoaderData();
  const nonce = useRouter().options.ssr?.nonce;
  // The server's language (Accept-Language); the browser sets the reader's once it runs (Localized), so the two
  // may differ at hydration on purpose.
  return (
    <html lang={data.locale} suppressHydrationWarning>
      <head>
        <HeadContent />
        {/* Written here and not in `head`: the framework would add it a second time in the browser, which never shows a script's
            number to the page (SEG-022). After the style sheet, which it looks at. */}
        <script
          nonce={nonce}
          suppressHydrationWarning
          dangerouslySetInnerHTML={{ __html: FIRST_FILES_AGAIN }}
        />
      </head>
      <body>
        {children}
        <Scripts />
      </body>
    </html>
  );
}

function RootComponent() {
  const { queryClient } = Route.useRouteContext();
  // Everything below depends on the browser: the session cookie, the reader's language
  // and time zone. Rendering it only after mount keeps the server's HTML (the splash)
  // and the client's first render identical.
  const [mounted, setMounted] = useState(false);
  useEffect(() => setMounted(true), []);
  useEffect(() => {
    captureInstallPrompt();
    void registerServiceWorker();
    void startObservability();
    return startVitals(); // a small sample of visits: how fast it loaded (closing plan 5.3)
  }, []);
  // who goes through the page with the Tab key always sees where they are (UX-497)
  useEffect(
    () =>
      onFirstTab(
        () =>
          void import("@/lib/focusClear").then(
            (m) => m.watchFocus(),
            () => undefined,
          ),
      ),
    [],
  );
  const signIn = useAtSignIn();
  if (!mounted) return <Splash signIn={signIn} />;
  return (
    <QueryClientProvider client={queryClient}>
      <AuthProvider>
        <Localized>
          <GuideProvider>
            <ReportProblemProvider>
              <Gate />
            </ReportProblemProvider>
          </GuideProvider>
          <UpdateToast />
          <TitleTap />
        </Localized>
      </AuthProvider>
    </QueryClientProvider>
  );
}

/**
 * A new version of the app is installed and waiting: the reader decides when to switch (public/sw.js). On a phone or
 * a tablet it floats above the tab bar and the parlay button (plan UX, A1, defect F33: it covered the tab bar); on a
 * desk, bottom left, clear of the parlay button. Its buttons are 44 px tall under a finger.
 */
function UpdateToast() {
  const [worker, setWorker] = useState<{ postMessage: (m: unknown) => void } | null>(null);
  // a page that asks for a script the server no longer has, and a reload by itself did not mend it (closing plan 5.3)
  const [stale, setStale] = useState(false);
  useEffect(() => {
    function onReady(event: Event) {
      setWorker((event as CustomEvent<{ postMessage: (m: unknown) => void }>).detail);
    }
    const onStale = () => setStale(true);
    window.addEventListener(UPDATE_EVENT, onReady);
    window.addEventListener(STALE_EVENT, onStale);
    return () => {
      window.removeEventListener(UPDATE_EVENT, onReady);
      window.removeEventListener(STALE_EVENT, onStale);
    };
  }, []);
  if (!worker && !stale) return null;
  return (
    <div
      role="status"
      data-testid="update-toast"
      className="fixed inset-x-4 bottom-[calc(8.5rem+env(safe-area-inset-bottom))] z-50 mx-auto flex max-w-md flex-wrap items-center gap-x-3 gap-y-2 rounded-lg border border-primary/40 bg-card px-4 py-3 text-sm shadow-xl short:bottom-[calc(7rem+env(safe-area-inset-bottom))] lg:inset-x-auto lg:bottom-4 lg:left-4"
    >
      {/* on a phone the two buttons take a line of their own: beside them the sentence was a column of four (UX-471) */}
      <span className="min-w-48 flex-1">{stale ? t("errors.stale") : t("common.updateReady")}</span>
      <span className="ml-auto flex shrink-0 gap-2">
        <button
          type="button"
          onClick={() => {
            setWorker(null);
            setStale(false);
          }}
          data-testid="update-later"
          className={buttonVariants({ variant: "text", size: "xs" })}
        >
          {t("common.updateLater")}
        </button>
        <button
          type="button"
          onClick={() => (stale || !worker ? window.location.reload() : applyUpdate(worker))}
          data-testid="update-now"
          className={buttonVariants({ variant: "primary", size: "xs" })}
        >
          <RefreshCw aria-hidden className="h-3.5 w-3.5" />
          {t("common.updateNow")}
        </button>
      </span>
    </div>
  );
}

/** The page asked for is the sign-in: while the app comes, its own frame (UX-619). */
function useAtSignIn(): boolean {
  return useRouterState({ select: (s) => /^\/login\/?$/.test(s.location.pathname) });
}

function Localized({ children }: { children: ReactNode }) {
  const auth = useAuth();
  const signIn = useAtSignIn();
  setTimeZone(auth.timeZone);
  const router = useRouter();
  const locale = useLoadedLocale(auth.locale);
  useEffect(() => {
    if (!locale) return;
    // The page speaks the reader's language from here on (plan UX, A1, F08): lang at once, and the heads again -
    // the root loader now reads the reader's language (remembered by the auth layer), so every title follows it.
    document.documentElement.lang = locale;
    void router.invalidate();
  }, [locale, router]);
  if (!locale) return <Splash signIn={signIn} />;
  return <I18nProvider locale={locale}>{children}</I18nProvider>;
}

function ConnectionProblem({ onRetry }: { onRetry: () => void }) {
  // asked for again by itself while it is on the screen (askAgainWhenAway, UX-362); the button is for who does not want to wait
  const asking = useIsFetching({ queryKey: ["auth", "me"] }) > 0;
  return (
    <div
      data-testid="connection-problem"
      className="flex min-h-screen flex-col items-center justify-center gap-4 bg-background px-6 text-center"
    >
      <BrandMark size={64} />
      <WifiOff aria-hidden className="h-5 w-5 text-warning" />
      <p className="max-w-sm text-sm text-muted-foreground">{t("errors.unreachable")}</p>
      <Button onClick={onRetry} loading={asking}>
        {t("common.retry")}
      </Button>
    </div>
  );
}

function Forbidden() {
  const auth = useAuth();
  return (
    <div
      className="flex min-h-[60vh] flex-col items-center justify-center gap-3 px-6 text-center"
      data-testid="forbidden"
    >
      <ShieldAlert aria-hidden className="h-8 w-8 text-warning" />
      <h1 className="font-display text-xl font-semibold">{t("auth.forbiddenTitle")}</h1>
      <p className="max-w-sm text-sm text-muted-foreground">
        {auth.previewAsUser ? t("nav.previewing") : t("auth.forbiddenBody")}
      </p>
      <div className="flex gap-2">
        <a href="/home" className={buttonVariants({ variant: "secondary", size: "sm" })}>
          {t("auth.goHome")}
        </a>
        {auth.previewAsUser ? (
          <button
            type="button"
            onClick={() => auth.setPreviewAsUser(false)}
            className={buttonVariants({ variant: "primary", size: "sm" })}
          >
            {t("nav.exitPreview")}
          </button>
        ) : null}
      </div>
    </div>
  );
}

// The page of a reader who sees no prices is rare: its own fragment, not the start-up (bundle budget).
const WellbeingPage = lazily(() =>
  import("@/product/wellbeing/WellbeingPage").then((m) => ({ default: m.WellbeingPage })),
);

// What most visits never show comes when it is its turn (UX-367): the console's frame, with its menu and its words, and what stands in
// the way of a page once in a while - a step owed at sign-in, the consents, an account without a membership.
const AdminShell = onDemand(
  () => import("@/components/layout/AdminShell").then((m) => m.AdminShell),
  <Opening />,
);
const SecurityStep = onDemand(
  () => import("@/product/auth/SecurityStep").then((m) => m.SecurityStep),
  <Opening />,
);
const ConsentGate = onDemand(
  () => import("@/product/legal/ConsentGate").then((m) => m.ConsentGate),
  <Opening />,
);
const LimitedAccess = onDemand(
  () => import("@/product/membership/LimitedAccess").then((m) => m.LimitedAccess),
  null,
);

// a visit that begins in the console brings its frame at once, not after the session has answered
if (typeof window !== "undefined" && inConsole(window.location.pathname)) bringAhead(AdminShell);

/**
 * Who sees what. The server decides access for every request; this decides only where
 * the reader is sent and which shell frames the page. The decisions themselves are in gate.ts, tested without a page.
 */
function Gate() {
  const auth = useAuth();
  // the language drawn, which is the reader's once its words are in (UX-360)
  const { locale } = useI18n();
  const navigate = useNavigate();
  const { history } = useRouter();
  const location = useRouterState({ select: (s) => s.location });
  // Where the reader is going: what sends them elsewhere. What frames a page is the page on screen (`shown`), which is still the one
  // before it while the page asked for is on its way (UX-396).
  const path = location.pathname;
  // whole, with the place it names (a match's tab): it is where they come back to after signing in or after the welcome (UX-604)
  const asked = `${path}${location.searchStr ?? ""}${location.hash ? `#${location.hash}` : ""}`;
  const shown = usePageOnScreen();
  const onLogin = path === "/login";
  // The legal texts are public (plan UX, A4): anyone reads the terms before having an account.
  const onLegal = isLegalPath(path);
  // Activating an invitation, recovering a password, unlocking (plan UX, A7), leaving the weekly summary (B8): public,
  // whatever the session.
  const onAccount = isAccountPath(path);
  // The link of a «polla» (UX-563): what it is, for anyone who gets it.
  const onInvite = isInvitePath(path);
  const due = auth.user?.consents_due ?? [];
  const member = auth.user?.membership;
  const reader: Reader = {
    status: auth.status,
    consentsDue: due.length > 0,
    welcomeDue: Boolean(auth.user?.welcome_due),
    limited: Boolean(member?.limited),
    noPrices: auth.user?.wellbeing?.active === true,
    console: auth.showAdmin,
  };
  // The account's welcome (plan UX, A13): once, after the consents - its own page, whatever the address asked for.
  const owed = welcomeOwed(reader, path);
  // Plan UX, A6: where the reader comes from (match_opened's origin) and the session's start, once per tab.
  useEffect(() => noteLocation(path), [path]);
  // «Reducir animaciones» (decision 8): the reader's setting does what the device's does (styles.css, data-motion)
  const reduceMotion = auth.user?.display?.reduce_motion === true;
  useEffect(() => {
    const el = document.documentElement;
    if (reduceMotion) el.setAttribute("data-motion", "reduce");
    else el.removeAttribute("data-motion");
  }, [reduceMotion]);
  const measured = auth.status === "signed-in" && due.length === 0;
  // Closing plan 3.3: the kind of screen (a group of a closed list: never the address, a search or an id), once per change.
  useEffect(() => {
    if (measured) track("screen_viewed", { screen: screenOf(path) });
  }, [measured, path]);
  useEffect(() => {
    if (!measured) return;
    startSession(auth.locale);
    // Plan UX, A15 (section 35): the first opening of the installed app on this device - the rule that also counts
    // an iPhone, which never fires appinstalled.
    if (isStandalone() && markInstalledOnce()) track("pwa_installed");
  }, [measured, auth.locale]);
  // Plan UX, B7: a notice tapped on the device opened this page (public/sw.js marks it ?notice=<category>) - counted
  // once the reader is in (after signing in, if the session had ended), and then the mark leaves the address.
  useEffect(() => {
    if (!measured) return;
    const params = new URLSearchParams(location.searchStr ?? "");
    if (!params.has("notice")) return;
    const category = eventCategory(params.get("notice"));
    if (category) {
      track("notification_opened", { category });
      noteNoticeLanding();
    }
    dropNoticeMark(history);
  }, [measured, location.searchStr, history]);

  useEffect(() => {
    if (auth.status === "anonymous" && !onLogin && !onLegal && !onAccount && !onInvite) {
      void navigate({
        to: "/login",
        search: { next: asked, expired: auth.sessionExpired ? "1" : undefined } as never,
        replace: true,
      });
    } else if (auth.status === "signed-in" && onLogin) {
      const params = new URLSearchParams(location.searchStr ?? "");
      const next = params.get("next");
      const safe =
        next && next.startsWith("/") && !next.startsWith("//") && !next.startsWith("/login")
          ? next
          : "/home";
      void navigate({ to: safe as never, replace: true });
    }
  }, [
    auth.status,
    auth.sessionExpired,
    onLogin,
    onLegal,
    onAccount,
    onInvite,
    asked,
    location.searchStr,
    navigate,
  ]);

  // The welcome is owed: to /welcome, keeping where the reader was going (a link they opened) for after it.
  useEffect(() => {
    if (!owed) return;
    void navigate({
      to: "/welcome",
      search: (path === "/home" || path === "/" ? {} : { next: asked }) as never,
      replace: true,
    });
  }, [owed, asked, path, navigate]);

  const frame = frameOf(reader, shown);
  // The bars drawn while the app came have done their part (UX-616): what waits from here on is inside the real ones, or is another page's
  const opened = frame !== "splash";
  useEffect(() => {
    if (opened) document.documentElement.removeAttribute("data-frame");
  }, [opened]);
  if (frame === "splash") return <Opening signIn={onLogin} />;
  if (frame === "problem") return <ConnectionProblem onRetry={auth.retry} />;
  if (frame === "bare") return <Outlet />;
  if (frame === "step") return <SecurityStep />;
  if (frame === "public") {
    return (
      <PublicShell key={locale}>
        <Outlet />
      </PublicShell>
    );
  }

  // A remount on a language or time-zone change re-renders every formatted string.
  // the pages are drawn again when the language, the zone or the way of writing prices and hours changes (decision 8)
  const key = `${locale}|${auth.timeZone}|${displayKey(auth.user?.display ? { ...DEFAULT_DISPLAY, ...auth.user.display } : DEFAULT_DISPLAY, auth.user?.wellbeing?.active === true)}`;
  if (frame === "consents") return <ConsentGate key={key} due={due} />;
  if (frame === "welcome") return <Outlet key={key} />;
  if (frame === "limited" && member) {
    return (
      <Fragment key={key}>
        <UserShell membershipNotice={false}>
          <LimitedAccess membership={member} />
        </UserShell>
      </Fragment>
    );
  }
  if (frame === "noPrices") {
    return (
      <Fragment key={key}>
        <UserShell>
          <Suspense fallback={null}>
            <WellbeingPage />
          </Suspense>
        </UserShell>
      </Fragment>
    );
  }
  if (frame === "console" || frame === "forbidden") {
    return (
      <Fragment key={key}>
        {frame === "console" ? (
          <AdminShell>
            <Outlet />
          </AdminShell>
        ) : (
          <UserShell>
            <Forbidden />
          </UserShell>
        )}
      </Fragment>
    );
  }
  return (
    <Fragment key={key}>
      <UserShell>
        <Outlet />
      </UserShell>
    </Fragment>
  );
}

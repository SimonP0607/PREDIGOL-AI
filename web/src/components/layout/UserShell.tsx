/**
 * The product, for every signed-in account: five destinations and nothing technical (plan UX, A15, section 36) -
 * Inicio, Partidos, Picks, Mis picks and «Más». Desktop (1024 px and up): a top bar with the same five, «Más» a menu.
 * Phone and tablet: a compact top bar and a bottom tab bar of five cells whose labels are 12 px and whole at 320 px;
 * «Más» comes up from the bottom. The parlay slip (a floating button and its panel) follows the user across every page,
 * and so does the monthly survey's card when a useful moment brings it (plan UX, B6).
 */
import { useEffect, useRef, useState, type ReactNode } from "react";
import { Link, useRouterState } from "@tanstack/react-router";
import { FlaskConical } from "lucide-react";
import { cn } from "@/lib/utils";
import { t, useI18n } from "@/lib/i18n";
import { useAuth } from "@/lib/auth/AuthProvider";
import { BrandLogo } from "@/components/brand/Brand";
import { StatusBarSpace } from "@/components/layout/StatusBarSpace";
import { DataSourcesProvider } from "@/components/system/DataSources";
import { Disclaimer } from "@/components/system/Disclaimer";
import { Toaster } from "@/components/ui/sonner";
import { SlipProvider } from "@/product/records/slip";
import { SlipButton } from "@/product/records/SlipButton";
import { SlipSheet } from "@/product/records/SlipSheet";
import { AnnouncementBanner } from "@/product/announcements/AnnouncementBanner";
import { MembershipBanner } from "@/product/membership/MembershipBanner";
import { FeedbackProvider } from "@/product/feedback/FeedbackProvider";
import { PushProvider } from "@/product/push/PushProvider";
import { useMediaQuery } from "@/lib/useMediaQuery";
import { BottomBar, TopNav } from "./Bars";
import { InboxBell } from "@/product/push/InboxBell";
import { AccountMenu, PreviewBanner } from "./HeaderControls";
import { SearchButton } from "@/components/system/search/SearchButton";
import { MoreSheet, useAccountLine } from "./MoreSheet";
import { UPDATES_PATH } from "./nav";
import { useMoreItems } from "./useMoreItems";
import { useNavFlags } from "./useNavFlags";
import { privateItems } from "./nav";
import { useUpdatesUnread } from "./useUpdatesUnread";

function ShadowPreviewStrip() {
  const auth = useAuth();
  if (!auth.shadowPreview) return null;
  return (
    <div
      data-testid="shadow-strip"
      className="flex items-center justify-center gap-2 border-b border-info/30 bg-info-soft px-4 py-1.5 text-center text-xs font-medium text-info"
    >
      <FlaskConical aria-hidden className="h-3.5 w-3.5" />
      {t("common.source.shadowPreview")}
      <button
        type="button"
        onClick={() => auth.setShadowPreview(false)}
        className="tap relative rounded border border-info/40 px-2 py-0.5 hover:bg-info/10"
      >
        {t("common.close")}
      </button>
    </div>
  );
}

/** To the page itself: what follows with the Tab key is its first control. */
function toContent() {
  const main = document.querySelector("main");
  if (!main) return;
  main.tabIndex = -1;
  main.focus();
  main.addEventListener("blur", () => main.removeAttribute("tabindex"), { once: true });
}

export function UserShell({
  children,
  membershipNotice = true,
}: {
  children: ReactNode;
  /** The membership's notice over the page. Not over the limited account's own page, whose gold card says the same (UX-484). */
  membershipNotice?: boolean;
}) {
  const auth = useAuth();
  const { locale } = useI18n();
  const pathname = useRouterState({ select: (s) => s.location.pathname });
  // A phone shows one notice at a time: three stacked "added to your parlay" cover the top of the screen.
  const phone = useMediaQuery("(max-width: 639px)");
  const items = useMoreItems();
  const flags = useNavFlags();
  const owner = privateItems(auth.showAdmin, flags);
  const account = useAccountLine();
  const wide = flags.v2 && flags.news;
  // Novedades holds an entry this reader has not seen (plan UX, B6): a dot on «Más» and on its row
  const unread = useUpdatesUnread();
  const [more, setMore] = useState(false);
  // «Más» is mounted the first time it is opened: no page load pays for a sheet nobody asked for.
  const [moreUsed, setMoreUsed] = useState(false);
  const moreButton = useRef<HTMLButtonElement>(null);
  // Any move closes «Más» (a row of it, a link behind it, the back button).
  useEffect(() => setMore(false), [pathname]);
  return (
    <DataSourcesProvider>
      <SlipProvider>
        <FeedbackProvider>
          <PushProvider>
            <div className="min-h-screen bg-background">
              {/* Who goes with the keyboard need not pass the whole bar on every page (WCAG 2.2, 2.4.1; UX-500): it waits above the
                  screen, whole, and comes down when it has the focus. A button, not a link to «#…»: a match writes its tab there. */}
              <button
                type="button"
                data-testid="skip-to-content"
                onClick={toContent}
                className="fixed -top-24 left-4 z-50 min-h-11 rounded-full bg-primary px-4 text-sm font-semibold text-primary-foreground focus-visible:top-[calc(0.5rem+env(safe-area-inset-top))] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-foreground"
              >
                {t("common.skipToContent")}
              </button>
              {/* The page starts below the installed app's status bar: the notices above the bar too (UX-093). */}
              <StatusBarSpace />
              <PreviewBanner />
              <ShadowPreviewStrip />
              {/* Sideways on a phone the bar scrolls away with the page: 56 px of a 390 px screen is too much. */}
              <header className="sticky top-[env(safe-area-inset-top)] z-30 border-b border-foreground/[0.06] bg-background-deep/90 backdrop-blur-lg short:static">
                <div
                  className={cn(
                    "px-safe mx-auto flex h-[var(--app-bar-h)] max-w-6xl items-center gap-3 sm:gap-4 lg:gap-5",
                    // the unified plan's desk bar (D-02): Cuotas joins it from 1600 px, where the bar takes more room
                    wide && "min-[1600px]:max-w-7xl",
                  )}
                >
                  {/* min-w-0: on a 320 px phone the brand gives way to the controls instead of pushing them off; under it - a
                  phone set to large letters is a narrower page - the crest stays and the word is only heard (UX-482). With
                  the unified plan's bar the tagline leaves the desk (maquetas): the pills need the room. */}
                  <Link
                    to="/home"
                    className={cn(
                      "tap-y relative min-w-0 max-[319px]:[&_[data-brand-word]]:sr-only",
                      wide && "lg:[&_[data-brand-tagline]]:hidden",
                    )}
                  >
                    <BrandLogo size={34} tagline={t("common.tagline")} />
                  </Link>
                  <TopNav
                    pathname={pathname}
                    items={items}
                    flags={flags}
                    owner={owner}
                    unread={unread ? [UPDATES_PATH] : []}
                    language={{ locale, onChange: (next) => void auth.setLocale(next) }}
                    account={account}
                  />
                  {/* The language left the bar (plan maestro UX/UI 2026, wave 3): it is in «Más» and in Perfil. The
                  bell of Avisos takes this place when the inbox exists; nothing is drawn while it does not. */}
                  <div className="ml-auto flex items-center gap-2">
                    {/* the readers' search (UX-153; FBI_SEARCH): the magnifier, «/» and Ctrl/⌘ K */}
                    {auth.user?.search === true ? <SearchButton news={flags.news} /> : null}
                    <InboxBell />
                    <AccountMenu />
                  </div>
                </div>
              </header>

              {/* The membership's notice (plan UX, A8): in the page's flow, never over the tab bar. */}
              <AnnouncementBanner />
              {membershipNotice ? <MembershipBanner /> : null}
              <main className="px-safe mx-auto w-full max-w-6xl pb-6 pt-5 focus:outline-none lg:pb-12">
                {children}
              </main>
              {/* The disclaimer (+18, no guarantee) on every screen; on a phone it also keeps the page's end clear of
              the tab bar and the parlay button. */}
              <footer className="px-safe mx-auto max-w-6xl pb-[calc(8rem+env(safe-area-inset-bottom))] text-center text-caption text-subtle-foreground short:pb-[calc(6rem+env(safe-area-inset-bottom))] lg:pb-8">
                <Disclaimer />
              </footer>

              <BottomBar
                pathname={pathname}
                flags={flags}
                moreUnread={unread}
                moreOpen={more}
                onMore={() => {
                  setMoreUsed(true);
                  setMore(true);
                }}
                moreRef={moreButton}
              />
              {moreUsed ? (
                <MoreSheet open={more} onOpenChange={setMore} returnFocus={moreButton} />
              ) : null}
              <SlipButton />
              <SlipSheet />
              <Toaster theme="dark" position="top-center" visibleToasts={phone ? 1 : 3} />
            </div>
          </PushProvider>
        </FeedbackProvider>
      </SlipProvider>
    </DataSourcesProvider>
  );
}

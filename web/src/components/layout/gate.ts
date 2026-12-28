/**
 * Who sees what, without a page: the decisions of the gate (`routes/__root.tsx`). The server decides access for every request; this
 * decides only where the reader is sent and which frame a page is drawn in.
 *
 * Two addresses, and for a moment they are not the same (UX-396). `location` is where the reader is GOING. The page ON SCREEN is the one
 * the router has ready: while the page asked for is on its way, it is still the one before it. A reader is sent somewhere by where they
 * are going; a page is framed by what is on screen. Framing with where the reader was going drew, for a moment, a page of the product
 * without its frame - on the way to the welcome, or to the sign-in once the session had ended - and that page asked for a parlay that was
 * not there («useSlip outside SlipProvider» in the console) and sent its requests without a session.
 */
import { useRouterState } from "@tanstack/react-router";
import { isPriceAddress } from "@/components/layout/nav";
import type { AuthStatus } from "@/lib/auth/AuthProvider";
import { isAccountPath } from "@/product/auth/accountPaths";
import { isLegalPath } from "@/product/legal/links";
import { isLimitedPath } from "@/product/membership/membership";
import { isInvitePath } from "@/product/pools/paths";

export const inConsole = (path: string): boolean => path === "/admin" || path.startsWith("/admin/");

/** What the gate needs of the router: its state, as far as this reads it. */
export interface Travel {
  status: "pending" | "idle";
  location: { pathname: string };
  matches: ReadonlyArray<{ pathname: string }>;
}

/**
 * The address of the page on screen. Once a move is over it is the address itself; during one, it is the page the router still holds -
 * the one before, until the one asked for is ready (the address changes first, the page after).
 */
export function pageOnScreen(s: Travel): string {
  const held = s.status === "pending" ? s.matches[s.matches.length - 1]?.pathname : undefined;
  return held === undefined ? s.location.pathname : held.replace(/\/+$/, "") || "/";
}

export function usePageOnScreen(): string {
  return useRouterState({ select: pageOnScreen });
}

/** What the gate knows of who is reading. */
export interface Reader {
  status: AuthStatus;
  /** Consents of the current texts are owed (plan UX, A4). */
  consentsDue: boolean;
  /** The account's welcome has not been seen (plan UX, A13). */
  welcomeDue: boolean;
  /** The membership has ended or is suspended (plan UX, A8). */
  limited: boolean;
  /** «Solo fútbol» or a pause (PM-14-07). */
  noPrices: boolean;
  /** The account may open the console. */
  console: boolean;
}

/** What an address is, to the gate. */
function placeOf(path: string) {
  return {
    login: path === "/login",
    console: inConsole(path),
    // The legal texts are public (plan UX, A4): anyone reads the terms before having an account.
    legal: isLegalPath(path),
    // Activating an invitation, recovering a password, unlocking (plan UX, A7), leaving the weekly summary (B8): public, whatever the
    // session.
    account: isAccountPath(path),
    // The account's welcome (plan UX, A13): once, after the consents - its own page, whatever the address asked for.
    welcome: path === "/welcome",
    // the link of a «polla» (UX-563): anyone reads what it is before having an account, or its membership
    invite: isInvitePath(path),
    // the profile and each of its sections, a screen each since decision 7 of the plan maestro UX/UI 2026
    profile: path === "/profile" || path.startsWith("/profile/"),
  };
}

/** The welcome stands between the reader and this address: every page but itself, the legal texts, the account's, the console and the profile. */
export function welcomeOwed(reader: Reader, path: string): boolean {
  const at = placeOf(path);
  return (
    reader.status === "signed-in" &&
    !reader.consentsDue &&
    reader.welcomeDue &&
    !at.welcome &&
    !at.legal &&
    !at.account &&
    !at.console &&
    !at.profile
  );
}

/**
 * What a page is drawn in. `bare`: the page alone, with its own frame (the account's pages, the sign-in). `welcome`: the same for the
 * welcome, drawn again when the language changes. `product`, `console` and `public`: the page inside that frame. The rest draw
 * something in the page's place: `splash` (nothing yet, or the reader is being sent elsewhere), `problem` (no connection), `step` (a
 * step owed at sign-in), `consents`, `limited` (an account without a membership), `noPrices` and `forbidden`.
 */
export type Frame =
  | "splash"
  | "problem"
  | "bare"
  | "step"
  | "public"
  | "consents"
  | "welcome"
  | "limited"
  | "noPrices"
  | "console"
  | "forbidden"
  | "product";

/** The frame of the page on screen (`usePageOnScreen`, never where the reader is going), for this reader. */
export function frameOf(reader: Reader, shown: string): Frame {
  const at = placeOf(shown);
  if (reader.status === "loading") return "splash";
  if (reader.status === "error") return "problem";
  // The account pages carry their own frame, signed in or not, with a step owed or not.
  if (at.account) return "bare";
  // The password was right but a step is owed (second factor, setting it up, a new password): that step, whatever the address; the
  // page the reader wanted shows once it is done.
  if (reader.status === "staged") return "step";
  if (reader.status === "anonymous")
    return at.legal || at.invite ? "public" : at.login ? "bare" : "splash";
  if (at.login) return "splash";
  // The current consents are owed (plan UX, A4; the server refuses the product with 403 consent_required): the boxes, whatever the
  // address - except the texts themselves and the profile, where the reader can still take a copy of their data or ask for its deletion
  // without accepting.
  if (reader.consentsDue && !at.legal && !at.profile) return "consents";
  // The welcome (plan UX, A13): its own frame, like the consents'; the page sends the reader on when nothing is owed.
  if (at.welcome) return "welcome";
  if (welcomeOwed(reader, shown)) return "splash";
  // The membership has ended or is suspended (plan UX, A8; the server refuses the product with 403 membership_expired /
  // membership_suspended): what a limited account can do, on every page but those it still opens - its profile, its saved picks, the
  // help and the legal texts.
  if (reader.limited && !at.console && !at.invite && !isLimitedPath(shown)) return "limited";
  // «Solo fútbol» or a pause (PM-14-07; FBI_WELLBEING): an address that IS a price, a pick or a parlay says so instead of drawing it.
  if (reader.noPrices && !at.console && isPriceAddress(shown)) return "noPrices";
  if (at.console) return reader.console ? "console" : "forbidden";
  return "product";
}

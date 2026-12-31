/**
 * Navigation. The product (USER) and the Admin Console (SUPER_ADMIN) are two separate
 * trees: the product never links into /admin, and hiding a link is presentation only -
 * the API refuses every admin route to a USER on its own.
 *
 * The product has five destinations (plan UX, A15, section 36): Inicio, Partidos, Picks, Mis picks and «Más» - on
 * the phone's bottom bar and in the desk's top bar alike. En vivo is a filter of Partidos and its board (/live) stays
 * at its address, under Partidos; Parlays, Cuotas, Transparencia, Ayuda, Perfil, Glosario and Novedades live in «Más».
 * No address changed. The console's menu is adminNav.ts, which a reader never downloads (UX-367).
 */
import {
  BarChart3,
  BookOpen,
  Bookmark,
  BrainCircuit,
  CalendarDays,
  Flame,
  House,
  Layers,
  LifeBuoy,
  ListOrdered,
  Medal,
  Megaphone,
  Target,
  TrendingUp,
  Trophy,
  Tv,
  UserRound,
  UserRoundSearch,
  Newspaper,
  Shield,
  type LucideIcon,
} from "lucide-react";

export interface NavItem {
  to: string;
  /** i18n key of the label. */
  label: string;
  icon: LucideIcon;
  exact?: boolean;
  /** Other addresses this destination holds (Partidos holds the live board, /live; Equipos, a player's page). */
  also?: readonly string[];
}

/** A destination of the desk's bar: a 40 px pill, 44 px to the finger of a touch laptop. */
export const NAV_PILL =
  "tap-y motion-press relative inline-flex h-10 shrink-0 cursor-pointer items-center gap-1.5 rounded-full px-3.5 text-sm font-semibold focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-primary xl:px-2.5";

/**
 * The way back at the top of a page («Noche de partido», the system's sheet 5): it says where it goes («Partidos», never
 * «Atrás»), 44 px tall, with a chevron (h-5 w-5) before the word.
 */
export const BACK_LINK =
  "tap-y motion-press relative inline-flex min-h-11 items-center gap-0.5 self-start rounded-chip pr-2 text-sm font-semibold text-foreground hover:text-primary focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-primary";

/** What Partidos holds besides its list: the live board and, as in the drawings, the page of a competition and their directory (UX-445). */
const MATCHES_ALSO: readonly string[] = ["/live", "/competitions"];

/** «Equipos y jugadores» holds their pages: a national team's, a player's and the comparisons (UX-445). */
const TEAMS_ALSO: readonly string[] = ["/nations", "/players", "/compare"];

/** «Equipos y jugadores»: a pill of the desk and a row of «Más». */
const TEAMS_NAV: NavItem = { to: "/teams", label: "nav.teams", icon: Shield, also: TEAMS_ALSO };

/** The four addresses of the bar, before «Más». */
export const userNav: NavItem[] = [
  { to: "/home", label: "nav.home", icon: House },
  { to: "/matches", label: "nav.matches", icon: CalendarDays, also: MATCHES_ALSO },
  { to: "/picks", label: "nav.picks", icon: Target },
  { to: "/my-picks", label: "nav.myPicks", icon: Bookmark },
];

/**
 * At a wide desk (1280 px and up) these destinations of «Más» are pills of the top bar too (plan maestro UX/UI 2026, sheet
 * S5 and the desk sheets I06, P11, K08: Inicio, Partidos, Picks, Mis picks, Parlays, Cuotas, Noticias and «Más»). Under
 * that width there is no room for them and they stay in «Más», as on the phone. Noticias only while its section is open.
 */
export const DESK_BAR: readonly string[] = ["/parlays", "/odds", "/news"];

/** The switches that shape the bars (GET /auth/me): the unified plan's bars, and the sections they hold. */
export interface NavFlags {
  /** FBI_NAV_V2 (UX-152, decisions D-01 and D-02). */
  v2: boolean;
  /** The Noticias section is open (FBI_NEWS_FEED). */
  news: boolean;
  /** The pages of clubs, national teams and players are open (FBI_PROFILES): «Equipos». */
  profiles: boolean;
  /** The directory of competitions is open (FBI_COMPETITION_DIRECTORY): its place in «Más» (UX-572). */
  competitions?: boolean;
  /** The reader chose «solo fútbol» or a pause (FBI_WELLBEING, PM-14-07): no address that is a price, a pick or a parlay. */
  noPrices?: boolean;
}

/**
 * The addresses that ARE a price, a pick or a parlay (PM-14-07): for a reader who sees none they leave every bar and «Más», and the
 * page itself says so (`WellbeingPage`). The server refuses the calls behind them on its own (`fbi.api.wellbeing_routes`).
 */
export const PRICE_ADDRESSES: readonly string[] = [
  "/picks",
  "/my-picks",
  "/parlays",
  "/odds",
  "/transparency",
];

/** Whether a path is one of `PRICE_ADDRESSES` or under one. */
export function isPriceAddress(path: string): boolean {
  const p = path.replace(/\/+$/, "") || "/";
  return PRICE_ADDRESSES.some((a) => p === a || p.startsWith(`${a}/`));
}

function withoutPrices<T extends { to: string }>(items: readonly T[], f: NavFlags): T[] {
  return f.noPrices ? items.filter((i) => !isPriceAddress(i.to)) : [...items];
}

export const NAV_V1: NavFlags = { v2: false, news: false, profiles: false };

/**
 * The bar's addresses before «Más» (plan maestro unificado, decision D-01): Inicio · Partidos · Noticias · Picks on the
 * phone's bar and at the start of the desk's - «Mis picks» moves to «Más» and to a tab of Picks. Without the switch, or
 * while Noticias is closed, the bar of always.
 */
export function barNav(f: NavFlags = NAV_V1): NavItem[] {
  return withoutPrices(barNavOf(f), f);
}

function barNavOf(f: NavFlags): NavItem[] {
  if (!f.v2 || !f.news) return userNav;
  return [
    { to: "/home", label: "nav.home", icon: House },
    { to: "/matches", label: "nav.matches", icon: CalendarDays, also: MATCHES_ALSO },
    { to: "/news", label: "nav.news", icon: Newspaper },
    teamsInBar(f) ? TEAMS_NAV : { to: "/picks", label: "nav.picks", icon: Target },
  ];
}

/** In «solo fútbol» Equipos takes the place Picks leaves in the bar, on the phone too, so it is no longer in «Más» (UX-455). */
function teamsInBar(f: NavFlags): boolean {
  return f.noPrices === true && f.profiles;
}

/** Where a desk pill starts to fit: from 1024 px (lg), 1280 px (xl) or 1600 px (a wide screen, decision D-02). */
export type DeskFrom = "lg" | "xl" | "wide";

export interface DeskExtra {
  item: NavItem;
  from: DeskFrom;
}

/** The pill's own classes for where it fits; under that width it stays in «Más». */
export const DESK_SHOW: Record<DeskFrom, string> = {
  lg: "inline-flex",
  xl: "hidden xl:inline-flex",
  wide: "hidden min-[1600px]:inline-flex",
};

/** And the row of «Más» that the pill replaces, hidden where the pill is shown. */
export const MORE_HIDE: Record<DeskFrom, string> = {
  lg: "lg:hidden",
  xl: "xl:hidden",
  wide: "min-[1600px]:hidden",
};

/**
 * The desk's pills after the bar's four (decision D-02): Equipos from 1024 px while the profiles are open, Mis picks and
 * Parlays from 1280 px, Cuotas from 1600 px; «Más» after them. Without the switch, the bar of always (Parlays, Cuotas and
 * Noticias from 1280 px).
 */
export function deskExtras(f: NavFlags = NAV_V1): DeskExtra[] {
  const all = deskExtrasOf(f);
  return f.noPrices ? all.filter((x) => !isPriceAddress(x.item.to)) : all;
}

function deskExtrasOf(f: NavFlags): DeskExtra[] {
  if (!f.v2 || !f.news)
    return DESK_BAR.map((to) => ({
      item: moreNav.find((m) => m.to === to)!,
      from: "xl" as const,
    })).filter((x) => x.item !== undefined);
  const out: DeskExtra[] = [];
  if (f.profiles && !teamsInBar(f)) out.push({ item: TEAMS_NAV, from: "lg" });
  out.push({ item: { to: "/my-picks", label: "nav.myPicks", icon: Bookmark }, from: "xl" });
  out.push({ item: moreNav.find((m) => m.to === "/parlays")!, from: "xl" });
  out.push({ item: moreNav.find((m) => m.to === "/odds")!, from: "wide" });
  return out;
}

export interface MoreItem extends NavItem {
  /** i18n key of the one line under the label. */
  hint: string;
  testId: string;
  /** Shown only while «Cómo le va a PrediGol» is open to readers (the owner reviews it first; plan UX, A12). */
  transparency?: boolean;
  /** Shown only while the Noticias section is open to readers (FBI_NEWS_FEED; plan maestro UX/UI 2026, decision 2). */
  news?: boolean;
}

/** What «Más» holds, in the plan's order (section 36): Novedades, since B6, after Glosario. */
export const moreNav: MoreItem[] = [
  {
    to: "/parlays",
    label: "nav.parlays",
    hint: "nav.moreHint.parlays",
    icon: Layers,
    testId: "more-parlays",
  },
  {
    to: "/odds",
    label: "nav.odds",
    hint: "nav.moreHint.odds",
    icon: TrendingUp,
    testId: "more-odds",
  },
  {
    to: "/polla",
    label: "nav.pool",
    hint: "nav.moreHint.pool",
    icon: Medal,
    testId: "more-pool",
  },
  {
    to: "/streaks",
    label: "nav.streaks",
    hint: "nav.moreHint.streaks",
    icon: Flame,
    testId: "more-streaks",
  },
  {
    to: "/donde-verlo",
    label: "nav.tv",
    hint: "nav.moreHint.tv",
    icon: Tv,
    testId: "more-tv",
  },
  {
    to: "/que-le-sirve",
    label: "nav.serves",
    hint: "nav.moreHint.serves",
    icon: ListOrdered,
    testId: "more-serves",
  },
  {
    to: "/reto",
    label: "nav.challenge",
    hint: "nav.moreHint.challenge",
    icon: UserRoundSearch,
    testId: "more-challenge",
  },
  {
    to: "/transparency",
    label: "nav.transparency",
    hint: "nav.moreHint.transparency",
    icon: BarChart3,
    testId: "more-transparency",
    transparency: true,
  },
  {
    to: "/news",
    label: "nav.news",
    hint: "nav.moreHint.news",
    icon: Newspaper,
    testId: "more-news",
    news: true,
  },
  {
    to: "/help",
    label: "nav.help",
    hint: "nav.moreHint.help",
    icon: LifeBuoy,
    testId: "more-help",
  },
  {
    to: "/profile",
    label: "nav.profile",
    hint: "nav.moreHint.profile",
    icon: UserRound,
    testId: "more-profile",
  },
  {
    to: "/help/glossary",
    label: "nav.glossary",
    hint: "nav.moreHint.glossary",
    icon: BookOpen,
    testId: "more-glossary",
  },
  {
    to: "/updates",
    label: "nav.updates",
    hint: "nav.moreHint.updates",
    icon: Megaphone,
    testId: "more-updates",
  },
];

/** Novedades: «Más» carries a dot while it holds an entry the reader has not seen (plan UX, B6). */
export const UPDATES_PATH = "/updates";

/** «Mis picks» and «Equipos» as rows of «Más» once the unified plan's bars are on (they left the phone's bar). */
const MY_PICKS_MORE: MoreItem = {
  to: "/my-picks",
  label: "nav.myPicks",
  hint: "nav.moreHint.myPicks",
  icon: Bookmark,
  testId: "more-my-picks",
};
const TEAMS_MORE: MoreItem = {
  ...TEAMS_NAV,
  hint: "nav.moreHint.teams",
  testId: "more-teams",
};
/** The bar lights Partidos on its pages, as before: a competition is of its matches (UX-445). */
const COMPETITIONS_MORE: MoreItem = {
  to: "/competitions",
  label: "nav.competitions",
  hint: "nav.moreHint.competitions",
  icon: Trophy,
  testId: "more-competitions",
};

/** The items of «Más» this reader sees. */
export function moreItems(
  showTransparency: boolean,
  showNews = false,
  f: NavFlags = NAV_V1,
): MoreItem[] {
  const base = moreNav.filter(
    (item) => (!item.transparency || showTransparency) && (!item.news || showNews),
  );
  if (!f.v2 || !f.news) return withoutPrices(base, f);
  // Noticias is in the bar now; Mis picks (and Equipos, while the profiles are open) come into «Más».
  return withoutPrices(
    [
      MY_PICKS_MORE,
      ...(f.competitions ? [COMPETITIONS_MORE] : []),
      ...(f.profiles && !teamsInBar(f) ? [TEAMS_MORE] : []),
      ...base.filter((item) => item.to !== "/news"),
    ],
    f,
  );
}

/**
 * What «Más» holds, by what one goes there for (UX-572): a list of fourteen rows of one weight did not fit on a phone, and Ayuda, Perfil and
 * Novedades were under its fold.
 */
const MORE_GROUPS = [
  {
    id: "picks",
    label: "nav.moreGroup.picks",
    holds: ["/my-picks", "/parlays", "/odds", "/transparency"],
  },
  {
    id: "football",
    label: "nav.moreGroup.football",
    holds: ["/news", "/competitions", "/teams", "/streaks", "/donde-verlo", "/que-le-sirve"],
  },
  { id: "games", label: "nav.moreGroup.games", holds: ["/polla", "/reto"] },
  {
    id: "account",
    label: "nav.moreGroup.account",
    holds: ["/help", "/profile", "/help/glossary", "/updates"],
  },
] as const satisfies readonly { id: string; label: string; holds: readonly string[] }[];

export type MoreGroupId = (typeof MORE_GROUPS)[number]["id"];

export interface MoreGroup {
  id: MoreGroupId;
  /** i18n key of its heading. */
  label: string;
  items: MoreItem[];
}

/** The items in their groups, each group in its own order; one with nothing for this reader is not there. */
export function moreGroups(items: readonly MoreItem[]): MoreGroup[] {
  return MORE_GROUPS.map(({ id, label, holds }) => ({
    id,
    label,
    items: holds.flatMap((to) => items.find((i) => i.to === to) ?? []),
  })).filter((g) => g.items.length > 0);
}

/**
 * «Evaluación privada · no visible para usuarios» (kit of the maquetas): the owner's own rows at the foot of «Más» - only
 * with the console's role, while the unified plan's bars are on. Each address is a console route the API keeps for the
 * owner alone. The tracking and line-up alert views join it as they are built (UX-167, UX-169).
 */
export function privateItems(admin: boolean, f: NavFlags = NAV_V1): MoreItem[] {
  if (!admin || !f.v2) return [];
  return [
    {
      to: "/admin/intelligence",
      label: "nav.private.console",
      hint: "nav.private.consoleHint",
      icon: BrainCircuit,
      testId: "more-private-console",
    },
  ];
}

/** The class that hides a row of «Más» where the desk's bar shows it as a pill (none: always a row). */
export function moreHide(to: string, f: NavFlags = NAV_V1): string | undefined {
  const extra = deskExtras(f).find((x) => x.item.to === to);
  return extra ? MORE_HIDE[extra.from] : undefined;
}

const FROM_NARROWEST: readonly DeskFrom[] = ["lg", "xl", "wide"];

/** And the class that hides a group's heading where every one of its rows is a pill of the bar. */
export function groupHide(items: readonly MoreItem[], f: NavFlags = NAV_V1): string | undefined {
  const extras = deskExtras(f);
  const from = items.map((i) => extras.find((x) => x.item.to === i.to)?.from);
  if (from.includes(undefined)) return undefined;
  const last = Math.max(...from.map((x) => FROM_NARROWEST.indexOf(x!)));
  return MORE_HIDE[FROM_NARROWEST[last]!];
}

export const profileNav: NavItem = { to: "/profile", label: "nav.profile", icon: UserRound };

export function isActive(pathname: string, to: string, exact = false): boolean {
  return exact ? pathname === to : pathname === to || pathname.startsWith(`${to}/`);
}

/** Whether a destination of the bar holds this page (its own address or one it holds, like Partidos' /live). */
export function holds(item: Pick<NavItem, "to" | "also" | "exact">, pathname: string): boolean {
  return [item.to, ...(item.also ?? [])].some((to) => isActive(pathname, to, item.exact));
}

/** The item of «Más» this page belongs to - the longest address that holds it (/help/glossary is Glosario, not Ayuda). */
export function currentMore(
  pathname: string,
  items: readonly MoreItem[] = moreNav,
): MoreItem | null {
  let best: MoreItem | null = null;
  for (const item of items) {
    if (holds(item, pathname) && (!best || item.to.length > best.to.length)) best = item;
  }
  return best;
}

/** Which of the five destinations holds this page: one of the bar's four addresses, «Más», or none (a legal text). */
export function destinationOf(pathname: string, f: NavFlags = NAV_V1): string | "more" | null {
  const item = barNav(f).find((i) => holds(i, pathname));
  if (item) return item.to;
  return currentMore(pathname, moreItems(true, true, f)) ? "more" : null;
}

/**
 * Novedades (plan UX, B6; section 40): what changed in PrediGol, newest first - the answer to what readers tell us. The
 * entries live here and their words in their own catalogue (updates.items.<key>.title / .body, ES and EN; updatesText.ts);
 * an entry says it came from the readers' comments only when it did (``fromReaders``). Each id is its date and a slug, the
 * form the server accepts for «seen» (fbi.customer.feedback.UPDATE_ID), and «Más» marks Novedades while the newest id
 * (latest.ts) is not the one the reader saw last.
 *
 * An entry tells what a reader can see today: a change still switched off for readers waits to be written here.
 *
 * The server keeps a copy with the titles (backend/src/fbi/customer/updates.json): the weekly summary by e-mail names the
 * week's entries from it (plan UX, B8). An entry is added in both in the same change; a test checks they are the same.
 */

import { isPriceAddress } from "@/components/layout/nav";

/** What an entry is (plan maestro UX/UI 2026, decision 9): the page filters by it. A communiqué of the owner is a notice. */
export const UPDATE_KINDS = ["new", "improvement", "fix", "notice"] as const;
export type UpdateKind = (typeof UPDATE_KINDS)[number];

/** The filters of the page, in the sheet's order (T04): everything, then by kind. */
export const UPDATE_FILTERS = ["all", "new", "improvement", "fix"] as const;
export type UpdateFilter = (typeof UPDATE_FILTERS)[number];

export interface UpdateEntry {
  /** YYYY-MM-DD-slug: the day readers could see it, and a name. */
  id: string;
  /** The catalogue key of its words. */
  key: string;
  kind: UpdateKind;
  /** Where to see it - a page, with its tab or its anchor -, with the label key of updates.go. */
  to?: string;
  go?: string;
  /** It came from what readers told PrediGol (a suggestion, a survey's comment). */
  fromReaders?: boolean;
  /** It is about odds, picks, markets or bookmakers and leads elsewhere: one that leads to them needs no mark (`toldTo`). */
  priced?: boolean;
}

/** The entries for a reader: one who chose «Solo fútbol» or a pause is not told of odds, picks or parlays (PM-14-07, UX-464). */
export function toldTo(noPrices: boolean, entries: readonly UpdateEntry[]): readonly UpdateEntry[] {
  return noPrices
    ? entries.filter((e) => !e.priced && !isPriceAddress((e.to ?? "").split(/[?#]/)[0]!))
    : entries;
}

/** Newest first. */
export const UPDATES: readonly UpdateEntry[] = [
  {
    id: "2027-01-02-varias-de-un-partido",
    key: "sameMatch",
    kind: "new",
    to: "/odds",
    go: "odds",
  },
  {
    id: "2027-01-02-mas-ayuda-en-telegram",
    key: "helpBot",
    kind: "improvement",
    to: "/help#telegram",
    go: "telegram",
  },
  {
    id: "2027-01-01-los-avisos-a-tu-manera",
    key: "notices",
    kind: "new",
    to: "/profile#notifications",
    go: "notices",
  },
  {
    id: "2026-12-31-asi-quedo-la-fecha",
    key: "roundRecap",
    kind: "new",
    to: "/competitions",
    go: "competitions",
  },
  {
    id: "2026-12-31-el-analisis-en-una-mirada",
    key: "glance",
    kind: "improvement",
    to: "/matches",
    go: "matches",
  },
  {
    id: "2026-12-31-inicio-empieza-por-un-partido",
    key: "dayMatch",
    kind: "improvement",
    to: "/home",
    go: "home",
    priced: true,
  },
  {
    id: "2026-12-31-lo-mas-probable-de-cada-partido",
    key: "forecasts",
    kind: "new",
    to: "/picks",
    go: "forecasts",
  },
  {
    id: "2026-12-30-pregunta-con-tus-palabras",
    key: "ask",
    kind: "improvement",
    to: "/help",
    go: "help",
  },
  {
    id: "2026-12-30-la-carrera-de-cada-jugador",
    key: "career",
    kind: "new",
    to: "/teams?tab=players",
    go: "players",
  },
  {
    id: "2026-12-30-mis-casas-y-mercados",
    key: "myPlaces",
    kind: "new",
    to: "/profile/houses",
    go: "houses",
    priced: true,
  },
  {
    id: "2026-12-29-predigol-en-telegram",
    key: "telegram",
    kind: "new",
    to: "/help#telegram",
    go: "telegram",
  },
  {
    id: "2026-12-29-la-probabilidad-de-cada-titular",
    key: "starters",
    kind: "new",
    to: "/matches",
    go: "matches",
  },
  {
    id: "2026-12-29-las-noticias-del-futbol",
    key: "newsGeneral",
    kind: "new",
    to: "/news",
    go: "news",
  },
  {
    id: "2026-12-28-la-polla",
    key: "pool",
    kind: "new",
    to: "/polla",
    go: "pool",
  },
  {
    id: "2026-12-27-mas-ligas",
    key: "moreLeagues",
    kind: "new",
    to: "/competitions",
    go: "competitions",
  },
  {
    id: "2026-12-27-donde-verlo",
    key: "whereToWatch",
    kind: "new",
    to: "/donde-verlo",
    go: "whereToWatch",
  },
  {
    id: "2026-12-27-que-le-sirve",
    key: "serves",
    kind: "new",
    to: "/que-le-sirve",
    go: "serves",
  },
  {
    id: "2026-12-27-calendario",
    key: "calendar",
    kind: "new",
    to: "/profile#football",
    go: "profile",
  },
  {
    id: "2026-12-27-quien-gana",
    key: "votes",
    kind: "new",
    to: "/matches",
    go: "matches",
  },
  {
    id: "2026-12-27-el-reto-del-dia",
    key: "challenge",
    kind: "new",
    to: "/reto",
    go: "challenge",
  },
  {
    id: "2026-12-27-mas-mercados",
    key: "moreMarkets",
    kind: "new",
    to: "/matches",
    go: "matches",
    priced: true,
  },
  {
    id: "2026-12-27-sin-noticia-nueva",
    key: "unheard",
    kind: "new",
    to: "/matches",
    go: "matches",
  },
  {
    id: "2026-12-26-rachas",
    key: "streaks",
    kind: "new",
    to: "/streaks",
    go: "streaks",
  },
  {
    id: "2026-12-26-hoy-hay-picks",
    key: "picksNotice",
    kind: "new",
    to: "/picks",
    go: "picks",
  },
  {
    id: "2026-12-26-avisos-que-dicen-que-paso",
    key: "noticesTell",
    kind: "improvement",
    to: "/inbox",
    go: "inbox",
    priced: true,
  },
  {
    id: "2026-12-26-se-cumplen-nuestros-porcentajes",
    key: "percentages",
    kind: "improvement",
    to: "/transparency",
    go: "transparency",
  },
  {
    id: "2026-12-26-perfil-mas-corto",
    key: "profileShort",
    kind: "improvement",
    to: "/profile",
    go: "wellbeing",
  },
  {
    id: "2026-12-26-cuotas-mas-faciles",
    key: "oddsClear",
    kind: "improvement",
    to: "/odds",
    go: "odds",
  },
  {
    id: "2026-12-26-parlays-mas-claros",
    key: "parlaysClear",
    kind: "improvement",
    to: "/parlays",
    go: "parlays",
  },
  {
    id: "2026-12-26-mis-picks-mas-claro",
    key: "mineClear",
    kind: "improvement",
    to: "/my-picks",
    go: "myPicks",
  },
  {
    id: "2026-12-26-ligas-equipos-y-jugadores",
    key: "clubsClear",
    kind: "improvement",
    to: "/teams",
    go: "teams",
  },
  {
    id: "2026-12-26-picks-mas-claros",
    key: "picksClear",
    kind: "improvement",
    to: "/picks",
    go: "picks",
  },
  {
    id: "2026-12-26-noticias-por-partido",
    key: "newsByMatch",
    kind: "improvement",
    to: "/news",
    go: "news",
  },
  {
    id: "2026-12-26-la-pagina-de-un-partido",
    key: "matchPage",
    kind: "improvement",
    to: "/matches",
    go: "matches",
  },
  {
    id: "2026-12-26-partidos-de-un-vistazo",
    key: "matchList",
    kind: "improvement",
    to: "/matches",
    go: "matches",
  },
  {
    id: "2026-12-26-inicio-mas-corto",
    key: "homeShort",
    kind: "improvement",
    to: "/home",
    go: "home",
    // it speaks of the day's picks
    priced: true,
  },
  {
    id: "2026-12-25-guarda-una-seleccion",
    key: "keepOne",
    kind: "new",
    to: "/odds",
    go: "odds",
  },
  {
    id: "2026-12-25-del-parlay-al-partido",
    key: "legMatch",
    kind: "improvement",
    to: "/my-picks",
    go: "myPicks",
  },
  {
    id: "2026-12-25-compartir-un-partido",
    key: "share",
    kind: "new",
    to: "/matches",
    go: "matches",
  },
  {
    id: "2026-12-24-solo-futbol",
    key: "footballOnly",
    kind: "new",
    to: "/profile#wellbeing",
    go: "wellbeing",
  },
  {
    id: "2026-12-24-que-puede-esperarse",
    key: "outlook",
    kind: "new",
    to: "/matches",
    go: "matches",
  },
  {
    id: "2026-12-24-la-cronica",
    key: "chronicle",
    kind: "improvement",
    to: "/matches",
    go: "matches",
  },
  {
    id: "2026-12-24-jugadores",
    key: "players",
    kind: "new",
    to: "/teams?tab=players",
    go: "players",
  },
  {
    id: "2026-12-23-mercados-a-mirar",
    key: "marketsToWatch",
    kind: "new",
    priced: true,
    to: "/matches",
    go: "matches",
  },
  {
    id: "2026-12-23-como-se-juega",
    key: "format",
    kind: "new",
    to: "/competitions",
    go: "competitions",
  },
  {
    id: "2026-12-23-buscar-sin-tildes",
    key: "searchAccents",
    kind: "fix",
    to: "/teams",
    go: "teams",
  },
  {
    id: "2026-12-23-cambios-y-penaltis",
    key: "subsShootout",
    kind: "fix",
    to: "/matches",
    go: "matches",
  },
  {
    id: "2026-12-20-mis-casas",
    key: "myBooks",
    kind: "new",
    priced: true,
    to: "/profile#football",
    go: "profile",
  },
  {
    id: "2026-12-20-tabla-esperada",
    key: "expectedTable",
    kind: "new",
    to: "/competitions",
    go: "competitions",
  },
  {
    id: "2026-12-19-tablas-del-ano",
    key: "seasonTables",
    kind: "new",
    to: "/competitions",
    go: "competitions",
  },
  {
    id: "2026-12-19-arbitro-y-rivales",
    key: "refereeRivals",
    kind: "new",
    to: "/matches",
    go: "matches",
  },
  {
    id: "2026-12-18-transparencia",
    key: "transparency",
    kind: "new",
    to: "/transparency",
    go: "transparency",
  },
  {
    id: "2026-11-26-estadisticas-del-partido",
    key: "matchStats",
    kind: "improvement",
    to: "/matches",
    go: "matches",
  },
  {
    id: "2026-11-24-paginas-de-competicion",
    key: "competitionPages",
    kind: "new",
    to: "/competitions",
    go: "competitions",
  },
  {
    id: "2026-11-16-equipos-y-buscador",
    key: "teamsSearch",
    kind: "new",
    to: "/teams",
    go: "teams",
  },
  {
    id: "2026-11-15-noticias-y-avisos",
    key: "newsNotices",
    kind: "new",
    to: "/news",
    go: "news",
  },
  {
    id: "2026-11-15-nueva-imagen",
    key: "newLook",
    kind: "improvement",
    to: "/home",
    go: "home",
  },
  { id: "2026-11-06-inicio-para-ti", key: "forYou", kind: "improvement", to: "/home", go: "home" },
  {
    id: "2026-11-06-resumen-para-entender",
    key: "summary",
    kind: "improvement",
    to: "/matches",
    go: "matches",
  },
  {
    id: "2026-11-06-picks-en-una-linea",
    key: "compactWhy",
    kind: "improvement",
    to: "/picks",
    go: "picks",
  },
  {
    id: "2026-11-06-mas-competiciones",
    key: "competitions",
    kind: "improvement",
    to: "/matches",
    go: "matches",
  },
  {
    id: "2026-11-05-seguir-jugadores-y-mercados",
    key: "followMore",
    kind: "new",
    to: "/profile#football",
    go: "profile",
  },
  {
    id: "2026-11-05-puntos-clave",
    key: "keyPoints",
    kind: "new",
    priced: true,
    to: "/matches",
    go: "matches",
  },
  {
    id: "2026-11-05-como-funciona",
    key: "howItWorks",
    kind: "new",
    to: "/help/how-it-works",
    go: "howItWorks",
  },
  { id: "2026-11-04-explicame", key: "explain", kind: "new", to: "/matches", go: "matches" },
  { id: "2026-10-27-tu-opinion", key: "feedback", kind: "new" },
  {
    id: "2026-10-27-mis-picks",
    key: "myPicks",
    kind: "improvement",
    to: "/my-picks",
    go: "myPicks",
  },
  { id: "2026-10-27-postpartido", key: "postmatch", kind: "new", to: "/matches", go: "matches" },
  { id: "2026-10-27-por-que-este-pick", key: "whyPick", kind: "new", to: "/picks", go: "picks" },
  {
    id: "2026-10-27-tu-futbol",
    key: "football",
    kind: "new",
    to: "/profile#football",
    go: "profile",
  },
  {
    id: "2026-10-27-centro-de-partido",
    key: "matchCentre",
    kind: "improvement",
    to: "/matches",
    go: "matches",
  },
  { id: "2026-10-27-ayuda-y-app", key: "help", kind: "new", to: "/help", go: "help" },
];

/** The entries in sight before «Ver novedades anteriores». */
export const UPDATES_SHOWN = 8;

/** fbi.customer.feedback.UPDATE_ID. */
export const UPDATE_ID = /^\d{4}-\d{2}-\d{2}-[a-z0-9-]{1,40}$/;

/** The day of an entry (its id's date), as an ISO date at noon UTC: the same calendar day in every time zone of the Americas. */
export function updateDay(id: string): string {
  return `${id.slice(0, 10)}T12:00:00Z`;
}

/**
 * The page's list: the entries and the owner's notices by the day readers could see them, newest first, his before the rest of that
 * day. A notice of his used to lead the list for ever: one of 9-nov-2026 was above what came on 24-dic (UX-449).
 */
export function byDay<Notice extends { starts_at: string }>(
  entries: readonly UpdateEntry[],
  notices: readonly Notice[],
): ({ entry: UpdateEntry } | { notice: Notice })[] {
  return [
    ...notices.map((notice) => ({ day: notice.starts_at.slice(0, 10), item: { notice } })),
    ...entries.map((entry) => ({ day: entry.id.slice(0, 10), item: { entry } })),
  ]
    .sort((x, y) => y.day.localeCompare(x.day))
    .map((x) => x.item);
}

/** How many entries each filter shows: the figures on the filters themselves. */
export function countByFilter(
  entries: readonly { kind: UpdateKind }[],
): Record<UpdateFilter, number> {
  const count = (kind: UpdateKind) => entries.filter((e) => e.kind === kind).length;
  return {
    all: entries.length,
    new: count("new"),
    improvement: count("improvement"),
    fix: count("fix"),
  };
}

/**
 * What came after the last entry the reader saw. On a first visit nothing is marked: everything would be. Nor when the last
 * one is not in the list any more.
 */
export function unseenOf(
  entries: readonly { id: string }[],
  lastSeen: string | null,
): ReadonlySet<string> {
  const at = lastSeen === null ? -1 : entries.findIndex((e) => e.id === lastSeen);
  return new Set(entries.slice(0, Math.max(at, 0)).map((e) => e.id));
}

export function matchesFilter(kind: UpdateKind, filter: UpdateFilter): boolean {
  return filter === "all" || kind === filter;
}

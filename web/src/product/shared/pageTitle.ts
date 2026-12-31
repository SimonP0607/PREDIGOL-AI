/**
 * A page's title as the canvas draws it. On a phone and a tablet it is a quiet line under the app bar (K01, K06, L01, C01, N01, E01, P01 and
 * their tablets): the bar already says where the reader is. At a desk it is the big display title, the same in every page of the menu (UX-622):
 * Partidos, Equipos, Mis picks, the past parlays and Competiciones kept the phone's line, and beside Picks or Cuotas they read as a part of
 * something else.
 */
export const PAGE_TITLE_QUIET = "text-balance text-[1.0625rem] font-semibold leading-tight";

export const PAGE_TITLE = `${PAGE_TITLE_QUIET} lg:text-display`;

/** A section's title at every width (K01/K08 «Picks de hoy», I06 «Tus favoritos», L01 «Arma el tuyo», 08 «Tus equipos»). */
export const SECTION_TITLE = "text-[0.9375rem] font-semibold leading-snug";

/**
 * A page's title as the canvas draws it (auditoría correctiva, 6-dic-2026). On a phone and a tablet every sheet draws it as a
 * quiet line under the app bar (K01, K06, L01, C01, N01, E01, P01 and their tablets): the bar already says where the reader
 * is. At a desk, the sheets of Picks (K08), Cuotas (C06) and Transparencia (T07) keep the big display title; those of Mis
 * picks (K06), Parlays (L01, L05), Equipos (E01), Noticias (08) and Partidos (P01) keep the quiet line - `quiet`.
 */
export const PAGE_TITLE_QUIET = "text-balance text-[1.0625rem] font-semibold leading-tight";

export const PAGE_TITLE = `${PAGE_TITLE_QUIET} lg:text-display`;

/** A section's title at every width (K01/K08 «Picks de hoy», I06 «Tus favoritos», L01 «Arma el tuyo», 08 «Tus equipos»). */
export const SECTION_TITLE = "text-[0.9375rem] font-semibold leading-snug";

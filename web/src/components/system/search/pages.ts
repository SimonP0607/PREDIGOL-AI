/**
 * The pages of PrediGol in the readers' search (UX-571): «polla», «rachas» or «dónde ver» used to find nothing, because it only knew
 * teams, players, competitions and matches. A page is found by its name and by other words readers use for it.
 * Only the ones this reader sees: they come from the bar and from «Más» (nav.ts).
 */
import type { LucideIcon } from "lucide-react";
import { barNav, type MoreItem, type NavFlags, type NavItem } from "@/components/layout/nav";
import { fold } from "@/lib/fold";
import { t } from "@/lib/i18n";

export interface PageHit {
  to: string;
  name: string;
  /** The line under the name: what «Más» says of it. */
  hint: string;
  icon: LucideIcon;
}

/** Other words for a page, in both languages: what its name does not say. */
const ALSO: Record<string, string> = {
  "/home": "portada hoy today",
  "/matches": "juegos calendario horarios en vivo directo games fixtures live",
  "/picks": "pronosticos recomendados apuestas tips",
  "/my-picks": "guardados historial saved",
  "/parlays": "combinada combinadas armar",
  "/odds": "apuestas casas comparar pagan bookmakers",
  "/news": "fichajes lesiones prensa transfers",
  "/teams": "plantilla estadisticas club players",
  "/competitions":
    "ligas copas torneos tabla posiciones goleadores leagues table standings scorers",
  "/polla": "quiniela porra prode penca marcadores amigos pool friends",
  "/streaks": "seguidos invicto invictos runs",
  "/donde-verlo": "tv television ver canales transmision horario watch channel",
  "/que-le-sirve": "clasificar puede quedar necesita needs",
  "/reto": "juego adivina adivinar game guess",
  "/transparency": "resultados aciertos historial ganados efectividad results record",
  "/help": "soporte preguntas duda contacto whatsapp support contact",
  "/help/glossary": "significado diccionario palabras terminos meaning",
  "/profile":
    "membresia pagos pagar contrasena idioma nequi cupon precio ajustes configuracion settings password membership",
  "/updates": "cambios nuevo novedad whats new",
};

/** The pages this reader can open, in the order of the bars. */
export function pagesOf(flags: NavFlags, more: readonly MoreItem[]): PageHit[] {
  const items: (NavItem & { hint?: string })[] = [...barNav(flags), ...more];
  const seen = new Set<string>();
  return items.flatMap((i) => {
    if (seen.has(i.to)) return [];
    seen.add(i.to);
    const hint = i.hint ?? HINTS[i.to];
    return [{ to: i.to, name: t(i.label), hint: hint ? t(hint) : "", icon: i.icon }];
  });
}

/** The line of a page that is in the bar and not in «Más». */
const HINTS: Record<string, string> = {
  "/home": "nav.search.hint.home",
  "/matches": "nav.search.hint.matches",
  "/picks": "nav.search.hint.picks",
  "/news": "nav.moreHint.news",
  "/teams": "nav.moreHint.teams",
  "/my-picks": "nav.moreHint.myPicks",
};

/** At most this many: the search is for the football first. */
export const MAX_PAGES = 3;

const wordsOf = (text: string): string[] =>
  fold(text)
    .split(/[^a-z0-9]+/)
    .filter(Boolean);

/** Words that say nothing of which page: «la polla», «ir a mis picks», «dónde ver». «Como» is a club, too. */
const FILLER = new Set(
  "a al como con de del donde el en esta estan hay how ir is la las los me mi mis my para por que se the to un una veo where ver".split(
    " ",
  ),
);

/**
 * The pages for what was typed, the best first. `sure`: it is the name of the page, or one of its other words, whole - then it goes before the
 * teams; one that only begins like it goes after them.
 */
export function pagesFor(
  term: string,
  pages: readonly PageHit[],
): { pages: PageHit[]; sure: boolean } {
  const typed = wordsOf(term);
  const words = typed.filter((w) => !FILLER.has(w));
  const phrase = typed.length > 1 ? typed.join(" ") : null;
  if (!phrase && words.every((w) => w.length < 3)) return { pages: [], sure: false };
  const found = pages.flatMap((page, order) => {
    const name = wordsOf(page.name);
    const also = wordsOf(ALSO[page.to] ?? "");
    // «dónde ver», «cómo le va»: the beginning of its name, though none of those words says which page
    if (phrase && name.join(" ").startsWith(phrase)) return [{ page, order, points: 5 }];
    if (words.every((w) => w.length < 3)) return [];
    // whole in its name, whole in its other words, begins in its name, begins in its other words
    const each = words.map((w) =>
      name.includes(w)
        ? 5
        : also.includes(w)
          ? 4
          : name.some((x) => x.startsWith(w))
            ? 3
            : also.some((x) => x.startsWith(w))
              ? 1
              : 0,
    );
    return each.includes(0) ? [] : [{ page, order, points: Math.min(...each) }];
  });
  found.sort((a, b) => b.points - a.points || a.order - b.order);
  return {
    pages: found.slice(0, MAX_PAGES).map((f) => f.page),
    sure: (found[0]?.points ?? 0) >= 4,
  };
}

/**
 * What the search shows. Its pages and the help are already here, so they are said also when the teams and the matches cannot be asked
 * for; and where to call does not wait for them, nor shares its place with anything.
 */
export function viewOf(s: {
  typing: boolean;
  crisis: boolean;
  pending: boolean;
  error: boolean;
  found: number;
}): "idle" | "crisis" | "waiting" | "results" | "error" | "none" {
  if (!s.typing) return "idle";
  if (s.crisis) return "crisis";
  if (s.pending) return "waiting";
  return s.found > 0 ? "results" : s.error ? "error" : "none";
}

/**
 * Whether what is typed is a question and not a name: «cómo pago», «no me llega el correo». The search forgives typos, so it finds some
 * player for almost any word; a question is answered by the help all the same. «Como 1907» may look like one: the help has nothing for it.
 */
export function asksSomething(term: string): boolean {
  const words = wordsOf(term);
  return words.length > 1 && (term.includes("?") || ASKS.has(words[0]!));
}

const ASKS = new Set(
  "a como cual cuales cuando cuanto cuantos donde hay me mi necesito no por porque puedo que quien quiero se tienen ya can do does how i is my what when where who why".split(
    " ",
  ),
);

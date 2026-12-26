/**
 * The order of a day's competitions for a reader (UX-508), and which of them open by themselves.
 *
 * What most readers in Colombia look for goes first: the national teams' big tournaments, the Colombian league and cup, the continental
 * cups and the great leagues of Europe - the leagues Inicio suggests (`fbi.core.suggestions`), in that same order, with their kin.
 * Then the cups of those countries, the first divisions of America, the other first divisions and the second ones. What no list
 * names comes last, by its name. The order never depends on what is in play: a competition keeps its place all day.
 *
 * It orders a list and nothing else: no pick, no probability and no price reads it.
 */
import type { CompetitionRef } from "@/lib/api/v1/types";

/** The ones that open by themselves, by the match feed's league number. */
const FIRST: readonly number[] = [
  1, // World Cup
  9, // Copa América
  34, // World Cup qualifying, South America
  239, // Primera A (Colombia)
  241, // Copa Colombia
  713, // Superliga (Colombia)
  13, // Libertadores
  11, // Sudamericana
  541, // Recopa
  2, // Champions League
  39, // Premier League
  140, // La Liga
  135, // Serie A (Italy)
  78, // Bundesliga
  61, // Ligue 1
  94, // Primeira Liga (Portugal)
  3, // Europa League
  848, // Conference League
  531, // UEFA Super Cup
  15, // Club World Cup
  1168, // Intercontinental Cup
  4, // European Championship
  5, // UEFA Nations League
  32, // World Cup qualifying, Europe
];

/** The ones that follow, closed until they are asked for. */
const NEXT: readonly number[] = [
  // the cups of the great leagues' countries
  143, // Copa del Rey
  556, // Supercopa de España
  45, // FA Cup
  48, // EFL Cup
  528, // Community Shield
  137, // Coppa Italia
  547, // Supercoppa
  81, // DFB Pokal
  66, // Coupe de France
  // the first divisions of America and their cups
  71, // Serie A (Brazil)
  73, // Copa do Brasil
  128, // Liga Profesional (Argentina)
  130, // Copa Argentina
  262, // Liga MX
  253, // Major League Soccer
  16, // Concacaf Champions Cup
  242, // Liga Pro (Ecuador)
  281, // Primera División (Peru)
  265, // Primera División (Chile)
  268, // Primera División (Uruguay)
  250, // Paraguay, Apertura
  252, // Paraguay, Clausura
  299, // Venezuela
  344, // Bolivia
  240, // Primera B (Colombia)
  // other first divisions
  88, // Eredivisie
  307, // Pro League (Saudi Arabia)
  203, // Süper Lig (Turkey)
  144, // Jupiler Pro League (Belgium)
  179, // Premiership (Scotland)
  197, // Super League 1 (Greece)
  // the second divisions of the great leagues' countries
  40, // Championship
  141, // Segunda División
  136, // Serie B (Italy)
  79, // 2. Bundesliga
  62, // Ligue 2
  72, // Serie B (Brazil)
  129, // Primera Nacional (Argentina)
];

const PLACE = new Map<number, number>([
  ...FIRST.map((id, i): [number, number] => [id, i]),
  ...NEXT.map((id, i): [number, number] => [id, 200 + i]),
]);

type Ranked = Pick<CompetitionRef, "provider_league_id" | "priority_group">;

/**
 * The place of a competition: the first list, then any other the API counts among the big ones (its priority groups 1 to 3: a
 * continental cup of Asia, another confederation's qualifiers), then the second list, then the rest.
 */
export function placeOf(c: Ranked): number {
  const known = PLACE.get(c.provider_league_id);
  if (known !== undefined) return known;
  const group = c.priority_group;
  return typeof group === "number" && group >= 1 && group <= 3 ? 100 + group : 1000;
}

/** Whether it opens by itself: the first list and the API's big ones. */
export function isMain(c: Ranked): boolean {
  return placeOf(c) < 200;
}

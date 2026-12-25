/**
 * The fixed sentences the API writes only in Spanish, in the reader's language (UX-426): the label, the note and the formula of «Tabla
 * esperada» and of «Dificultad del calendario», and how the figures of a player are counted. They are the API's words, not the web's: a
 * formula reads as Metodología publishes it, under «Cómo se calcula», so its terms are not a reader's vocabulary. A sentence the API
 * changes has no English here until it is written, and then it is shown as it comes, marked as Spanish: English never keeps saying what
 * the API no longer says.
 */
import { getLocale } from "@/lib/i18n";

const ENGLISH: Readonly<Record<string, string>> = {
  "xG de cada partido": "xG of each match",
  "Es lo que dice el xG de los partidos ya jugados, no un pronóstico ni una señal de valor.":
    "It is what the xG of the matches already played says, neither a forecast nor a sign of value.",
  "Puntos esperados de un partido = 3 · P(ganar) + P(empatar), con los goles de cada equipo como Poisson de media su xG e independientes. Puntos esperados de un equipo = su suma en los partidos con el xG de los dos equipos. Margen del 95 %: 1,96 por la raíz de la suma de las varianzas de los puntos de cada partido bajo el mismo modelo. Es lo que dice el xG de los partidos ya jugados, no un pronóstico ni una señal de valor.":
    "Expected points of a match = 3 · P(win) + P(draw), with each team's goals following a Poisson with its xG as the mean, independent of the other's. A team's expected points = their sum over the matches with both teams' xG. 95 % margin: 1.96 times the square root of the sum of the variances of the points of each match under the same model. It is what the xG of the matches already played says, neither a forecast nor a sign of value.",
  "Una cifra vacía en un partido con estadísticas por jugador cuenta como 0, desde el primer partido de la temporada que la tiene. En los partidos sin estadísticas por jugador, la cifra no se muestra.":
    "An empty figure in a match with player statistics counts as 0, from the first match of the season that has it. In matches without player statistics, the figure is not shown.",
  "Valoración, de 1 a 10.": "Rating, from 1 to 10.",
  "Es la fuerza con la que están valorados los rivales, no un pronóstico de resultados.":
    "It is how strong the rivals are rated, not a forecast of results.",
  "Dificultad = media de la fuerza Elo de los próximos rivales, tal como se les enfrenta: Elo del rival menos 65 si se juega en casa, más 65 si se juega fuera (ventaja de local del Elo), sin ajuste en campo neutral; con la misma media en casa y fuera. Margen del 95 %: 1,96 por la raíz de la suma de los cuadrados de las sigma, dividido por n, con sigma la desviación típica de los 10 últimos Elo de cada rival (cuánto se ha movido). Es la fuerza con la que están valorados los rivales, no un pronóstico de resultados.":
    "Difficulty = the mean Elo strength of the next rivals, as the team faces them: the rival's Elo minus 65 at home, plus 65 away (Elo's home advantage), with no change at a neutral venue; the same mean at home and away. 95 % margin: 1.96 times the square root of the sum of the squared sigmas, divided by n, with sigma the standard deviation of each rival's last 10 Elo ratings (how much it has moved). It is how strong the rivals are rated, not a forecast of results.",
};

export interface ApiSentence {
  text: string;
  /** The language of a text that is not the page's. */
  lang?: "es";
}

/** «95 %» in one piece, as in every text of the web (UX-421). */
const whole = (text: string) => text.replace(/(\d) %/g, "$1\u00a0%");

export function apiSentence(said: string): ApiSentence {
  if (getLocale() === "es") return { text: whole(said) };
  const english = ENGLISH[said];
  return english === undefined ? { text: whole(said), lang: "es" } : { text: whole(english) };
}

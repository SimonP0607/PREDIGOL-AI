import type { Locale } from "./catalogs";

/**
 * «1 partido», never «1 partidos» (UX-562). Most of the texts that count were written for many; on the first date of a season, or in a
 * league that has just come in, they are said of one: «Con 1 partidos», «en sus últimos 1 partidos», «Te quedan 1 intentos». What goes
 * with a lone 1 is put in the singular as the text is filled in, so no screen has to remember it. A range keeps its plural («de 0 a 1
 * goles»), and so does a decimal («0,1 goles»).
 */
const NOUNS: Readonly<Record<Locale, string>> = {
  es: [
    "partidos|goles|jugadores|jugadoras|equipos|minutos|tiros|temporadas|veces|cuotas|casas|días|horas|mercados|ligas",
    "selecciones|competiciones|noticias|votos|puntos|cambios|tarjetas|meses|semanas|fechas|picks|parlays|actualizaciones",
    "faltas|córners|asistencias|preguntas|grupos|rivales|cifras|estadísticas|opciones|intentos|años|unidades|resultados",
    "pronósticos|avisos|lectores|filas|líneas|casos|tipos|registros|documentos|combinaciones|mensajes|caracteres|pares|pasos",
    "valores|capturas|cotizaciones|terminados|terminadas|jugados|ganados|ganadas|perdidos|perdidas|empatados|anuladas",
    "liquidadas|pendientes|acertadas|versiones|torneos",
  ].join("|"),
  en: [
    "matches|goals|players|teams|minutes|shots|seasons|times|prices|bookmakers|books|days|hours|markets|leagues",
    "selections|competitions|news items|items|votes|points|changes|cards|months|weeks|rounds|picks|parlays|updates",
    "fouls|corners|assists|questions|groups|rivals|figures|statistics|options|attempts|tries|years|units|results",
    "forecasts|notices|readers|rows|lines|cases|kinds|records|documents|combinations|messages|characters|pairs|steps",
    "values|captures|quotes|tournaments",
  ].join("|"),
};

/** [«k de»] [«los», «sus»…] [«últimos»…] 1 noun [participle or adjective]. */
const ES = new RegExp(
  "(?<![\\d.,]|\\d (?:a|o|y) )(?:(?<!\\p{L})(\\d+) de )?" +
    "(?:(?<!\\p{L})(de los|de las|a los|a las|los|las|sus|tus) )?" +
    "(?:(?<!\\p{L})(últim[oa]s|próxim[oa]s|primer[oa]s|otr[oa]s) )?1 " +
    `(${NOUNS.es})(?: (\\p{L}+[aií]d[oa]s|completos|abiertos|distintos|porcentuales))?(?!\\p{L})`,
  "giu",
);
const EN = new RegExp(
  "(?<![\\d.,]|\\d (?:to|or|and) )(?:(?<!\\p{L})(\\d+) of )?" +
    "(?:(?<!\\p{L})(his|her|its|their|your|the) )?" +
    "(?:(?<!\\p{L})(last|next|first|latest) )?1 " +
    `(?:(full|finished|played|settled|different|percentage|more) )?(${NOUNS.en})(?!\\p{L})`,
  "giu",
);

/** The verb before the figure: «queda 1 intento», «there is 1 match». */
const VERB_ES = /(?<!\p{L})(quedan|faltan|caben|terminen|opinan|empatan)(?= 1(?![\d.,]))/giu;
const VERB_EN = /(?<!\p{L})(there) are(?= 1(?![\d.,]))/giu;

const DETERMINER: Readonly<Record<string, string>> = {
  "de los": "del",
  "de las": "de la",
  "a los": "al",
  "a las": "a la",
  los: "el",
  las: "la",
  sus: "su",
  tus: "tu",
};

/** One of them: «selecciones» is «selección», «veces» is «vez», «jugadores» is «jugador», «partidos» is «partido». */
function single(word: string): string {
  if (/iones$/i.test(word)) return word.replace(/iones$/i, "ión");
  if (/eces$/i.test(word)) return word.replace(/ces$/i, "z");
  if (/[lrds]es$/i.test(word)) return word.replace(/es$/i, "");
  return word.replace(/s$/i, "");
}

/** «matches» is «match», «tries» is «try», «times» is «time». */
function singleEn(word: string): string {
  if (/ies$/i.test(word)) return word.replace(/ies$/i, "y");
  return word.replace(/(?<=ch)es$|s$/i, "");
}

const feminine = (word: string): boolean =>
  /(?:as|iones|ades|eces)$/i.test(word) && !/^días$/i.test(word);

/** The first letter as it was: «Últimos 1 días» is a title, «Último día». */
function capital(as: string, text: string): string {
  const first = as.charAt(0);
  return first === first.toLocaleLowerCase()
    ? text
    : text.charAt(0).toLocaleUpperCase() + text.slice(1);
}

type Part = string | undefined;

/** «1 de sus últimos 1 partidos» is «su último partido»; «0 de sus últimos 1 partidos» cannot be said of one: it stays. */
function spanish(text: string): string {
  return text
    .replace(ES, (whole, k: Part, det: Part, which: Part, noun: string, how: Part) => {
      const thing = `${single(noun)}${how ? ` ${single(how)}` : ""}`;
      if (k && (det || which) && k !== "1") return whole;
      if (!det)
        return which
          ? capital(whole, `${single(which)} ${thing}`)
          : `${k ? `${k} de ` : ""}1 ${thing}`;
      const one = DETERMINER[det.toLocaleLowerCase()] ?? det;
      if (which) return capital(whole, `${one} ${single(which)} ${thing}`);
      const only = one === "su" || one === "tu" ? (feminine(noun) ? "única " : "único ") : "";
      return capital(whole, `${one} ${only}${thing}`);
    })
    .replace(VERB_ES, (verb) => verb.slice(0, -1));
}

function english(text: string): string {
  return text
    .replace(EN, (whole, k: Part, det: Part, which: Part, how: Part, noun: string) => {
      const thing = `${how ? `${how} ` : ""}${singleEn(noun)}`;
      if (k && (det || which) && k !== "1") return whole;
      if (!det)
        return which ? capital(whole, `${which} ${thing}`) : `${k ? `${k} of ` : ""}1 ${thing}`;
      const the = det.toLocaleLowerCase();
      if (which) return capital(whole, `${the} ${which} ${thing}`);
      return capital(whole, `${the} ${the === "the" ? "" : "only "}${thing}`);
    })
    .replace(VERB_EN, "$1 is");
}

/** `text` with what goes with a lone 1 in the singular. Only worth running when one of the text's figures is a 1 (`hasOne`). */
export function oneOf(text: string, locale: Locale): string {
  return locale === "es" ? spanish(text) : english(text);
}

/** Whether any of the figures a text is filled in with is a 1, as a number or already written. */
export function hasOne(vars: Readonly<Record<string, unknown>>): boolean {
  for (const name in vars) if (vars[name] === 1 || vars[name] === "1") return true;
  return false;
}

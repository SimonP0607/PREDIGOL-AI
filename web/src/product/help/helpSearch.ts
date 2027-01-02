/**
 * The help centre's assistant (plan maestro UX/UI 2026, decision 5; sheet H02): a guided search that runs in the reader's
 * browser over the texts the help already has - the 25 answers, the glossary's terms and «Cómo funciona» - and says where
 * each answer comes from. It writes nothing of its own and calls no AI: what it shows is those texts, word for word.
 *
 * It never gives a forecast or betting advice: a question that asks for one gets a fixed text and the way to Picks and to
 * responsible gaming. A question it finds nothing for offers «Hablar con una persona» with what was typed.
 */
import { fold, TERM_KEYS, termAnchor, termName, termShort, GLOSSARY_PATH } from "@/lib/glossary";
import { t } from "./helpText";
import { intentOf, type AnswerId } from "./assistantFlows";
import { FAQ_GROUPS, faqAnchor, faqAnswer, faqMatches, faqQuestion, type FaqId } from "./faq";
import { NO_REACH, type Reach } from "./reach";
import { HOW_CARD_IDS, HOW_PATH, cardAnchor, type HowCardId } from "./howItWorks";

export type AssistantSource = "faq" | "glossary" | "how";

export interface AssistantAnswer {
  source: AssistantSource;
  id: string;
  title: string;
  text: string;
  /** Where it comes from, in the reader's words: «Preguntas frecuentes · Cuenta y acceso». */
  origin: string;
  /** The place of the help that holds it. */
  to: string;
  hash: string;
}

export type AssistantResult =
  | { kind: "empty" }
  | { kind: "blocked" }
  | { kind: "none" }
  | { kind: "found"; answers: AssistantAnswer[] };

/** At most this many answers: the best ones, never a list to scroll. */
export const MAX_ANSWERS = 3;

/**
 * What the assistant never answers (decision 5): who wins, what to bet, a pick on request, a sure bet. Folded text (no
 * accents, lower case), Spanish and English.
 */
export const BLOCKED: readonly RegExp[] = [
  /\b(quien|cual) (va a ganar|gana|ganara)\b/,
  /\bque (apuesto|juego|me recomiendas apostar)\b/,
  /\b(a que|a quien|a cual|por quien|por cual) (le )?(apuesto|voy|juego)\b/,
  /\b(dame|damelo|quiero|recomiendame|sugiereme|pasame) (un |una |el |la |los |las |unos |unas )?(pick|picks|pronostico|pronosticos|parlay|fij[oa]s?)\b/,
  /\b(apuesta|pick|parlay) segur[ao]\b/,
  /\bfij[oa]s? (de|para) (hoy|manana)\b/,
  /\b(cuanto|cuanta plata|cuanto dinero) (le |les |se )?(apuesto|apostar|debo (apostar|meter)|deberia (apostar|meter)|meto)\b/,
  /\bcon cuanto (empiezo|comienzo|arranco)\b/,
  /\b(que|cuanto) stake\b/,
  /\b(who|which team) (wins|will win|is going to win)\b/,
  /\bwhat (should|do) i bet\b/,
  /\b(give|send) me (a |the |some )?(pick|picks|tip|tips|parlay)\b/,
  /\bsure (bet|pick|thing)\b/,
  /\bhow much should i (bet|stake)\b/,
];

export const STOP: ReadonlySet<string> = new Set([
  "como",
  "que",
  "cual",
  "cuales",
  "para",
  "por",
  "con",
  "sin",
  "los",
  "las",
  "una",
  "uno",
  "unos",
  "unas",
  "del",
  "mis",
  "sus",
  "les",
  "nos",
  "the",
  "and",
  "how",
  "what",
  "can",
  "does",
  "for",
  "with",
  "you",
  "are",
  "puedo",
  "puede",
  "pueden",
  "podria",
  "hago",
  "hace",
  "hacer",
  "haga",
  "esta",
  "este",
  "estan",
  "eso",
  "esa",
  "ese",
  "esto",
  "cuando",
  "donde",
  "porque",
  "why",
  "when",
  "where",
  "which",
  "quiero",
  "quisiera",
  "necesito",
  "tengo",
  "tiene",
  "tienen",
  "hay",
  "son",
  "soy",
  "ser",
  "fue",
  "era",
  "muy",
  "mas",
  "pero",
  "aca",
  "aqui",
  "alla",
  "ahi",
  "algo",
  "favor",
  "ayuda",
  "ayudenme",
  "ayudame",
  "hola",
  "buenas",
  "saber",
  "decir",
  "digan",
  "dice",
  "diga",
  "funciona",
  "sirve",
  "significa",
  "sale",
  "salen",
  "pasa",
  "pasan",
  "entonces",
  "tambien",
  "solo",
  "todo",
  "toda",
  "todos",
  "todas",
  "otra",
  "otro",
  "ver",
  "veo",
  "ves",
  "aparece",
  "aparecen",
  "cambiaron",
  "cuanto",
  "cuantos",
  "cuantas",
  "entre",
  "nada",
  "vez",
  "want",
  "need",
  "have",
  "has",
  "get",
  "there",
  "this",
  "that",
  "from",
  "your",
  "not",
  "but",
  "please",
  "hello",
  "help",
  "know",
  "tell",
  "work",
  "works",
  "mean",
  "means",
  "about",
  "just",
]);

/** Words of two letters that do say what the question is about. */
export const SHORT: ReadonlySet<string> = new Set(["xg"]);

/** The words a question is made with: they are read with one letter wrong too, so that «cuanod» is «cuando» and not a word of its own (UX-578). */
export const ASKING: ReadonlySet<string> = new Set([
  "cuando",
  "donde",
  "porque",
  "cuanto",
  "necesito",
  "funciona",
]);

export function spelt(word: string): string {
  if (word.length < 5 || STOP.has(word) || ASKING.has(word)) return word;
  return [...ASKING].find((w) => nearly(word, w)) ?? word;
}

export function assistantWords(query: string): string[] {
  const words = tokensOf(query)
    .map(spelt)
    .filter((w) => (w.length >= 3 || SHORT.has(w)) && !STOP.has(w));
  return [...new Set(words)];
}

/** The most words of one question that are counted when the help has no answer for it. */
export const MAX_UNANSWERED_WORDS = 3;

/**
 * The words of a question the help could not answer, for the owner's count of what to add (AP-H02): lower-case letters only
 * (accents and ñ folded to a plain letter), 3 to 20 long, without the connecting words, each once, at most three. A question
 * that holds a digit or an «@» is not counted at all: it may carry an address, a phone or an order number, and nothing of
 * it leaves the browser. What is sent is words, never the question; the owner sees a word only when 20 readers wrote it.
 */
export function unansweredTerms(query: string): string[] {
  if (/[0-9@]/.test(query) || /\b(https?:|www\.)/i.test(query)) return [];
  const words = fold(query)
    .split(/[^a-z]+/)
    .filter((w) => w.length >= 3 && w.length <= 20 && !STOP.has(w));
  return [...new Set(words)].slice(0, MAX_UNANSWERED_WORDS);
}

export function isBlocked(query: string): boolean {
  const text = fold(query)
    .replace(/[^a-z0-9ñ ]+/g, " ")
    .replace(/\s+/g, " ")
    .trim();
  return BLOCKED.some((r) => r.test(text));
}

/**
 * Words readers use for what the help calls something else (folded). A word matches its own synonyms too: «clave» finds
 * the answer about the contraseña, «plata» the one about payments.
 */
export const SYNONYMS: Record<string, readonly string[]> = {
  clave: ["contrasena", "password"],
  contrasena: ["clave", "password"],
  password: ["contrasena", "clave"],
  plata: ["pago", "pagar"],
  dinero: ["pago", "pagar"],
  pago: ["pagar", "pagas"],
  pagar: ["pago", "pagas"],
  gano: ["ganar", "gana"],
  gane: ["ganar", "gano"],
  apostar: ["apuesta", "apuestas", "apuesto"],
  armo: ["armar", "juntas"],
  armar: ["juntas"],
  cobran: ["pago", "pagar"],
  cobrar: ["pago", "pagar"],
  cuesta: ["precio"],
  vale: ["precio"],
  suscripcion: ["membresia"],
  subscription: ["membership"],
  ingresar: ["entrar", "acceso"],
  loguear: ["entrar", "acceso"],
  login: ["entrar", "acceso"],
  celular: ["telefono", "movil"],
  movil: ["telefono", "celular"],
  email: ["correo", "mail"],
  mail: ["correo", "email"],
  notificaciones: ["avisos"],
  notificacion: ["avisos"],
  notifications: ["notices", "alerts"],
  alertas: ["avisos"],
  borrar: ["eliminar", "borrado"],
  eliminar: ["borrar", "borrado"],
  combinada: ["parlay"],
  combinadas: ["parlay"],
  value: ["valor"],
  roi: ["rentabilidad"],
  yield: ["rentabilidad"],
  stake: ["unidades"],
  empate: ["1x2"],
  renovar: ["renuevo", "renovarla"],
};

/** The words of a text, folded. */
function tokensOf(text: string): string[] {
  return fold(text)
    .split(/[^a-z0-9ñ]+/)
    .filter((w) => w.length > 0);
}

/** Whether two words differ by one letter at most (a typo): one inserted, left out, changed or swapped. */
export function nearly(a: string, b: string): boolean {
  if (a === b) return true;
  const la = a.length;
  const lb = b.length;
  if (Math.abs(la - lb) > 1) return false;
  if (la === lb) {
    let diff = 0;
    let first = -1;
    for (let i = 0; i < la; i++) {
      if (a[i] === b[i]) continue;
      diff += 1;
      if (first < 0) first = i;
      if (diff > 2) return false;
    }
    if (diff === 1) return true;
    // two letters swapped: «membersía»
    return diff === 2 && a[first] === b[first + 1] && a[first + 1] === b[first];
  }
  const [long, short] = la > lb ? [a, b] : [b, a];
  let i = 0;
  while (i < short.length && long[i] === short[i]) i++;
  return long.slice(i + 1) === short.slice(i);
}

/** How the words of a family end: «cuota» and «cuotas», «renovar» and «renovación», «guardo» and «guardar». */
export const ENDINGS: ReadonlySet<string> = new Set(
  (
    " s es n o a e os as an en on r ar er ir ra re do da dos das ado ada ados adas ido ida idos idas ando endo iendo ndo " +
    "cion ciones acion aciones ron aron ieron mos amos emos lo los la las te ste mente d ed ing ers al ment ments"
  ).split(" "),
);

/** Whether two words are the same one said another way: they begin alike and only the ending changes. */
export function sameWord(a: string, b: string): boolean {
  if (a === b) return true;
  let same = 0;
  while (same < a.length && a[same] === b[same]) same += 1;
  return same >= 4 && ENDINGS.has(a.slice(same)) && ENDINGS.has(b.slice(same));
}

/** A question that asks how something is done: «¿Cómo armo un parlay?». */
export const ASKS_HOW = /^[^a-z]*(como|how)\b/;

/** A word with one wrong letter: «membrecia», «notificasiones». */
function misspelt(a: string, b: string): boolean {
  if (a.length < 5) return false;
  return nearly(a, b) || (b.length - a.length <= 2 && nearly(a, b.slice(0, a.length)));
}

/** What a word says: much when few texts have it, little when many do. */
function weightOf(texts: number): number {
  return texts <= 2 ? 4 : texts <= 6 ? 3 : texts <= 15 ? 2 : 1;
}

/**
 * Which texts answer, the best first: a word of the question counts three times in a title and once in a body, and more the fewer
 * texts have it. A word that is in none is read with one wrong letter. A text answers when it has two of every three words and one of
 * them in its title, when it has them all, being two or more, or when it has half of them and its title says nothing else: a stray word
 * is no answer, because a wrong one is worse than a person. Of two that answer as well, a question that asks
 * how is for the help's questions, and another for the one whose title says less of something else. What answers less than half as well
 * as the best is left out.
 */
function best(
  words: readonly string[],
  texts: readonly { title: string; text: string; source: AssistantSource }[],
  asksHow: boolean,
): number[] {
  const read = texts.map((x) => ({ head: tokensOf(x.title), rest: tokensOf(x.text) }));
  const points = texts.map(() => 0);
  const titled = texts.map(() => false);
  const found = texts.map(() => 0);
  const more = read.map((x) => new Set(x.head.filter((w) => w.length >= 3 && !STOP.has(w))));
  for (const word of words) {
    const said = [word, ...(SYNONYMS[word] ?? [])];
    let same = (token: string) => said.some((w) => sameWord(w, token));
    if (!read.some((x) => x.head.some(same) || x.rest.some(same)))
      same = (token) => misspelt(word, token);
    const places = read.map((x) => (x.head.some(same) ? 3 : x.rest.some(same) ? 1 : 0));
    const weight = weightOf(places.filter((p) => p > 0).length);
    places.forEach((p, i) => {
      if (p === 0) return;
      points[i]! += p * weight;
      found[i]! += 1;
      if (p === 3) titled[i] = true;
      for (const token of [...more[i]!]) if (same(token)) more[i]!.delete(token);
    });
  }
  const last = (i: number) => (asksHow && texts[i]!.source !== "faq" ? 1 : 0);
  const answers = texts
    .map((_, i) => i)
    .filter(
      (i) =>
        (titled[i] && found[i]! * 3 >= words.length * 2) ||
        (found[i] === words.length && words.length >= 2) ||
        (titled[i] && more[i]!.size === 0 && found[i]! * 2 >= words.length),
    )
    .sort(
      (a, b) =>
        points[b]! - points[a]! || last(a) - last(b) || more[a]!.size - more[b]!.size || a - b,
    );
  return answers.filter((i) => points[i]! * 2 >= points[answers[0]!]!).slice(0, MAX_ANSWERS);
}

function faqGroupOf(id: FaqId): string {
  const group = FAQ_GROUPS.find((g) => (g.items as readonly string[]).includes(id));
  return group ? t(`support.help.groups.${group.id}`) : "";
}

/** Every text the assistant may answer with, as the help shows it now. `faqShown`: the questions on the page (push). */
function candidates(faqShown: readonly FaqId[], reach: Reach): AssistantAnswer[] {
  const faq = faqShown.map((id): AssistantAnswer => {
    return {
      source: "faq",
      id,
      title: faqQuestion(id),
      text: faqAnswer(id, reach),
      origin: `${t("helpbook.assistant.from.faq")} · ${faqGroupOf(id)}`,
      to: "/help",
      hash: faqAnchor(id),
    };
  });
  const glossary = TERM_KEYS.map((key): AssistantAnswer => ({
    source: "glossary",
    id: key,
    title: termName(key),
    text: termShort(key),
    origin: t("helpbook.assistant.from.glossary"),
    to: GLOSSARY_PATH,
    hash: termAnchor(key),
  }));
  const how = HOW_CARD_IDS.map((id: HowCardId): AssistantAnswer => ({
    source: "how",
    id,
    title: t(`helpbook.howItWorks.cards.${id}.title`),
    text: t(`helpbook.howItWorks.cards.${id}.what`),
    origin: t("helpbook.assistant.from.how"),
    to: HOW_PATH,
    hash: cardAnchor(id),
  }));
  return [...faq, ...glossary, ...how];
}

/** One text of the help as an answer, by its source and id (what a button of a flow or of a topic opens). */
export function answerOf(
  source: AssistantSource,
  id: string,
  faqShown: readonly FaqId[],
  reach: Reach = NO_REACH,
): AssistantAnswer | null {
  return candidates(faqShown, reach).find((a) => a.source === source && a.id === id) ?? null;
}

/**
 * The questions the help's own search shows for what is typed: the ones that hold every word and, when none does - «no me activan», «me
 * hackearon» -, the ones the assistant would answer with.
 */
export function faqSearch(
  query: string,
  faqShown: readonly FaqId[],
  reach: Reach = NO_REACH,
): FaqId[] {
  const held = faqShown.filter((id) => faqMatches(id, query, reach));
  if (held.length > 0) return held;
  const about = intentOf(query)?.next;
  const said = about && "answers" in about ? about.answers : [];
  const known = faqShown.filter((id) => said.includes(`faq:${id}`));
  if (known.length > 0) return known;
  const found = ask(query, faqShown, reach);
  return found.kind === "found"
    ? faqShown.filter((id) => found.answers.some((a) => a.source === "faq" && a.id === id))
    : [];
}

/** One text of the help by its place: «faq:renew», «term:pending», «how:odds». */
export function answerAt(
  id: AnswerId,
  faqShown: readonly FaqId[],
  reach: Reach = NO_REACH,
): AssistantAnswer | null {
  const [place, name] = id.split(":") as [string, string];
  return answerOf(place === "term" ? "glossary" : (place as "faq" | "how"), name, faqShown, reach);
}

export function ask(
  query: string,
  faqShown: readonly FaqId[],
  reach: Reach = NO_REACH,
): AssistantResult {
  if (query.trim().length === 0) return { kind: "empty" };
  if (isBlocked(query)) return { kind: "blocked" };
  const words = assistantWords(query);
  if (words.length === 0) return { kind: "none" };
  const texts = candidates(faqShown, reach);
  const answers = best(words, texts, ASKS_HOW.test(fold(query))).map((i) => texts[i]!);
  return answers.length > 0 ? { kind: "found", answers } : { kind: "none" };
}

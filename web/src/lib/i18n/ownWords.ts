/**
 * No page names who the data, the searches or the AI come from (UX-433, the owner, 23-dic-2026: everything they give is shown, who they are
 * is not). The web's own texts are held by `ownVoice.test.ts`; this is for the ones that come from the API - an error as the server raised
 * it, a note the AI wrote, the code of a source or of a model -: they are read here, on their way in, so that no screen has to remember it.
 *
 * It works on the answer before it is parsed, as `plainQuotes` does: a name is replaced only inside a value, never in a field's name. A link
 * is passed over whole - a story called «football-data-…» must still open, and the reader never reads the address of a picture -, unless it
 * is a provider's own.
 */
import { getLocale } from "@/lib/i18n";

type Rule = readonly [name: RegExp, es: string, en: string];

/** Whether an answer names a source of data or a model at all: most do not, and are left as they come. */
const NAMED =
  /(?<!media\.)\bapi[- ]?(?:football|sports)\b|\bfootball[-]data\b|\bthe[- ]odds[- ]api\b|\bclaude-(?:haiku|sonnet|opus)-\d/i;

/** In every answer. */
const EVERYWHERE: readonly Rule[] = [
  [/\bapi[- ]?(?:football|sports)\b(?:\.(?:com|io)\b)?/gi, "fuente principal", "main source"],
  [/\bfootball[-]data\b(?:\.co\.uk\b)?/gi, "archivo histórico", "historical archive"],
  [/\bthe[- ]odds[- ]api\b(?:\.com\b)?/gi, "referencia de cuotas", "reference prices"],
];

/** «claude-haiku-5-5» is «modelo rápido 5.5»: what each one is for, with its version. */
const MODEL = /\bclaude-(haiku|sonnet|opus)-(\d+)(?:-(\d{1,2}))?(?:-\d{8})?\b/gi;
const LEVEL: Record<string, readonly [es: string, en: string]> = {
  haiku: ["modelo rápido", "fast model"],
  sonnet: ["modelo equilibrado", "balanced model"],
  opus: ["modelo de alta calidad", "high-quality model"],
};

/** Only in the owner's answers: elsewhere «Claude» is a footballer and «Opus» a word. */
const CONSOLE: readonly Rule[] = [
  [/\bclaude-[a-z][\w.-]*/gi, "modelo de IA", "AI model"],
  [/\bgpt-[\w.-]*\w/gi, "modelo alternativo", "alternative model"],
  [/\bHaiku\b/g, ...LEVEL["haiku"]!],
  [/\bSonnet\b/g, ...LEVEL["sonnet"]!],
  [/\bOpus\b/g, ...LEVEL["opus"]!],
  // the version of the instructions of the council's second round, the only code of ours with a model's name in it
  [/\bcouncil-opus(?=-v\d)/g, "council-alta-calidad", "council-high-quality"],
  [/\bClaude(?= (?:del?|en|of|in|LAB|·)(?: |\b))/g, "IA", "AI"],
  [/\banthropic\b(?!"\s*:)/gi, "IA", "AI"],
  [/\bopenai\b(?!"\s*:)/gi, "IA alternativa", "alternative AI"],
  [/"exa"(?!\s*:)/g, '"búsquedas web"', '"web search"'],
  [/\bExa\b/g, "búsquedas web", "web search"],
  [/\bCloudflare(?: R2)?\b/g, "almacén externo", "off-site store"],
  [/\bSentry\b/g, "registro de errores", "error log"],
];

/** The console's answers about people and what is written to them: a name there is a person's. */
const PEOPLE =
  /^\/admin\/(?:users|customers|announcements|messages|support|payment-requests|coupons|privacy-requests)\b/;

const LINK = /https?:\/\/[^\s"'\\<>]+/g;
const PROVIDERS_LINK =
  /^https?:\/\/(?!media\.)(?:[\w-]+\.)*(?:api-(?:football|sports)|football[-]data|the-odds[-]api)\.[^),}\]]*/i;

/** `change` over the text between the links. A raw NUL holds each link's place: JSON never carries one. */
function betweenLinks(json: string, change: (text: string) => string): string {
  const links: string[] = [];
  const text = json.replace(LINK, (link) => {
    links.push(link.replace(PROVIDERS_LINK, "https://…"));
    return "\0";
  });
  return change(text)
    .split("\0")
    .map((part, i) => part + (links[i] ?? ""))
    .join("");
}

/** An answer of the API, still text, with every provider told by what it gives. */
export function ownWords(json: string, path: string): string {
  const owners = path.startsWith("/admin/") && !PEOPLE.test(path);
  if (!owners && !NAMED.test(json)) return json;
  const i = getLocale() === "es" ? 0 : 1;
  const say = (text: string, rules: readonly Rule[]) =>
    rules.reduce((t, [name, ...words]) => t.replace(name, words[i]!), text);
  return betweenLinks(json, (text) => {
    const versions = text.replace(MODEL, (_, level: string, major: string, minor?: string) => {
      const version = minor ? `${major}.${minor}` : major;
      return `${LEVEL[level.toLowerCase()]![i]!} ${version}`;
    });
    const said = say(versions, EVERYWHERE);
    return owners ? say(said, CONSOLE) : said;
  });
}

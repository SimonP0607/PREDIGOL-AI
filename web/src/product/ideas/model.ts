/**
 * What the page says of a pick that comes out of a match's reading (C-19, UX-581), from its answer and nothing else. The sentences come
 * written in both languages: here one is chosen and none is composed. A field without value brings its reason instead, and is not drawn.
 */
import type {
  IdeaLayer,
  IdeaMissing,
  IdeaPick,
  IdeaPicks,
  IdeaSentenceRole,
  IdeaWords,
} from "@/lib/api/v1/types_idea_picks";
import type { ResultStatus } from "@/lib/api/v1/types_records";
import { getLocale } from "@/lib/i18n";
import { localizeServerText } from "@/lib/i18n/format";
import { isCatalogueKey, marketName, selectionLabel } from "@/product/shared/markets";
import { t } from "./ideasText";

function isMissing(value: unknown): value is IdeaMissing {
  return typeof value === "object" && value !== null && "missing_reason" in value;
}

/** The value, or null when the answer says it has none. */
export function given<T>(value: T | IdeaMissing | null | undefined): T | null {
  return value === null || value === undefined || isMissing(value) ? null : (value as T);
}

/** A sentence in the page's language, through the guard of every text the server writes (AP-T02); null when it is not to be drawn. */
export function said(words: IdeaWords | null | undefined): string | null {
  if (!words) return null;
  return localizeServerText(getLocale() === "en" ? words.en : words.es);
}

const upper = (text: string) => text.charAt(0).toUpperCase() + text.slice(1);

/** «Gana Puerto Azul»: its words come as they go inside a sentence. */
export function selectionOf(pick: IdeaPick): string {
  return upper(said(pick.selection.label) ?? "");
}

/**
 * What the bookmakers call it, so that its reader finds it in one of them (UX-597): the market and, when the words of the pick are not the
 * market's - «Puerto Azul gana por dos goles o más», for «Puerto Azul −1,5» -, what to choose in it.
 */
export function listedAs(pick: IdeaPick): string {
  const { selection: chosen, match } = pick;
  const key = chosen.market_key;
  const market = marketName(key);
  const choice = selectionLabel(
    {
      market_key: key,
      selection: chosen.selection,
      line: chosen.line,
      home: match.home.name,
      away: match.away.name,
    },
    key === "BTTS", // «Sí», and not «Ambos marcan: Sí» after the name of the market
  );
  const own = selectionOf(pick);
  const same = own === choice || (isCatalogueKey(key) && own.startsWith(`${choice} `));
  return t(same ? "ideas.listed.market" : "ideas.listed.choice", { market, choice });
}

/** «Puerto Azul es superior». */
export function ideaOf(pick: Pick<IdeaPick, "idea">): string {
  return upper(said(pick.idea.label) ?? "");
}

/** Its sentences with these roles, in the order they come. */
export function sentences(pick: IdeaPick, ...roles: IdeaSentenceRole[]): string[] {
  return pick.text
    .filter((s) => roles.includes(s.role))
    .map((s) => said(s))
    .filter((s): s is string => s !== null);
}

/** Its sentence of what goes against it says that nothing was found: no reason came against it, and a risk would name what it rests on. */
export function nothingAgainst(pick: IdeaPick): boolean {
  return (
    pick.against.items.length === 0 &&
    pick.text.every((s) => s.role !== "against" || s.refs.length === 0)
  );
}

/** The order a reading is made in. */
const LAYERS: readonly IdeaLayer[] = ["formato", "en_juego", "llegada", "estadistica", "noticias"];

/** The parts of the reading its reasons come from, each once. */
export function layersOf(pick: IdeaPick): IdeaLayer[] {
  return LAYERS.filter((layer) => pick.reasons.some((r) => r.layer === layer));
}

/** Still a pick: neither changed for another nor withdrawn. */
export function standing(pick: IdeaPick): boolean {
  return pick.stands === "a_la_espera" || pick.stands === "confirmado";
}

/** How it ended, once its match did. */
export function resultOf(pick: IdeaPick) {
  const result = given(pick.result);
  if (!result || result.result === "pending") return null;
  return {
    status: result.result.toUpperCase() as ResultStatus,
    units: given(result.profit_units),
    score: given(result.score),
  };
}

/** The pick by its number, among the ones of the list and the ones under study. */
export function ideaPick(data: IdeaPicks | null | undefined, id: number): IdeaPick | null {
  return (
    [...(data?.picks.items ?? []), ...(data?.studied?.items ?? [])].find((p) => p.id === id) ?? null
  );
}

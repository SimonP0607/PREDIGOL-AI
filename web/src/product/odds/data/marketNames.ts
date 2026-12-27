/** A market in Cuotas, by its name and what it is about in one line: «Empate no válido · Eliges quién gana; si empatan, te devuelven…». Pure. */
import { t, translateOr } from "../oddsText";
import { marketTitle, parseMarketKey, subjectOf } from "./markets";
import type { OddsMarketInfo } from "./model";

type Info = Pick<OddsMarketInfo, "key" | "subject">;

/** The two whose name is a code or a slash everywhere else: «Quién gana», «Más o menos goles». */
const OWN: Readonly<Record<string, string>> = {
  "result.1x2": "oddspage.market.result",
  "goals.total": "oddspage.market.total",
};

export function marketNameOf(info: Info): string {
  const { base } = parseMarketKey(info.key);
  const own = OWN[base];
  const title = marketTitle(info);
  if (!own) return title;
  // the suffix the title adds: the team's («· Local»), the minutes' («· 0–15 min»)
  const at = title.indexOf(" · ");
  return `${t(own)}${at < 0 ? "" : title.slice(at)}`;
}

/** What is chosen in it, in one line; nothing for a market we have no words for. */
export function marketAbout(info: Info): string {
  const { base } = parseMarketKey(info.key);
  const subject = subjectOf(info);
  const team =
    subject === "home" || subject === "away" ? translateOr(`oddspage.aboutTeam.${base}`, "") : "";
  return team || translateOr(`oddspage.about.${base}`, "");
}

/** What a search finds it by: its name, and the other words a reader knows it by («1x2», «over», «goleador»). Never shown. */
export function marketWords(info: Info): string {
  return `${marketNameOf(info)} ${translateOr(`oddspage.also.${parseMarketKey(info.key).base}`, "")}`;
}

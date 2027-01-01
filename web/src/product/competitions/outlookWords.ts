/** The sentences of «Cómo termina» (UX-635): what the count says of a club on a line, and what the results already prove. */
import type { OutlookLine, OutlookShare } from "@/lib/api/v1/types_outlook";
import { getLocale } from "@/lib/i18n";
import { inSentence, isCup, markOf } from "./outlookModel";
import { t } from "./text";

export const labelOf = (line: OutlookLine): string =>
  line.label[getLocale() === "en" ? "en" : "es"];

/** «59 de cada 100», «más de 99 de cada 100». */
export function timesOf(x: OutlookShare): string {
  const { mark, n } = markOf(x);
  if (mark === "little") return t("competitions.outlook.times.little");
  if (mark === "nearly") return t("competitions.outlook.times.nearly");
  return t("competitions.outlook.times.of", { n: n ?? 0 });
}

/** «Arsenal sería campeón en 59 de cada 100»; of what the results already prove, that it is so. */
export function saying(team: string, line: OutlookLine, x: OutlookShare): string {
  const label = labelOf(line);
  const key =
    line.kind === "champion"
      ? "champion"
      : line.kind === "promotion" && line.by === "knockout"
        ? "promotion"
        : line.kind === "relegation" || line.kind === "eliminated"
          ? line.kind
          : isCup(label)
            ? "cup"
            : "zone";
  const values = { team, line: inSentence(line.kind, label), times: timesOf(x) };
  return t(`competitions.outlook.${x.decided === "in" ? "sure" : "say"}.${key}`, values);
}

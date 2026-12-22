/** What a player did in the match that made him stand out, in words (UX-373): «1 gol y 1 asistencia · 3 tiros, 2 a puerta». */
import type { PlayerHighlight } from "@/lib/api/v1/types_seasonplayers";
import { whatHeDid, type Did } from "./hubModel";
import { t } from "./hubText";

const word = (d: Did) => t(`playershub.highlights.${d.key}`, { count: d.n });

export function didText(e: PlayerHighlight): string {
  return whatHeDid(e)
    .map((group) =>
      group[0]?.key === "goals" && group[1]
        ? t("playershub.highlights.and", { a: word(group[0]), b: word(group[1]) })
        : group.map(word).join(", "),
    )
    .join(" · ");
}

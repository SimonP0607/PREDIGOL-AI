/**
 * What tells apart the teams level on points, in the words of the «Formato» tab, from the regulation's codes: «Diferencia de gol»,
 * «Partido de desempate, si decide algo», «Puntos entre los empatados, en la fase anterior».
 */
import { t } from "./text";

export function criterion(code: string): string {
  const [what = "", ...whens] = code.split(":");
  return whens.reduce(
    (said, when) => t(`competitions.format.criterionWhen.${when}`, { what: said }),
    t(`competitions.format.criterion.${what}`),
  );
}

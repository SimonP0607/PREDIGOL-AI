/** What the row of «Rachas» shares with the head of its table and with its tests (UX-522). */
import type { StreakAlso } from "@/lib/api/v1/types_streaks";
import { t } from "./text";

/** The columns at a desk: the head and every row share them. */
export const COLUMNS =
  "lg:grid lg:grid-cols-[minmax(0,1.15fr)_minmax(0,1.5fr)_minmax(0,1fr)_7.5rem_minmax(0,1fr)_1.25rem] lg:items-center lg:gap-5";

/** «4 seguidos marcando en el primer tiempo y 5 partidos sin perder». */
export function alsoText(more: readonly StreakAlso[]): string {
  const said = more.map((r) => `${r.count} ${t(`streaks.kind.${r.key}`)}`);
  return said.length < 2
    ? (said[0] ?? "")
    : `${said.slice(0, -1).join(", ")}${t("streaks.alsoJoin")}${said[said.length - 1]}`;
}

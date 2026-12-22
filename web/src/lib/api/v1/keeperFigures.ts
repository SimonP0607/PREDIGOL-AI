/**
 * A goalkeeper's goals conceded and share of saves, held back while C-13 counts them wrong (UX-355).
 *
 * The provider leaves the goals a goalkeeper let in empty on most sheets of this season, also when his team lost, and `player-agg-v2`
 * reads that as a 0: «100 % de paradas» after a 3-3. A figure that may be false is not shown. The next version of that calculation reads
 * them from the score, as his matches already do, and then this changes nothing.
 */
import { present } from "./types_intelligence";
import type { StatsProfile } from "./types_stats";

const COUNTED_WRONG = "player-agg-v2";
const HELD: ReadonlySet<string> = new Set(["goals_conceded", "save_pct"]);

/** The answer without those two figures where they were counted wrong. It changes the answer itself. */
export function keeperFiguresHeld<T extends { data: StatsProfile }>(answer: T): T {
  for (const e of answer.data?.entities ?? []) {
    const body = e.calc_version === COUNTED_WRONG ? present(e.player) : null;
    if (!body) continue;
    body.figures = body.figures.filter((f) => !HELD.has(f.key));
    for (const m of body.last5) m.values = m.values.filter((v) => !HELD.has(v.key));
  }
  return answer;
}

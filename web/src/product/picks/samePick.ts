/**
 * The same selection in the day's set and in the lists under it (UX-510). Not by `pick_id`: every pass that finds a selection again
 * writes a new pick, so the set keeps the number it was chosen with and the lists bring the last one.
 */
import type { PickCard, StartedPick } from "@/lib/api/v1/types_product";
import type { DailyItem } from "@/lib/api/v1/types_records";

interface Selection {
  market_key: string;
  selection: string;
  line: string | number | null;
}

const key = (fixture: number, s: Selection) =>
  `${fixture}|${s.market_key}|${s.selection}|${Number(s.line ?? 0)}`;

export const keyOfItem = (i: DailyItem): string => key(i.match.fixture_id, i);

export const keyOfPick = (p: PickCard | StartedPick): string => key(p.fixture_id, p);

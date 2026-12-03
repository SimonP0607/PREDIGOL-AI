/** A parlay as plain text, to paste into a message: what PrediGol recorded, nothing added (UX-279). */
import { formatOdds } from "@/lib/i18n/format";
import { formatKickoff } from "@/lib/time";
import type { ParlayRecord, RecordKind } from "@/lib/api/v1/types_records";
import { legLabel, viewOfRecord } from "./legs";
import { parlayTitle } from "./parlayText";
import { t } from "./moreText";

export function parlayCopyText(parlay: ParlayRecord, kind: RecordKind): string {
  const lines = parlay.legs.map((leg) => {
    const view = viewOfRecord(leg);
    const m = leg.match;
    return `${leg.leg_no}. ${legLabel(view)} — ${m.home.name} – ${m.away.name} (${formatKickoff(m.kickoff_at)}) @ ${formatOdds(leg.odds)}`;
  });
  const combined = t("parlaysmore.copy.combined", { odds: formatOdds(parlay.combined_odds) });
  return [parlayTitle(kind), ...lines, combined].join("\n");
}

import type { DailyItem } from "@/lib/api/v1/types_records";
import { localizeServerText } from "@/lib/i18n/format";

/**
 * The review's own lines of why, when a decision a reader may see has them: its first positive and its first risk. There is no
 * generic sentence any more («PrediGol ve este resultado más probable que el mercado» repeated the two figures and explained
 * nothing): without a review the card asks the pick's explanation for the reading's facts, or says there are none yet.
 * There is no «Nivel» either (plan PICKS, D4).
 */
export function whyLines(item: DailyItem): { positive: string | null; risk: string | null } {
  // AP-K05: each line passes the guard of the server's texts (AP-T02: no rumour, no other script, decimals in the reader's
  // format), and a positive that only repeats the two figures already on the card's line («Modelo 73.7 % frente a mercado
  // 66.6 %») is not drawn a second time: the rule's sentence takes its place.
  const positive = item.ai?.decision ? readerLine(item.ai.positives?.[0]) : null;
  const risk = item.ai?.decision ? readerLine(item.ai.risks?.[0]) : null;
  return { positive: positive && !restatesFigures(positive) ? positive : null, risk };
}

function readerLine(text: string | undefined): string | null {
  return localizeServerText(text);
}

/** A sentence with two percentages or more is the figures again, not a reason. */
export function restatesFigures(text: string): boolean {
  return (text.match(/\d+(?:[.,]\d+)?\s?%/g) ?? []).length >= 2;
}

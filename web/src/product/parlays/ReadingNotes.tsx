/**
 * What a parlay born from the readings of its matches says of itself (IA-726), under how likely it is: the house it is made in - or, of two
 * things of one match, what that house pays for both together, which is not what multiplying them says -; which selection fails first and
 * how many of the ones lost fall by one alone; and, in the owner's view, the unit it would carry.
 */
import type { ParlayRecord } from "@/lib/api/v1/types_records";
import { t } from "@/lib/i18n";
import { fmtPct, formatOdds, localDecimalText } from "@/lib/i18n/format";
import { numbers } from "@/product/records/slipCheck";

/** The lines, in the words of the builder and of Mi parlay. Once it ended, which one was the hardest says nothing. */
export function readingNotes(parlay: ParlayRecord, over = false): string[] {
  const r = parlay.reading;
  if (!r) return [];
  const multiplied = parlay.legs.reduce((total, leg) => total * Number(leg.odds), 1);
  const house =
    r.size === "dos_cosas"
      ? t("records.slip.together.sold", {
          legs: numbers(parlay.legs.map((leg) => leg.leg_no)),
          odds: formatOdds(parlay.combined_odds),
          house: r.bookmaker,
          multiplied: formatOdds(multiplied),
        })
      : t("parlays.builder.result.why.reading.house", { book: r.bookmaker });
  const hardest =
    over || r.hardest_leg === null || r.falls_by_one === null
      ? []
      : [
          t("parlays.builder.result.why.reading.hardest", {
            n: r.hardest_leg,
            share: fmtPct(r.falls_by_one, 0),
          }),
        ];
  const units = r.units
    ? [t("parlays.reading.units", { units: localDecimalText(String(Number(r.units))) })]
    : [];
  return [house, ...hardest, ...units];
}

export function ReadingNotes({ parlay, over }: { parlay: ParlayRecord; over: boolean }) {
  const lines = readingNotes(parlay, over);
  if (lines.length === 0) return null;
  return (
    <ul className="space-y-1 text-caption text-muted-foreground" data-testid="parlay-reading-notes">
      {lines.map((line) => (
        <li key={line}>{line}</li>
      ))}
    </ul>
  );
}

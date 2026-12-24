/**
 * The reading of a match for a reader who sees no price, pick or parlay («solo fútbol» or a pause, PM-14-07; UX-456): its football and
 * PrediGol's forecast, whole, without the market's probabilities, a pick's value or «Mercados a mirar».
 */
import type { MatchReading, NarrativeSection, ReadingFact } from "@/lib/api/v1/types_reading";

const PRICED = /^(?:market|value)_/;

function told(facts: readonly ReadingFact[]): ReadingFact[] {
  return facts.flatMap((fact) => {
    if (PRICED.test(fact.code)) return [];
    // «No pudimos comprobar: las cuotas y las bajas.»: the absences alone
    const blocks = fact.params["blocks"];
    if (!Array.isArray(blocks) || !blocks.includes("market")) return [fact];
    const left = blocks.filter((b) => b !== "market");
    return left.length ? [{ ...fact, params: { ...fact.params, blocks: left } }] : [];
  });
}

const withoutMarkets = (sections: readonly NarrativeSection[]): NarrativeSection[] =>
  sections.filter((s) => s.key !== "markets");

export function footballOnly(reading: MatchReading): MatchReading {
  const { narrative } = reading;
  return {
    ...reading,
    sections: reading.sections
      .filter((s) => s.key !== "market" && s.key !== "value")
      .map((s) => ({ ...s, facts: told(s.facts) })),
    ...(narrative && {
      narrative: {
        ...narrative,
        es: withoutMarkets(narrative.es),
        en: withoutMarkets(narrative.en),
      },
    }),
  };
}

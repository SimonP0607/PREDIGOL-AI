/**
 * The chip «Cobertura X» of the Match Center's head (plan PM, lámina I04; UX-243): the level C-16 gives the competition the match is
 * in, written as the competition's own page writes it (B* / C* without odds), so a reader knows from the first screen how much of the
 * match PrediGol has. It only says what C-16 says: nothing here decides a level, and it draws nothing while the matrix is off
 * (`FBI_AVAILABILITY`), while the match's coverage is off (`FBI_MATCH_COVERAGE`) or while C-16 has not answered.
 */
import { useQuery } from "@tanstack/react-query";
import type { CompetitionAvailability } from "@/lib/api/v1/types_availability";
import { useAvailabilityOn, useMatchVizSwitches } from "@/lib/auth/AuthProvider";
import { useHold } from "@/lib/useHold";
import { competitionApi } from "@/product/competitions/api";
import { CoverageChip } from "@/product/shared/CoverageLevel";
import { SkeletonBlock } from "@/product/shared/States";

const ROW = "relative flex flex-wrap items-center gap-2 px-4 pt-1.5 sm:px-5";

/** The chip of a competition's C-16 summary; nothing when C-16 has none. */
export function CoverageChipOf({ summary }: { summary: CompetitionAvailability | null }) {
  if (!summary) return null;
  return (
    <div className={ROW} data-testid="match-coverage-chip">
      <CoverageChip level={summary.summary} label={summary.summary_label} />
    </div>
  );
}

/** Reads the competition's summary (one request, the competition page's own) and draws the chip; off, it asks nothing. */
export function MatchCoverageChip({ competitionId }: { competitionId: number }) {
  const availabilityOn = useAvailabilityOn();
  const { coverage } = useMatchVizSwitches();
  const on = availabilityOn && coverage;
  const q = useQuery({
    ...competitionApi.availability(String(competitionId)),
    enabled: on,
    retry: false,
  });
  // its place is kept while C-16 is asked, so the teams under it do not move when it comes (UX-488)
  const asking = useHold(on && q.isPending, String(competitionId));
  if (!on) return null;
  if (asking)
    return (
      <div className={ROW}>
        <SkeletonBlock className="h-6 w-40 rounded-full" />
      </div>
    );
  return <CoverageChipOf summary={q.data?.data.competitions[0] ?? null} />;
}

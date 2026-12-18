/**
 * The difficulty of a team's coming matches, as the profile asks for it (plan PM, PM-08-05; BE-123; UX-332): nothing while
 * FBI_SCHEDULE_DIFFICULTY is off (the query is not even made), nothing until the API answers and nothing it does not let us draw.
 */
import { useQuery } from "@tanstack/react-query";
import { live } from "@/lib/api/v1/queries";
import { usePmReaderSwitches } from "@/lib/auth/AuthProvider";
import { difficultyToShow, type DifficultyView } from "./scheduleDifficulty";
import { t } from "./difficultyText";

export function useScheduleDifficulty(teamId: number, active = true): DifficultyView | null {
  const { scheduleDifficulty } = usePmReaderSwitches();
  const q = useQuery({
    ...live.teamScheduleDifficulty(String(teamId)),
    enabled: scheduleDifficulty && active,
  });
  if (!scheduleDifficulty) return null;
  return difficultyToShow(q.data);
}

/** «Próximos 5 · 60 días» beside the section's title. */
export function difficultyWindow(v: DifficultyView): string {
  return t("difficulty.window", { count: v.data.rivals.length });
}

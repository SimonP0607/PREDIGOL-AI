/**
 * A coverage level of `coverage-levels-v1` (C-16) as a tag, in the owner's console of the matrix (UX-174). Its letter is always written -
 * the colour never says it alone - and its meaning goes to a screen reader and a tap. The level measures the data PrediGol has, not the
 * quality of a league: since UX-511 no page of a reader shows it.
 */
import { StatusBadge, type BadgeTone } from "@/components/primitives/StatusBadge";
import type { CoverageLevel } from "@/lib/api/v1/types_availability";
import { t } from "./availabilityText";

export const LEVEL_TONE: Record<CoverageLevel, BadgeTone> = {
  A: "positive",
  B: "brand",
  C: "warning",
  D: "negative",
  MI: "neutral",
};

/** A level as a tag: its letter, and «Nivel C: cobertura parcial» for a screen reader and on hover. */
export function LevelBadge({ level }: { level: CoverageLevel }) {
  return (
    <span title={t(`availability.level.${level}`)}>
      <StatusBadge tone={LEVEL_TONE[level]} dot={false} className="numeric min-w-8 justify-center">
        <span aria-hidden>{level}</span>
        <span className="sr-only">
          {t("availability.level.label", {
            level,
            meaning: t(`availability.level.${level}`),
          })}
        </span>
      </StatusBadge>
    </span>
  );
}

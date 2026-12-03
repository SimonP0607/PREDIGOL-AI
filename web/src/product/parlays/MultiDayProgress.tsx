/**
 * How far a multi-day parlay is (sheet L02): «Va 1 de 3», a bar with a segment for each selection - filled once it is decided -
 * and the day it closes while one is still to be played. Read from the legs' own state; nothing is projected.
 */
import { cn } from "@/lib/utils";
import { formatDate } from "@/lib/time";
import type { ParlayRecord } from "@/lib/api/v1/types_records";
import { countLegs } from "@/product/records/model";
import { t } from "./moreText";

export function MultiDayProgress({ parlay }: { parlay: ParlayRecord }) {
  const total = parlay.legs.length;
  if (total < 2) return null;
  const counts = countLegs(parlay.legs);
  const done = total - counts.pending;
  const last = parlay.legs.reduce<string | null>(
    (acc, l) => (acc === null || l.match.kickoff_at > acc ? l.match.kickoff_at : acc),
    null,
  );
  return (
    <div className="flex flex-col items-end gap-1" data-testid="parlay-progress">
      <span className="numeric text-caption text-muted-foreground">
        {t("parlaysmore.progress", { done, total })}
      </span>
      <div className="flex w-24 gap-0.5" aria-hidden>
        {parlay.legs.map((leg, i) => {
          const decided = leg.status !== "PENDING";
          return (
            <i
              key={leg.leg_no ?? i}
              className={cn("h-2 flex-1 rounded-full", decided ? "bg-primary" : "bg-foreground/20")}
            />
          );
        })}
      </div>
      {counts.pending > 0 && last ? (
        <span className="text-label text-subtle-foreground">
          {t("parlaysmore.closes", { day: formatDate(last) })}
        </span>
      ) : null}
    </div>
  );
}

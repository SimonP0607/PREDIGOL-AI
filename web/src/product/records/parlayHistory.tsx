/**
 * How the reader's parlays stand (sheet L05, UX-148; Mis picks, UX-512): which are over, the day each was saved, and its selections counted
 * and drawn. Everything is read from what the API answered (GET /me/parlays).
 */
import { cn } from "@/lib/utils";
import type { UserParlay, UserParlayLeg } from "@/lib/api/v1/types_records";
import { dayKey } from "@/lib/time";

/** The selections of a parlay, the reader's or PrediGol's, by how each ended. */
export type WithLegs = { legs: ReadonlyArray<Pick<UserParlayLeg, "leg_no" | "status">> };

const SETTLED = new Set(["WON", "LOST", "VOID", "PARTIAL_VOID"]);

export function isSettled(p: Pick<UserParlay, "status">): boolean {
  return SETTLED.has(p.status);
}

/** The parlays under the product day they were saved, newest first (the API's order is kept inside a day). */
export function parlaysByDay(
  list: readonly UserParlay[],
): { day: string; at: string; parlays: UserParlay[] }[] {
  const out: { day: string; at: string; parlays: UserParlay[] }[] = [];
  for (const p of list) {
    const day = dayKey(p.created_at);
    const last = out[out.length - 1];
    if (last && last.day === day) last.parlays.push(p);
    else out.push({ day, at: p.created_at, parlays: [p] });
  }
  return out;
}

export type LegEnd = "won" | "lost" | "back" | "open";

/** How a leg ended: won or lost (a half counts as its whole), given back - a push, a void - or still to play. */
export function legEnd(status: UserParlay["legs"][number]["status"]): LegEnd {
  if (status === "PENDING") return "open";
  if (status === "LOSS" || status === "HALF_LOSS") return "lost";
  return status === "PUSH" || status === "VOID" ? "back" : "won";
}

const LEG_TONE: Record<LegEnd, string> = {
  won: "bg-positive",
  lost: "bg-negative",
  back: "bg-info",
  open: "bg-elevated",
};

/** How the legs stand. A leg given back is neither right nor missed: it counted as right until UX-479. */
export function legTally(p: WithLegs): Record<LegEnd | "total", number> {
  const tally = { won: 0, lost: 0, back: 0, open: 0, total: p.legs.length };
  for (const l of p.legs) tally[legEnd(l.status)] += 1;
  return tally;
}

/** One segment per selection, in its state: a drawing of what the line beside it says in words. */
export function LegBars({
  parlay,
  className,
}: {
  parlay: WithLegs;
  className?: string | undefined;
}) {
  return (
    <span aria-hidden className={cn("flex gap-1", className)} data-testid="my-parlay-progress">
      {parlay.legs.map((l) => (
        <span
          key={l.leg_no}
          className={cn("h-1.5 max-w-7 flex-1 rounded-full", LEG_TONE[legEnd(l.status)])}
        />
      ))}
    </span>
  );
}

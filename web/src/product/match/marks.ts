/** The marks of each player beside his name in the line-ups: goals, cards and the minute he came on or went off. Pure. */
import type { MatchEvent } from "@/lib/api/v1/types_center";
import { eventKind, minuteText } from "./model";

export interface PlayerMarks {
  goals: number;
  ownGoals: number;
  yellow: boolean;
  red: boolean;
  subIn: string | null;
  subOut: string | null;
}

/** Goals, cards and substitutions per player, from the events that name him by id; a substitution names two (UX-413). */
export function marksByPlayer(events: readonly MatchEvent[]): Map<number, PlayerMarks> {
  const out = new Map<number, PlayerMarks>();
  const get = (id: number) => {
    const m = out.get(id) ?? {
      goals: 0,
      ownGoals: 0,
      yellow: false,
      red: false,
      subIn: null,
      subOut: null,
    };
    out.set(id, m);
    return m;
  };
  for (const e of events) {
    const kind = eventKind(e);
    if (kind === "sub") {
      const at = minuteText(e.minute, e.extra_minute);
      if (e.player_id !== null) get(e.player_id).subOut = at;
      if (e.assist_id != null) get(e.assist_id).subIn = at;
      continue;
    }
    if (e.player_id === null) continue;
    const m = get(e.player_id);
    if (kind === "goal" || kind === "penalty") m.goals += 1;
    else if (kind === "ownGoal") m.ownGoals += 1;
    else if (kind === "yellow") m.yellow = true;
    else if (kind === "red" || kind === "secondYellow") m.red = true;
  }
  return out;
}

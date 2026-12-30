/** GET /me/push for the tests of the notices (UX-594): two devices, «Lo importante» and two teams, one of them with its own choice. */
import type { PushCategories, PushState } from "@/lib/api/v1/types_push";

/** What «Lo importante» turns on, as the server says it (fbi.customer.push.IMPORTANT). */
export const IMPORTANT: PushCategories = {
  lineup: true,
  start: false,
  goals: true,
  reds: true,
  half: false,
  end: true,
  story: false,
  saved_goals: true,
  result: true,
  picks: true,
  pools: true,
  challenge: false,
  digest: false,
  account: true,
};

export function pushState(patch: Partial<PushState> = {}): PushState {
  return {
    available: true,
    public_key: "BPublicKey",
    devices: [
      {
        id: 41,
        family: "chrome",
        system: "android",
        installed: true,
        created_at: "2026-12-20T12:00:00Z",
        last_ok_at: "2026-12-29T14:02:00Z",
      },
      {
        id: 7,
        family: "safari",
        system: "ios",
        installed: true,
        created_at: "2026-12-21T12:00:00Z",
        last_ok_at: null,
      },
    ],
    level: "important",
    categories: IMPORTANT,
    teams: [
      { team_id: 1, mode: "profile", topics: ["lineup", "goals", "reds", "end"] },
      { team_id: 2, mode: "own", topics: ["goals", "end"] },
      { team_id: 3, mode: "none", topics: [] },
    ],
    quiet_start: "22:00",
    quiet_end: "07:00",
    ...patch,
  };
}

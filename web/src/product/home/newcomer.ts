/**
 * «Primeros pasos» (UX-640): what somebody who has just opened their account still has to do for PrediGol to be theirs, one at a time and
 * in this order, while their free days last. The welcome asks for the leagues and ends at Inicio; what makes them come back - their team,
 * its goals on their phone, a match read from the inside, the score pool with their friends - was for them to find.
 *
 *   team      no team of their own yet (the welcome ticks leagues, never a team)
 *   notices   this device can tell them about that team's goals and does not; on an iPhone, PrediGol has to be installed first
 *   match     they have not opened a match in this browser
 *   pool      they have not opened «La polla» in this browser
 *
 * A step goes when it is done or with «Ahora no», and the rest follow; the cross puts them all away. Kept in this browser only: it is a help,
 * never state that matters. Pure but for what it reads and keeps there.
 */
import type { MembershipSummary } from "@/lib/api/v1/types_membership";
import { pushSupport, rememberedDevice } from "@/lib/push";

export type StepKey = "team" | "notices" | "match" | "pool";
export const STEPS: readonly StepKey[] = ["team", "notices", "match", "pool"];

/** This browser for the notices: it receives them, it can be asked, it must be installed first, or there is nothing to do. */
export type NoticesHere = "on" | "ask" | "install" | "cannot";

const KEY = "predigol.first";
type Store = Pick<Storage, "getItem" | "setItem"> | null;

function storage(): Store {
  try {
    return typeof window === "undefined" ? null : window.localStorage;
  } catch {
    return null;
  }
}

/** The steps done, or left with «Ahora no», in this browser. */
export function keptSteps(store: Store = storage()): ReadonlySet<StepKey> {
  try {
    const raw: unknown = JSON.parse(store?.getItem(KEY) ?? "[]");
    return new Set(Array.isArray(raw) ? STEPS.filter((s) => raw.includes(s)) : []);
  } catch {
    return new Set();
  }
}

export function keepSteps(
  steps: readonly StepKey[],
  store: Store = storage(),
): ReadonlySet<StepKey> {
  const before = keptSteps(store);
  if (steps.every((s) => before.has(s))) return before;
  const kept = new Set([...before, ...steps]);
  try {
    store?.setItem(KEY, JSON.stringify(STEPS.filter((s) => kept.has(s))));
  } catch {
    // storage refused: it holds for this visit
  }
  return kept;
}

/** What this browser is, known at once: the card is drawn with the page and never pushes it down afterwards. */
export function noticesHere(): NoticesHere {
  const support = pushSupport();
  if (support === "needs_install") return "install";
  if (support === "unsupported" || Notification.permission === "denied") return "cannot";
  return rememberedDevice() ? "on" : "ask";
}

/** In their free days. Once these are over, in the three days that are left to pay, the page is about that. */
export function inFreeDays(m: MembershipSummary | null | undefined): boolean {
  return m?.kind === "trial" && (m.state === "trial" || m.state === "expiring");
}

export interface StepFacts {
  /** They follow a team of their own, not a suggested one. */
  team: boolean;
  notices: NoticesHere;
  /** There is a match to propose. */
  match: boolean;
  kept: ReadonlySet<StepKey>;
}

export interface Steps {
  /** The one to show, or null: nothing is left. */
  now: StepKey | null;
  /** Its place, and how many there are for them: a browser that cannot have notices has one fewer. */
  at: number;
  total: number;
}

export function stepsOf(f: StepFacts): Steps {
  const theirs = STEPS.filter((s) => s !== "notices" || f.notices !== "cannot");
  const left = theirs.filter((s) => {
    if (f.kept.has(s)) return false;
    if (s === "team") return !f.team;
    // «¿Te avisamos de los goles de Junior?»: without a team there is nothing to ask
    if (s === "notices") return f.team && f.notices !== "on";
    return s !== "match" || f.match;
  });
  const now = left[0] ?? null;
  return { now, at: now ? theirs.indexOf(now) + 1 : theirs.length, total: theirs.length };
}

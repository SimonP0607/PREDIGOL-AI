/**
 * What the guide of Perfil says (plan UX-053, section 6; UX-515): only what exists for this account. Four steps, one per thing a
 * reader comes for - the account and its membership, what they follow, the notices, and their data with the help -, built from
 * what the API already says is there (the weekly summary, the membership, «solo fútbol»), so the guide never names something that
 * is off. Pure: the facts come in, catalog keys go out.
 */
export interface ProfileFacts {
  /** The weekly summary by e-mail can reach this reader (the API lists its purpose). */
  digest: boolean;
  /** The account has a membership (the owner's has none). */
  membership: boolean;
  /** The owner opened «solo fútbol» and the pause. */
  wellbeing: boolean;
}

export const PROFILE_STEPS = ["account", "football", "notifications", "last"] as const;
export type ProfileStep = (typeof PROFILE_STEPS)[number];

const K = "guides.profile";

/** The title of a step. */
export function profileTitle(step: string): string {
  return `${K}.${step}.title`;
}

/** The catalog keys of the text of a step, in the order they are read. */
export function profileParts(step: string, f: ProfileFacts): string[] {
  const parts: string[] = [`${K}.${step}.body`];
  if (step === "account" && f.membership) parts.push(`${K}.account.membership`);
  if (step === "notifications" && f.digest) parts.push(`${K}.notifications.digest`);
  if (step === "last") {
    if (f.wellbeing) parts.push(`${K}.last.wellbeing`);
    parts.push(`${K}.last.help`);
  }
  return parts;
}

/**
 * The two words of the families that PrediGol Intelligence already has, verdict and state. Apart from `familiesText.ts`, which the
 * match page reads too: a reader does not download the console's words with it (UX-349).
 */
import { translateOr } from "./texts/intel";

export function verdictName(verdict: string): string {
  return translateOr(`intel.codes.verdict.${verdict}`, verdict);
}

export function stateName(state: string): string {
  return translateOr(`intel.state.${state}`, state);
}

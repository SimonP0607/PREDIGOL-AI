/**
 * Where a detail opens (plan UX, A3): a finger, or a screen too narrow for a card beside what was tapped, gets a sheet from the bottom;
 * the rest, a card. Asked on the tap itself, so the server and the browser draw the same markup.
 */
export const SHEET_QUERY = "(pointer: coarse), (max-width: 639px)";

export function wantsSheet(): boolean {
  return typeof window !== "undefined" && !!window.matchMedia?.(SHEET_QUERY).matches;
}

/**
 * The newest entry of Novedades, apart from the list (UX-446): «Más» marks it on every page, so every visit downloads this
 * line and not the entries with their words, which travel with the page. A test checks it is the first of the list.
 */
export const LATEST_UPDATE: string = "2026-12-26-se-cumplen-nuestros-porcentajes";

/** Whether «Más» marks Novedades: there is an entry the reader has not seen - the newest is not the last one they saw. */
export function hasUnread(
  lastSeen: string | null | undefined,
  latest: string | null = LATEST_UPDATE,
): boolean {
  if (!latest) return false;
  return lastSeen !== latest;
}

/**
 * The picks that come out of a match's reading (C-19, UX-581) are numbered from here on: they are not rows of the picks' table, so what
 * the others are asked about by their number (`/picks/{id}/explanation`, «Guardar» with its pick) has no answer for them.
 */
export const FIRST_IDEA_PICK = 1_000_000_000_000;

export function isIdeaPick(id: number | null | undefined): id is number {
  return typeof id === "number" && id >= FIRST_IDEA_PICK;
}

/** The number the picks' table knows a pick by; one of a reading has none there, so its selection is saved as any other of the match. */
export function tablePickId(id: number | null | undefined): number | null {
  return id === null || id === undefined || isIdeaPick(id) ? null : id;
}

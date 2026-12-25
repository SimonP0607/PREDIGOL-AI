/** The system's own sheet to share a link (FE-013). */

/** It is offered where a finger holds the screen; a desktop browser that has one opens a window for it. */
export function hasSheet(): boolean {
  return (
    typeof navigator.share === "function" && window.matchMedia("(pointer: coarse)").matches === true
  );
}

/** Did the sheet open? One the reader closes did: nothing was shared, and nothing says it was. */
export async function inSheet(what: ShareData): Promise<boolean> {
  try {
    await navigator.share(what);
    return true;
  } catch (e) {
    return e instanceof DOMException && e.name === "AbortError";
  }
}

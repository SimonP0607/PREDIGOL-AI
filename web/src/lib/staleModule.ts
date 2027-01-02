/**
 * A page that asks for a script the server no longer has (closing plan 5.3): after a deploy, an open tab holds the old
 * version's file names. The browser says so in a few ways; this knows them, and the one event the page raises when a
 * reload alone did not mend it, so that an offer to reload can be shown.
 */
const STALE =
  /failed to fetch dynamically imported module|error loading dynamically imported module|importing a module script failed|unable to preload css|loading (css )?chunk [\w-]+ failed|failed to load module script/i;

export const STALE_EVENT = "predigol:stale-module";

export function isStaleModuleError(error: unknown): boolean {
  if (error instanceof Error) return error.name === "ChunkLoadError" || STALE.test(error.message);
  return typeof error === "string" && STALE.test(error);
}

const AGAIN_AFTER_MS = 400;
let again = 0;
let reloading = false;

/** The page is being loaded again (src/lib/pwa.ts): until the new one is here, a part that could not be drawn for that is not a fault. */
export function noteReloading(on = true): void {
  reloading = on;
}

export function isReloading(): boolean {
  return reloading;
}

/** Whether a piece is being asked for with a second chance: its first failure is not a reason to reload the page (src/lib/pwa.ts). */
export function hasSecondChance(): boolean {
  return again > 0;
}

/** Asks for a piece nobody is waiting for (UX-614): one that does not come changes nothing on the screen. Whether it came. */
export async function quietly(ask: () => Promise<unknown> | undefined): Promise<boolean> {
  again += 1;
  try {
    await ask();
    return true;
  } catch {
    return false;
  } finally {
    again -= 1;
  }
}

/** The browser says it has no connection. */
function offline(): boolean {
  return typeof window !== "undefined" && window.navigator?.onLine === false;
}

/**
 * Asks for a piece of the app and, if it does not arrive, once more a moment later (UX-372): a hiccup of the server or of the
 * network is over by then, and the reader keeps the page as it was. The second failure is the real one: after a deploy the file is
 * no longer there, and the page reloads as before. Without a connection no piece can come, and loading the page again would put «Sin
 * conexión» in the place of what they are reading: it waits for the connection and has its two chances then (UX-644).
 */
export async function askTwice<T>(ask: () => Promise<T>, wait = AGAIN_AFTER_MS): Promise<T> {
  again += 1;
  try {
    return await ask();
  } catch (error) {
    if (!isStaleModuleError(error)) throw error;
  } finally {
    again -= 1;
  }
  await new Promise((done) => setTimeout(done, wait));
  if (offline()) {
    await new Promise((back) => window.addEventListener("online", back, { once: true }));
    return askTwice(ask, wait);
  }
  const piece = await ask();
  // nothing came and nobody complained: the page is about to reload (src/lib/pwa.ts), and what is on the screen stays until then
  return piece === undefined ? new Promise<never>(() => undefined) : piece;
}

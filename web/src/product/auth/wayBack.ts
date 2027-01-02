/**
 * Where a person was going when they had no account yet - a friend's «polla», a match somebody sent them -, kept on this device while they
 * open one (UX-632): the link that confirms it arrives by e-mail, and it used to leave them at Inicio, with what they came for lost.
 */
import { isAccountPath } from "./accountPaths";

const KEY = "predigol.wayBack";
/** The link of the e-mail lasts a day; with the time it takes to read it. */
const LASTS = 36 * 3_600_000;

/** A page of this site and not one of signing in or of the account itself; anything else is nowhere to go. */
export function wayOf(path: string | null | undefined): string | null {
  if (!path || !path.startsWith("/") || /^\/[/\\]/.test(path)) return null;
  const page = path.replace(/[?#].*$/, "");
  return page === "/" || page === "/home" || page === "/login" || isAccountPath(page) ? null : path;
}

/** The address of the registration that remembers it. */
export function registerPath(next: string | null | undefined): string {
  const way = wayOf(next);
  return way ? `/register?next=${encodeURIComponent(way)}` : "/register";
}

export function keepWay(path: string | null | undefined, now = Date.now()): void {
  try {
    const way = wayOf(path);
    if (way) localStorage.setItem(KEY, JSON.stringify({ way, at: now }));
    else localStorage.removeItem(KEY);
  } catch {
    // a browser that keeps nothing: they start at Inicio, as until now
  }
}

/** Once: the next account opened on this device goes its own way. */
export function takeWay(now = Date.now()): string | null {
  try {
    const kept = JSON.parse(localStorage.getItem(KEY) ?? "null") as {
      way?: unknown;
      at?: unknown;
    } | null;
    localStorage.removeItem(KEY);
    if (typeof kept?.at !== "number" || now - kept.at > LASTS) return null;
    return typeof kept.way === "string" ? wayOf(kept.way) : null;
  } catch {
    return null;
  }
}

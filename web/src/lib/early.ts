/**
 * What a page shows is asked for by the page itself, while its scripts are still on their way (UX-609).
 *
 * A visit was a queue: the page, then its scripts, then who is reading, and only then what the page shows. On an ordinary phone the first
 * match of Inicio came five seconds after the tap; on a desk with every file already kept, three and a half, most of it waiting in line. A
 * short script in the document's head asks at once for who is reading and for the first answers of that page, and the app takes them when it
 * starts instead of asking for them then (`takeEarly`, in lib/api/v1/client.ts).
 *
 * Only reads, the same ones the page makes, letter by letter (the list is in earlyScript.ts, and early.test.ts holds them together). Each is
 * taken once; one that did not arrive, or that nobody took in time, is asked for again as always. Where nobody has signed in, only who is
 * reading is asked for.
 *
 * From inside the app, the same list serves the first page of each kind (UX-614): its first answers are asked for while its code comes.
 */

/**
 * "1" on a browser where somebody is signed in, and nothing else of theirs: the session itself is a cookie no script can read. "0" while they
 * are and the product is not open to them (`opensFor`). Nothing where nobody is: the page sends them to the sign-in at once (UX-619).
 */
export const READER_KEY = "predigol.reader";
/** What was asked for this long ago is not used: the tab slept. */
const FRESH_MS = 20_000;

interface Early {
  at: number;
  asked: Record<string, Promise<Response | null> | undefined>;
  /** Asks for the first answers of the page at an address of ours. */
  open?: (address: string, inside: boolean) => void;
}
const left = () => (globalThis as { __early?: Early }).__early;

/**
 * The answer the page asked for before the app was here, once; nothing when it did not, when it is old, when it did not arrive or when it
 * was a refusal: something may have changed since (a text accepted, a step of signing in), so that one is asked again. That nobody is
 * signed in is an answer, and that no account can be opened today is another (UX-648).
 */
export async function takeEarly(address: string): Promise<Response | null> {
  const early = left();
  const asked = early?.asked[address];
  if (!early || !asked) return null;
  delete early.asked[address];
  if (Date.now() - early.at > FRESH_MS) return null;
  const answer = await asked;
  const said =
    address.endsWith("/auth/me") ||
    (answer?.status === 404 && address.includes("/auth/signup/consents"));
  return answer && (answer.ok || said) ? answer : null;
}

/** For a page the reader goes to and whose code is not here yet (nextPages.ts): its first answers come at the same time. */
export function askMeanwhile(address: string): void {
  left()?.open?.(address, true);
}

/** Somebody signs in or out: what was asked for until now was somebody else's. */
export function forgetEarly(): void {
  const early = left();
  if (early) early.asked = {};
}

/**
 * Whether the product opens for whoever is signed in: not while a consent is owed nor with the membership over, when the server refuses every
 * one of its answers (UX-615). Asked for ahead, they were five refusals on a new account's first page.
 */
export function opensFor(
  user:
    | { consents_due?: string[] | undefined; membership?: { limited: boolean } | null | undefined }
    | null
    | undefined,
): boolean {
  return Boolean(user) && !user?.consents_due?.length && user?.membership?.limited !== true;
}

/** What the next visit does before the app comes: ask ahead for what a reader sees, only for who is reading, or go to the sign-in (null). */
export function rememberReader(reads: boolean | null): void {
  try {
    if (reads === null) window.localStorage.removeItem(READER_KEY);
    else window.localStorage.setItem(READER_KEY, reads ? "1" : "0");
  } catch {
    /* storage unavailable: the page waits its turn, as before */
  }
}

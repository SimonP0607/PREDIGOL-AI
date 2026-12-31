/**
 * The notices at the top of the screen («Guardado», «Deshacer»). What draws them weighs 9 KB and nobody sees one before touching something:
 * it comes when the page is at rest, or with the first notice, and not in front of the app on every first visit (UX-620). They are asked for
 * here and never from "sonner": that import alone would take it back to the start (toast.test.ts looks).
 */
import type { ExternalToast } from "sonner";

export type ToastId = string | number;
type Kind = "message" | "success" | "error";
type Options = ExternalToast & { id: ToastId };

/** What draws the notices, once it is on the screen (components/ui/sonner.tsx). */
export interface Drawer {
  show: (kind: Kind, text: string, options: Options) => void;
  dismiss: (id?: ToastId) => void;
}

/** One that nobody drew in this time is about something that is over: the page had nowhere to say it. */
const STALE_MS = 5_000;

let drawer: Drawer | null = null;
let waiting: Array<{ kind: Kind; text: string; options: Options; at: number }> = [];
let onWanted: (() => void) | null = null;
let last = 0;

const show =
  (kind: Kind) =>
  (text: string, options?: ExternalToast): ToastId => {
    const id = options?.id ?? `notice-${++last}`;
    if (drawer) drawer.show(kind, text, { ...options, id });
    else {
      waiting.push({ kind, text, options: { ...options, id }, at: Date.now() });
      onWanted?.();
    }
    return id;
  };

export const toast = Object.assign(show("message"), {
  success: show("success"),
  error: show("error"),
  /** Without an id, all of them. */
  dismiss: (id?: ToastId): void => {
    waiting = id === undefined ? [] : waiting.filter((x) => x.options.id !== id);
    drawer?.dismiss(id);
  },
});

/** The drawer is on the screen: it takes what was waiting for it, and what comes. Returns how it leaves. */
export function drawnBy(who: Drawer): () => void {
  drawer = who;
  const ready = waiting.filter((x) => Date.now() - x.at < STALE_MS);
  waiting = [];
  for (const { kind, text, options } of ready) who.show(kind, text, options);
  return () => {
    if (drawer === who) drawer = null;
  };
}

/** Calls when there is a notice and nobody to draw it. Returns how to stop. */
export function whenWanted(run: () => void): () => void {
  onWanted = run;
  return () => {
    if (onWanted === run) onWanted = null;
  };
}

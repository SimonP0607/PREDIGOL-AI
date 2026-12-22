/**
 * A piece of a screen that comes when it is shown (UX-364): its code, and whatever only it uses - the charts' library, 98 KB -, are
 * not in the screen's own download. `bring` asks for it ahead, when a finger or a key is already on its tab.
 */
import { lazy, Suspense, useState, type ComponentType, type ReactNode } from "react";
import { askTwice } from "@/lib/staleModule";

export interface OnDemand<P> {
  (props: P): ReactNode;
  /** Asks for the code; resolves when it is here. It rejects when it cannot come, and asking again tries again. */
  bring: () => Promise<unknown>;
}

/** `waiting` is what the reader sees while it comes the first time; from then on the piece is drawn at once. */
export function onDemand<P extends object>(
  load: () => Promise<ComponentType<P>>,
  waiting: ReactNode,
): OnDemand<P> {
  let here: ComponentType<P> | null = null;
  let coming: Promise<ComponentType<P>> | null = null;
  const bring = () =>
    (coming ??= askTwice(load).then(
      (piece) => (here = piece),
      (error: unknown) => {
        coming = null;
        throw error;
      },
    ));
  const Coming = lazy(() => bring().then((piece) => ({ default: piece })));
  function Piece(props: P) {
    // chosen once: a piece already on the screen is never drawn again from scratch because its code arrived
    const [Here] = useState(() => here);
    return Here ? (
      <Here {...props} />
    ) : (
      <Suspense fallback={waiting}>
        <Coming {...props} />
      </Suspense>
    );
  }
  Piece.bring = bring;
  return Piece;
}

/** For a hand or a key that is about to open the piece: if its code cannot come now, opening it says so. */
export function bringAhead(piece: { bring: () => Promise<unknown> } | undefined): void {
  piece?.bring().catch(() => undefined);
}

/** Runs something when the page has nothing better to do; returns how to call it off. */
export function whenIdle(run: () => void): () => void {
  if (typeof window === "undefined") return () => undefined;
  if (typeof window.requestIdleCallback === "function") {
    const id = window.requestIdleCallback(run, { timeout: 4000 });
    return () => window.cancelIdleCallback(id);
  }
  // Safari has no idle callback
  const id = window.setTimeout(run, 1500);
  return () => window.clearTimeout(id);
}

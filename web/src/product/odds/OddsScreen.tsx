/**
 * Cuotas (UX-514). One page for every reader: the flags that chose between its older versions (`odds_explorer`, `odds_by_match`) decide
 * nothing here. The page is its own chunk, loaded when the route opens; its state is the route's search, read with `parseOddsSearch` and
 * written back with `serializeOddsState` - the search box replacing its history entry instead of adding one per pause.
 */
import { Suspense } from "react";
import { lazily } from "@/lib/onDemand";
import { SkeletonCards } from "@/product/shared/States";

const OddsBoardScreen = lazily(() =>
  import("./board/OddsBoardScreen").then((m) => ({ default: m.OddsBoardScreen })),
);

export function OddsScreen() {
  return (
    <Suspense fallback={<SkeletonCards count={4} />}>
      <OddsBoardScreen />
    </Suspense>
  );
}

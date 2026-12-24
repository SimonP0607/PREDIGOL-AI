/**
 * «Mi parlay»: the sheet with the user's own parlay, opened from the floating button on every product page, from «Mis
 * picks» and from «Parlays». This is its frame, which travels in the first visit; what it holds (SlipContents.tsx) comes
 * by itself as soon as there is a selection in it, while the reader does something else (UX-367).
 *
 * The AI never analyses a user's own parlay: nothing here calls an AI endpoint, and the panel says so ("Cálculo
 * instantáneo · sin IA").
 */
import { useEffect, useState } from "react";
import { Layers } from "lucide-react";
import { t } from "@/lib/i18n";
import { bringAhead, onDemand, whenIdle } from "@/lib/onDemand";
import { cn } from "@/lib/utils";
import {
  Sheet,
  SheetContent,
  SheetDescription,
  SheetHeader,
  SheetTitle,
} from "@/components/ui/sheet";
import { useJustChanged } from "@/product/shared/motion";
import { SkeletonBlock } from "@/product/shared/States";
import { MAX_SLIP_LEGS, MIN_SLIP_LEGS } from "./model";
import { useSlip } from "./slipContext";

function Coming() {
  return (
    <div
      role="status"
      className="flex-1 space-y-3 p-5"
      aria-busy="true"
      aria-label={t("common.loading")}
    >
      <SkeletonBlock className="h-24" />
      <SkeletonBlock className="h-24" />
      <SkeletonBlock className="h-48" />
    </div>
  );
}

const SlipContents = onDemand(
  () => import("./SlipContents").then((m) => m.SlipContents),
  <Coming />,
);

export function SlipSheet() {
  const slip = useSlip();
  const [name, setName] = useState("");
  const n = slip.legs.length;
  const empty = n === 0;
  const countGrew = useJustChanged(n);
  useEffect(() => (empty ? undefined : whenIdle(() => bringAhead(SlipContents))), [empty]);
  return (
    <Sheet open={slip.open} onOpenChange={slip.setOpen}>
      <SheetContent
        side="right"
        closeLabel={t("common.close")}
        className="flex w-full flex-col gap-0 p-0 sm:max-w-md"
        data-testid="slip-sheet"
      >
        <SheetHeader className="border-b border-border px-5 pb-4 pt-[calc(1.25rem+env(safe-area-inset-top))] text-left">
          <SheetTitle className="flex flex-wrap items-center gap-2 pr-8 font-display">
            <Layers aria-hidden className="h-5 w-5 text-gold" />
            {t("records.slip.title")}
            {empty ? null : (
              <span
                className={cn(
                  "numeric rounded-full border border-gold/40 bg-gold-soft px-2 py-0.5 text-micro font-semibold text-gold-strong",
                  countGrew && "motion-pop",
                )}
                data-testid="slip-count"
              >
                <span aria-hidden>
                  {n}/{MAX_SLIP_LEGS}
                </span>
                <span className="sr-only">
                  {t("records.slip.count", { count: n, max: MAX_SLIP_LEGS })}
                </span>
              </span>
            )}
          </SheetTitle>
          <SheetDescription>
            {t("records.slip.subtitle", { min: MIN_SLIP_LEGS, max: MAX_SLIP_LEGS })}
          </SheetDescription>
        </SheetHeader>
        <SlipContents name={name} onName={setName} />
      </SheetContent>
    </Sheet>
  );
}

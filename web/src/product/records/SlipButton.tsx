/** «Mi parlay» floating over every product page while there is something in it: the way to its sheet (SlipSheet.tsx). */
import { Layers } from "lucide-react";
import { t } from "@/lib/i18n";
import { cn } from "@/lib/utils";
import { useJustChanged } from "@/product/shared/motion";
import { useSlip } from "./slipContext";

/** The way back to the slip from anywhere in the product, while it has something in it. */
export function SlipButton() {
  const slip = useSlip();
  const n = slip.legs.length;
  // a leg added: the button swells once and the number takes its place (closing plan 5.1)
  const grew = useJustChanged(n);
  if (n === 0) return null;
  // Where the page shows «Mi parlay» as a panel, the button is not drawn: the parlay is already in view (C06, K08).
  return (
    <button
      type="button"
      onClick={() => slip.setOpen(true)}
      data-testid="slip-open"
      // Above the tab bar, whose height grows with the iPhone's home indicator (safe area); lower when the
      // tab bar is the short one of a phone held sideways.
      className={cn(
        "fixed bottom-[calc(5rem+env(safe-area-inset-bottom))] right-[max(1rem,env(safe-area-inset-right))] z-40 inline-flex h-11 items-center gap-2 rounded-full border border-gold/50 bg-card px-4 text-sm font-semibold text-gold-strong shadow-lg motion-press motion-rise hover:bg-elevated focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring short:bottom-[calc(3.5rem+env(safe-area-inset-bottom))] lg:bottom-6",
        slip.panel === "lg" && "lg:hidden",
        slip.panel === "xl" && "xl:hidden",
      )}
    >
      <Layers aria-hidden className={cn("h-4 w-4", grew && "motion-pop")} />
      <span key={n} className={grew ? "motion-slide-in" : undefined}>
        {t("records.slip.open", { count: n })}
      </span>
    </button>
  );
}

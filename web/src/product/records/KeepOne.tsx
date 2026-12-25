/**
 * «Mi parlay» with one selection: it is kept in Mis picks as a pick of the reader's own, whatever page its price was
 * tapped on - in the sheet and in the panel at the side of a desk. Two or more make a parlay, and the parlay's own way
 * of saving takes this place.
 */
import { Bookmark, BookmarkCheck } from "lucide-react";
import { t } from "@/lib/i18n";
import type { KeepableLeg } from "@/product/odds/parlay";
import { useSavedPicks } from "./hooks";
import { useSlip } from "./slipContext";

export function KeepOne({
  leg,
  refused = false,
}: {
  leg: KeepableLeg;
  /** The server does not take this selection now (its match started, …): why is said above. */
  refused?: boolean;
}) {
  const slip = useSlip();
  const { saved, save } = useSavedPicks();
  const kept = saved.has(leg.key);
  const Icon = kept ? BookmarkCheck : Bookmark;
  const keep = () =>
    save.mutate(
      {
        fixture_id: leg.fixture_id,
        market_key: leg.market_key,
        selection: leg.selection,
        line: leg.line,
        pick_id: leg.pick_id ?? null,
      },
      {
        onSuccess: () => {
          slip.clear(true);
          slip.setOpen(false);
        },
      },
    );
  return (
    <div className="space-y-1.5">
      <button
        type="button"
        disabled={kept || refused || save.isPending}
        data-testid="slip-keep-one"
        onClick={keep}
        className="inline-flex h-11 w-full items-center justify-center gap-2 rounded-full bg-primary px-4 text-sm font-semibold text-primary-foreground transition-colors hover:bg-primary/90 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring disabled:cursor-not-allowed disabled:opacity-50"
      >
        <Icon aria-hidden className="h-4 w-4" />
        {t(kept ? "records.toast.saved" : "records.slip.keepOne")}
      </button>
      <p className="text-center text-caption text-muted-foreground">
        {t("records.slip.keepOneHelp")}
      </p>
    </div>
  );
}

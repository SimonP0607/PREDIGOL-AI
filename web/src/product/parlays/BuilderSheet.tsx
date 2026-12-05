/**
 * The automatic builder as lámina L01 places it: a card in «Arma el tuyo» that opens the builder in its own sheet (lámina L04),
 * so the page keeps two calm columns and the builder keeps all its room.
 */
import { useState } from "react";
import { ChevronRight, Wand2 } from "lucide-react";
import { t } from "@/lib/i18n";
import { Sheet, SheetContent, SheetTitle, SheetTrigger } from "@/components/ui/sheet";
import { ParlayBuilder } from "./Builder";

export function BuilderSheet() {
  const [open, setOpen] = useState(false);
  return (
    <Sheet open={open} onOpenChange={setOpen}>
      <SheetTrigger asChild>
        <button
          type="button"
          data-testid="parlay-builder-open"
          className="flex w-full items-center gap-3 rounded-xl border border-border bg-card p-4 text-left transition-colors hover:border-border-strong hover:bg-elevated/40 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
        >
          <span className="flex h-11 w-11 shrink-0 items-center justify-center rounded-xl bg-gold/12 text-gold">
            <Wand2 aria-hidden className="h-5 w-5" />
          </span>
          <span className="min-w-0 flex-1">
            <span className="block font-display text-sm font-semibold">
              {t("parlays.builder.title")}
            </span>
            <span className="mt-0.5 block text-caption text-muted-foreground">
              {t("parlays.builder.subtitle")}
            </span>
          </span>
          <ChevronRight aria-hidden className="h-4 w-4 shrink-0 text-muted-foreground" />
        </button>
      </SheetTrigger>
      <SheetContent
        side="bottom"
        closeLabel={t("common.close")}
        data-testid="parlay-builder-sheet"
        className="mx-auto max-h-[92dvh] max-w-3xl overflow-y-auto p-3 pt-12 sm:p-4 sm:pt-12"
      >
        <SheetTitle className="sr-only">{t("parlays.builder.title")}</SheetTitle>
        <ParlayBuilder />
      </SheetContent>
    </Sheet>
  );
}

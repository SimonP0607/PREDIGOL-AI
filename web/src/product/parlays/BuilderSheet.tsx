/**
 * «Que lo arme PrediGol» (lámina L01): the automatic builder, in its own sheet (lámina L04), so the page stays calm and the builder keeps all
 * its room. The page already says whether there is anything to build with (UX-513): on a day without selections that pass the rules every
 * combination of filters ended in «no hay parlay», one try after another. Then it says so, and there is no door to a form for nothing.
 */
import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { ChevronRight, Wand2 } from "lucide-react";
import { Sheet, SheetContent, SheetTitle, SheetTrigger } from "@/components/ui/sheet";
import { live } from "@/lib/api/v1/queries";
import { usePreviewParam } from "@/lib/auth/AuthProvider";
import { t } from "@/lib/i18n";
import type { BuilderFunnel } from "@/lib/api/v1/types_builder";
import { ParlayBuilder } from "./Builder";
import { BUILDER_HOURS, DEFAULT_BUILDER, ofReadings, toBuilderQuery } from "./builderForm";
import { noneText } from "./noneText";

const WIDEST = Math.max(...BUILDER_HOURS);

/** «Ahora hay 12 selecciones para combinar, en 9 partidos.» */
export function availableText(f: Pick<BuilderFunnel, "combinable" | "matches">): string {
  return t("parlays.builder.available", { count: f.combinable, matches: f.matches });
}

const FRAME = "flex w-full items-start gap-3 rounded-xl border border-border bg-card p-4 text-left";

function Words({ line, readings }: { line: string | null; readings: boolean }) {
  return (
    <>
      <span className="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl bg-gold/12 text-gold">
        <Wand2 aria-hidden className="h-5 w-5" />
      </span>
      <span className="min-w-0 flex-1">
        <span className="block text-sm font-semibold">{t("parlays.builder.title")}</span>
        <span className="mt-0.5 block text-caption text-muted-foreground">
          {t(readings ? "parlays.builder.reading.subtitle" : "parlays.builder.subtitle")}
        </span>
        {line ? (
          <span className="mt-1.5 block text-caption font-medium" data-testid="builder-available">
            {line}
          </span>
        ) : null}
      </span>
    </>
  );
}

export function BuilderSheet() {
  const [open, setOpen] = useState(false);
  const preview = usePreviewParam();
  // the widest window without a filter: when nothing comes out of it, nothing comes out of a narrower one
  const now = useQuery(
    live.builtParlay(toBuilderQuery({ ...DEFAULT_BUILDER, hours: WIDEST }), preview),
  );
  const body = now.data?.data;
  const readings = ofReadings(body);
  if (body && body.status !== "ok")
    return (
      <div
        className={FRAME}
        data-testid="parlay-builder-none"
        data-reason={body.reason}
        data-guide="parlays-builder"
      >
        <Words
          readings={readings}
          line={
            readings
              ? t("parlays.builder.reading.nothing")
              : body.reason === null || body.reason === "no_candidates"
                ? t("parlays.builder.nothing")
                : noneText(body)
          }
        />
      </div>
    );
  return (
    <Sheet open={open} onOpenChange={setOpen}>
      <SheetTrigger asChild>
        <button
          type="button"
          data-testid="parlay-builder-open"
          data-guide="parlays-builder"
          className={`${FRAME} transition-colors hover:border-border-strong hover:bg-elevated/40 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring`}
        >
          <Words readings={readings} line={body ? availableText(body.funnel) : null} />
          <ChevronRight
            aria-hidden
            className="mt-3 h-4 w-4 shrink-0 self-start text-muted-foreground"
          />
        </button>
      </SheetTrigger>
      <SheetContent
        side="bottom"
        closeLabel={t("common.close")}
        data-testid="parlay-builder-sheet"
        className="mx-auto max-h-[92dvh] max-w-2xl overflow-y-auto p-0"
      >
        <SheetTitle className="px-4 pb-1 pr-14 pt-4 text-left font-display text-lg sm:px-5">
          {t("parlays.builder.title")}
        </SheetTitle>
        <ParlayBuilder />
      </SheetContent>
    </Sheet>
  );
}

/**
 * «Arma el tuyo» (Parlays, UX-513): how one's own parlay is put together and where to begin - or, with selections already in Mi parlay, the
 * way back to it -; and the ones still to play, each in a line that leads to it in Mis picks.
 */
import { Link } from "@tanstack/react-router";
import { useQuery } from "@tanstack/react-query";
import { ChevronRight, Layers, TriangleAlert } from "lucide-react";
import { buttonVariants } from "@/components/ui/button";
import { live } from "@/lib/api/v1/queries";
import type { UserParlay } from "@/lib/api/v1/types_records";
import { t } from "@/lib/i18n";
import { formatOdds } from "@/lib/i18n/format";
import { cn } from "@/lib/utils";
import { goingText, parlayName } from "@/product/records/mine/parlayText";
import { byNext, goingOf } from "@/product/records/mine/standing";
import { MIN_SLIP_LEGS, slipOdds } from "@/product/records/model";
import { useSlip } from "@/product/records/slipContext";
import { SECTION_TITLE } from "@/product/shared/pageTitle";
import { Card } from "@/product/shared/States";

export function OwnCard() {
  const slip = useSlip();
  const n = slip.legs.length;
  const total = slipOdds(slip.legs);
  return (
    <Card className="space-y-4 p-4 sm:p-5">
      {n > 0 ? (
        <div className="flex items-start justify-between gap-3" data-testid="parlays-own-going">
          <div className="min-w-0">
            <p className="text-sm font-semibold">{t("parlays.own.going", { count: n })}</p>
            {n < MIN_SLIP_LEGS ? (
              <p className="mt-0.5 text-sm text-muted-foreground">{t("parlays.own.one")}</p>
            ) : null}
          </div>
          {total !== null ? (
            <p className="shrink-0 text-right">
              <span className="numeric block font-display text-xl font-bold leading-tight text-gold-strong">
                {formatOdds(total)}
              </span>
              <span className="block text-caption text-muted-foreground">
                {t("parlays.totalOdds")}
              </span>
            </p>
          ) : null}
        </div>
      ) : (
        <p className="text-sm text-muted-foreground">{t("parlays.own.how")}</p>
      )}
      <div className="flex flex-wrap gap-2" data-guide="parlays-own">
        {n > 0 ? (
          <button
            type="button"
            onClick={() => slip.setOpen(true)}
            data-testid="parlays-build-own"
            className={buttonVariants({ variant: "primary" })}
          >
            <Layers aria-hidden className="h-4 w-4" />
            {t("parlays.own.open")}
          </button>
        ) : null}
        <Link to="/odds" className={buttonVariants({ variant: n > 0 ? "secondary" : "primary" })}>
          {t("parlays.own.odds")}
        </Link>
        {n > 0 ? null : (
          <Link to="/matches" className={buttonVariants({ variant: "secondary" })}>
            {t("parlays.own.matches")}
          </Link>
        )}
      </div>
      {/* Sheet L01: one clear warning about what a parlay is, in view and not only in the folded rules. */}
      <p
        data-testid="parlays-risk"
        className="flex items-start gap-2 border-t border-border/60 pt-3 text-caption text-muted-foreground"
      >
        <TriangleAlert aria-hidden className="mt-0.5 h-3.5 w-3.5 shrink-0 text-warning" />
        {t("parlays.risk")}
      </p>
    </Card>
  );
}

const MINE_SHOWN = 3;

/** The reader's parlays still to play, the soonest first; nothing when he has none. */
export function MineView({ parlays }: { parlays: readonly UserParlay[] }) {
  if (parlays.length === 0) return null;
  return (
    <div className="space-y-2" data-testid="parlays-mine">
      <h3 className="text-label text-muted-foreground">{t("parlays.mine.title")}</h3>
      <Card className="divide-y divide-border/70 overflow-hidden">
        {byNext(parlays, (p) => p.legs)
          .slice(0, MINE_SHOWN)
          .map((p) => (
            <Link
              key={p.id}
              to="/my-picks"
              hash="my-parlays"
              data-testid="parlays-mine-row"
              className="flex items-center gap-3 px-4 py-3 hover:bg-elevated/60 focus-visible:outline-none focus-visible:ring-1 focus-visible:ring-inset focus-visible:ring-ring sm:px-5"
            >
              <span className="min-w-0 flex-1">
                <span className="block break-words text-sm font-semibold leading-snug">
                  {parlayName(p)}
                </span>
                <span
                  className={cn(
                    "block text-caption",
                    goingOf(p).state === "playing"
                      ? "font-semibold text-primary"
                      : "text-muted-foreground",
                  )}
                >
                  {goingText(p)}
                </span>
              </span>
              <span className="numeric shrink-0 text-sm font-semibold text-gold-strong">
                {formatOdds(p.combined_odds)}
              </span>
              <ChevronRight aria-hidden className="h-4 w-4 shrink-0 text-subtle-foreground" />
            </Link>
          ))}
      </Card>
      <Link
        to="/my-picks"
        className="inline-flex min-h-11 items-center gap-1 text-sm font-semibold text-primary hover:underline focus-visible:outline-none focus-visible:ring-1 focus-visible:ring-ring"
      >
        {t("parlays.mine.all")}
        <ChevronRight aria-hidden className="h-4 w-4" />
      </Link>
    </div>
  );
}

export function OwnBlock() {
  const mine = useQuery(live.myOpenParlays);
  return (
    <section className="space-y-3" aria-labelledby="parlays-arma" data-testid="parlays-arma">
      <h2 id="parlays-arma" className={SECTION_TITLE}>
        {t("parlays.own.title")}
      </h2>
      <OwnCard />
      <MineView parlays={mine.data?.data ?? []} />
    </section>
  );
}

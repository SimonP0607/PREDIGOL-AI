/**
 * The side column of Picks at a desk (plan maestro UX/UI 2026, sheet K08): the parlay of the day PrediGol built with the
 * day's picks - the same card Inicio shows - or, when there is none, the honest line and the way to Parlays; of a day gone by, only
 * the parlay it had, with how it ended. Under 1024 px the page is one column and the parlay is where it always was (Inicio and
 * Parlays).
 *
 * «Mi parlay», over it, goes along with the page while it holds something: the prices of the list are far below, and the floating
 * button gives way to this card (UX-585). Without a price on the page to tap, nor anything in it, there is no «Mi parlay» to show, nor
 * a parlay of the day to miss: the column is what the forecasts have come to (UX-617).
 */
import type { ReactNode } from "react";
import { Link } from "@tanstack/react-router";
import type { UseQueryResult } from "@tanstack/react-query";
import { ChevronRight, Layers } from "lucide-react";
import { t } from "@/lib/i18n";
import type { Envelope } from "@/lib/api/v1/types";
import type { DailyBoard } from "@/lib/api/v1/types_records";
import { shiftDay } from "@/lib/time";
import { cn } from "@/lib/utils";
import { PARLAY_ICON, parlayTitle } from "@/product/parlays/parlayText";
import { ParlayOfDayCompact } from "./ParlayOfDayCompact";
import { HISTORY_DAYS } from "@/product/records/parlayDays";
import { SlipCard } from "@/product/records/SlipCard";
import { useSlip } from "@/product/records/slipContext";
import { SectionHeader, LoadingBlock } from "@/product/shared/States";

export function PicksSide({
  board,
  day,
  today,
  prices = true,
  check,
}: {
  board: UseQueryResult<Envelope<DailyBoard>>;
  /** The day the page is on. */
  day: string;
  today: string;
  /** The page has some price to tap: a pick of the day, or another with value. */
  prices?: boolean;
  /** What the forecasts of the page have come to (UX-617). */
  check?: ReactNode;
}) {
  const data = board.data?.data;
  const Icon = PARLAY_ICON.daily;
  const picked = useSlip().legs.length > 0;
  const built = (data?.daily_parlay?.legs.length ?? 0) > 0;
  // today's is missed only when there were picks to make it with; another day's, never
  const missed = data !== null && data !== undefined && !built && day === today && prices;
  return (
    <aside
      className="hidden min-w-0 space-y-4 self-stretch lg:block"
      data-testid="picks-side"
      aria-label={t(built || missed || picked ? "nav.parlays" : "picks.forecasts.check.title")}
    >
      {/* «Mi parlay» first, then the parlay of the day (sheet K08), and under them what the forecasts have come to. */}
      {picked || (prices && !board.isLoading) ? (
        <div
          className={cn(
            // what goes by behind the card is not seen past its round corners, nor in the strip up to the page's bar
            picked &&
              "sticky top-20 z-10 bg-background before:absolute before:inset-x-0 before:bottom-full before:h-4 before:bg-background short:static short:before:hidden",
          )}
          data-testid="picks-side-slip"
        >
          <SlipCard from="lg" />
        </div>
      ) : null}
      {board.isLoading ? (
        <LoadingBlock className="h-80 rounded-xl" />
      ) : (
        <>
          {built || missed ? (
            <SectionHeader
              title={parlayTitle("daily")}
              icon={<Icon aria-hidden className="h-4 w-4 shrink-0 text-gold" />}
            />
          ) : null}
          {data && built ? (
            <ParlayOfDayCompact
              parlay={data.daily_parlay!}
              evaluation={data.evaluation_mode}
              to={
                day === today
                  ? "/parlays"
                  : day > shiftDay(today, -HISTORY_DAYS)
                    ? "/parlays/history"
                    : null
              }
            />
          ) : missed ? (
            <p
              data-empty-state
              className="flex items-start gap-2.5 rounded-xl border border-border bg-card px-4 py-3 text-sm text-muted-foreground"
            >
              <Layers aria-hidden className="mt-0.5 h-4 w-4 shrink-0 text-gold" />
              <span className="min-w-0">
                {t(data.evaluation_mode ? "home.parlaysEvaluation" : "home.parlaysNone")}{" "}
                <Link
                  to="/parlays"
                  className="tap-y relative inline-flex items-center gap-0.5 whitespace-nowrap font-medium text-primary hover:underline"
                >
                  {t("home.parlaysLink")}
                  <ChevronRight aria-hidden className="h-3.5 w-3.5" />
                </Link>
              </span>
            </p>
          ) : null}
          {check}
        </>
      )}
    </aside>
  );
}

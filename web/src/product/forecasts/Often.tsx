/**
 * «De cada 100 pronósticos como este se cumplen 64.»: beside a forecast, what has come of the ones like it (UX-618, UX-623), as «Cómo le va a
 * PrediGol» counts them. Nothing where that page is closed to the reader, and nothing of a preliminary one: it is not what was counted. The
 * record comes a moment after the forecast: its line is there from the start.
 */
import { useQuery } from "@tanstack/react-query";
import { CircleCheck } from "lucide-react";
import { live } from "@/lib/api/v1/queries";
import { t } from "@/lib/i18n";
import { cn } from "@/lib/utils";
import type { RowForecast } from "@/product/matches/rowForecast";
import { useTransparencyOpen } from "@/product/transparency/useTransparencyOpen";
import { happensOf, winnerBins } from "./model";

export function Often({
  of,
  testId,
  className,
}: {
  of: RowForecast;
  testId: string;
  className?: string | undefined;
}) {
  const open = useTransparencyOpen() && !of.preliminary;
  const record = useQuery({ ...live.transparency(undefined), enabled: open });
  const often = happensOf(winnerBins(record.data?.data), of[of.top]);
  if (!open || (!record.isPending && often === null)) return null;
  return (
    <p
      className={cn(
        "flex items-start gap-2 text-sm text-foreground-soft",
        often === null && "invisible",
        className,
      )}
      aria-hidden={often === null || undefined}
      data-testid={testId}
    >
      <CircleCheck aria-hidden className="mt-0.5 h-4 w-4 shrink-0 text-primary" />
      {/* in two lines on a narrow card, and never with its number alone in the second */}
      <span className="min-w-0 text-balance">{t("home.hero.match.often", { n: often ?? 50 })}</span>
    </p>
  );
}

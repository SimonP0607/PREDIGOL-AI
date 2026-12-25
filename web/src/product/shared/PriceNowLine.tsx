/**
 * «Ahora 2,07 (−10,0 %) · hace 12 min»: the price of a selection now, beside the one it was taken at (plan CUOTAS, phase 6).
 * It states a move of the price with its own hour; an old price says it is old, never passing as the current one. No verdict:
 * it is not value, not an edge, not a state, and it names no bookmaker.
 */
import type { PriceNow } from "@/lib/api/v1/types_records";
import { t } from "@/lib/i18n";
import { formatOdds, fmtSignedPct } from "@/lib/i18n/format";
import { useNoPrices } from "@/lib/auth/AuthProvider";
import { cn } from "@/lib/utils";
import { Freshness } from "./Bits";

export function PriceNowLine({
  now,
  inline = false,
  className,
}: {
  now: PriceNow | null | undefined;
  /** In a line that reads from the left (Mis picks), not in the column of prices. */
  inline?: boolean;
  className?: string | undefined;
}) {
  const noPrices = useNoPrices();
  if (!now || noPrices) return null;
  const stale = now.freshness === "stale";
  return (
    <span
      className={cn(
        "flex gap-y-0.5 text-caption text-muted-foreground",
        inline
          ? "flex-wrap items-center gap-x-2"
          : // never wider than 10rem: beside a pick's text, an old price's hour goes under it instead of squeezing the text
            "max-w-[10rem] flex-col items-end text-right",
        className,
      )}
      data-testid="price-now"
      data-freshness={now.freshness}
    >
      <span className="numeric">
        {t("records.priceNow.now", { odds: formatOdds(now.odds) })}
        {now.change === null ? null : (
          <>
            {" "}
            <span data-testid="price-now-change">({fmtSignedPct(now.change, 1)})</span>
          </>
        )}
      </span>
      <span
        className={cn("flex flex-wrap items-center gap-x-1 gap-y-0.5", !inline && "justify-end")}
      >
        <Freshness
          at={now.as_of}
          level={now.freshness}
          hint={false}
          className={inline ? undefined : "justify-end"}
        />
        {stale ? <span className="text-warning">{t("records.priceNow.stale")}</span> : null}
      </span>
    </span>
  );
}

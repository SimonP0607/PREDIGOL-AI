/**
 * «9 puntos más que las casas» (UX-510): what separates the two figures written over the probability bar, in words a reader of any level
 * understands - it took the place of «Ventaja +9,0 pp» -, with the glossary's definition one tap away. The points are those of the
 * figures as they are written (56 % and 47 % are 9), and nothing is said when PrediGol does not give it more than the bookmakers.
 */
import { GlossaryTerm } from "@/components/system/GlossaryTerm";
import { t } from "@/lib/i18n";
import { toNumber } from "@/lib/i18n/format";
import { cn } from "@/lib/utils";

const POINTS = new Intl.NumberFormat("en-US", { style: "percent", maximumFractionDigits: 0 });

export function edgePoints(
  model: string | number | null | undefined,
  market: string | number | null | undefined,
): number | null {
  const m = toNumber(model);
  const k = toNumber(market);
  if (m === null || k === null) return null;
  const n = Number.parseInt(POINTS.format(m), 10) - Number.parseInt(POINTS.format(k), 10);
  return n > 0 ? n : null;
}

export function EdgeWords({
  model,
  market,
  className,
}: {
  model: string | number | null | undefined;
  market: string | number | null | undefined;
  className?: string | undefined;
}) {
  const points = edgePoints(model, market);
  if (points === null) return null;
  return (
    <GlossaryTerm term="edge" className={cn("numeric text-caption text-foreground", className)}>
      {t("picks.edge", { count: points })}
    </GlossaryTerm>
  );
}

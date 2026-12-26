/** What a selection of a parlay is of, when its words do not say it (UX-499): «Más de 9,5» is of corners, «Impar» of goals. */
import { isCatalogueKey, marketName } from "@/product/shared/markets";

export function LegMarket({ market }: { market: string }) {
  // the five say it themselves: «Más de 2,5 goles», «Ambos marcan: Sí»
  if (!isCatalogueKey(market)) return null;
  return (
    <span className="block break-words text-caption text-muted-foreground" data-testid="leg-market">
      {marketName(market)}
    </span>
  );
}

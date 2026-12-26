/**
 * The price of a pick of the day (plan AP-K05, decision D4): the price now in big, or the one of publication when there is no current
 * one, and under it where it is found - its bookmaker, or that it is the best now (UX-510: before, «Cuota de referencia · Casa Dos»
 * took half the card and broke the selection in two lines). What it paid when it was chosen goes in a line of its own, `PriceStory`.
 * An old price never passes as the current one. See `pickPrice.ts`.
 */
import { t } from "@/lib/i18n";
import { formatOdds } from "@/lib/i18n/format";
import { useNoPrices } from "@/lib/auth/AuthProvider";
import type { DailyItem } from "@/lib/api/v1/types_records";
import { OddsPill } from "@/product/shared/Bits";
import { SelectablePrice } from "@/product/odds/SelectablePrice";
import type { Pickable } from "./pickable";
import { pickPrice } from "./pickPrice";

type Priced = Pick<DailyItem, "odds" | "p_model" | "price_now">;

export function PickPriceColumn({
  item,
  settled,
  compact,
  selectable,
}: {
  item: Priced & { bookmaker?: string | null };
  settled: boolean;
  compact: boolean;
  /**
   * Before kick-off the price in big is the one that goes to the parlay (design K01: one yellow price with «+», no second
   * price below the card): the selection it stands for. Without it, or once the match started, it is a plain price.
   */
  selectable?: Pickable | null;
}) {
  const price = pickPrice(item);
  // The house is named only beside the price of publication: the price now is the best of several houses.
  const where = price.current
    ? t("records.card.priceCurrent")
    : item.bookmaker
      ? t("records.card.at", { bookmaker: item.bookmaker })
      : null;
  return (
    <>
      {selectable ? (
        <SelectablePrice sel={{ ...selectable, odds: price.shown }} best size="md" />
      ) : (
        <OddsPill odds={price.shown} best={!settled} size={compact ? "md" : "lg"} />
      )}
      {where ? (
        <span
          className="max-w-[9rem] break-words text-center text-caption text-muted-foreground"
          data-testid="pick-reference-odds"
        >
          {where}
        </span>
      ) : null}
    </>
  );
}

/**
 * «Cuando lo elegimos pagaba 1,95. A 1,70 ya no paga más de lo que vale.»: what the price did since, only while the one in big is the
 * current one and it moved.
 */
export function PriceStory({ item }: { item: Priced }) {
  const noPrices = useNoPrices();
  const price = pickPrice(item);
  if (noPrices || !price.current || (!price.delta && !price.noValue)) return null;
  return (
    <p className="text-caption text-muted-foreground" data-testid="pick-published">
      {price.delta ? t("records.card.published", { odds: formatOdds(price.published) }) : null}
      {price.noValue ? (
        <>
          {" "}
          <span className="text-warning" data-testid="pick-no-value">
            {t("records.card.noValueNow", { odds: formatOdds(price.shown) })}
          </span>
        </>
      ) : null}
    </p>
  );
}

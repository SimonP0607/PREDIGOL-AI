/**
 * A pick in the Match Center's band (lámina P13, auditoría correctiva 5-dic-2026): the market, its state, the selection with
 * the price that puts it in Mi parlay, the bookmaker and the edge, how old the price is and the way to its why. The match is
 * the page's header, so it is not said again; the model's probability bar and the long reasons live in «¿Por qué este pick?»
 * and in Análisis. Gold only when PrediGol recommends it (the same rule as every pick card): a selection in evaluation
 * keeps the plain card.
 */
import { cn } from "@/lib/utils";
import { t } from "@/lib/i18n";
import { fmtSignedPp } from "@/lib/i18n/format";
import { formatRelative } from "@/lib/time";
import type { PickCard as PickCardData } from "@/lib/api/v1/types_product";
import { WhyPickButton } from "@/product/picks/WhyPick";
import { SelectablePrice } from "@/product/odds/SelectablePrice";
import { pickableOfCard } from "@/product/records/pickable";
import { ShadowBadge } from "@/product/shared/Bits";
import { marketName, selectionLabel } from "@/product/shared/markets";
import { serverWhy } from "@/product/shared/serverWhy";
import { onGoldCard } from "@/product/shared/userStatus";
import { UserStatusBadge } from "@/product/shared/UserStatusBadge";

export function MatchPickSlide({
  pick,
  shadow = false,
  autoOpenWhy = false,
}: {
  pick: PickCardData;
  shadow?: boolean;
  autoOpenWhy?: boolean;
}) {
  const gold = onGoldCard(pick);
  const label = selectionLabel({
    market_key: pick.market_key,
    selection: pick.selection,
    line: pick.line,
    home: pick.home.name,
    away: pick.away.name,
  });
  const why = serverWhy(pick.why);
  // a price flagged as a data problem says nothing of its edge (IA-279), as on every pick card
  const edge = pick.plausibility === "anomalia_datos" || pick.edge === null ? null : pick.edge;
  const facts = [
    pick.bookmaker,
    edge !== null ? `${t("common.edge").toLowerCase()} ${fmtSignedPp(edge)}` : null,
  ]
    .filter(Boolean)
    .join(" · ");
  return (
    <article
      data-testid="match-pick-slide"
      data-recommended={gold || undefined}
      className={cn(
        "flex h-full flex-col gap-2 rounded-feature p-4",
        gold ? "surface-gold hairline-gold" : "card-surface",
      )}
    >
      <div className="flex items-start justify-between gap-2">
        <p className={cn("text-overline", gold ? "text-gold" : "text-muted-foreground")}>
          {marketName(pick.market_key)}
        </p>
        <div className="flex shrink-0 items-center gap-1.5">
          {shadow ? <ShadowBadge compact /> : null}
          <UserStatusBadge state={pick} />
        </div>
      </div>
      <div className="flex items-center justify-between gap-3">
        <p
          className="min-w-0 break-words text-subheading font-semibold"
          data-testid="pick-selection"
        >
          {label}
        </p>
        <SelectablePrice sel={pickableOfCard(pick)} best={pick.value_now} size="md" />
      </div>
      {facts ? <p className="text-caption text-muted-foreground">{facts}</p> : null}
      {pick.price_at ? (
        <p className="text-caption text-muted-foreground" data-testid="match-pick-price-at">
          {t("match.picksBand.priceAt", { ago: formatRelative(pick.price_at) })}
        </p>
      ) : null}
      {why ? (
        <p className="text-sm leading-snug text-muted-foreground" data-testid="pick-server-why">
          {why}
        </p>
      ) : null}
      <div className="mt-auto pt-1">
        <WhyPickButton
          pickId={pick.pick_id}
          autoOpen={autoOpenWhy}
          className="min-h-9 rounded-none border-0 px-0 text-sm text-primary hover:bg-transparent hover:underline"
        />
      </div>
    </article>
  );
}

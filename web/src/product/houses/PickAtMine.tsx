/**
 * «En las tuyas» (UX-568), in the page of a pick: what each of the reader's houses and markets pays now for it, and whether that is still worth
 * it. The measure is the page's own - what the selection should pay by PrediGol's probability, one divided by it, the line the value of a pick is
 * judged against -, so a house here is never told apart from what the pick says. Nothing once the match starts, nor for who chose no house.
 */
import { useQuery } from "@tanstack/react-query";
import { live } from "@/lib/api/v1/queries";
import type { PickExplanation } from "@/lib/api/v1/types_explanation";
import type { PickHouses } from "@/lib/api/v1/types_houses";
import { usePreviewParam } from "@/lib/auth/AuthProvider";
import { formatOdds, toNumber } from "@/lib/i18n/format";
import { cn } from "@/lib/utils";
import { SkeletonBlock } from "@/product/shared/States";
import { t } from "./housesText";
import { Initial } from "./Initial";
import type { Place, Places } from "./places";
import { useMyPlaces } from "./useMyPlaces";

export type Worth = "above" | "even" | "below";

/** What each of the reader's pays, in their order; null where it does not have the selection. Pure. */
export function paidAtMine(
  said: Pick<PickHouses, "houses" | "exchanges">,
  mine: Places,
): { place: Place; odds: string | null }[] {
  return mine.all.map((place) => ({
    place,
    odds:
      (place.kind === "house"
        ? said.houses.find((h) => h.bookmaker_id === place.id)
        : said.exchanges.find((e) => e.key === place.exchange)
      )?.odds ?? null,
  }));
}

/** A price beside what it should pay, as both are read on the page: two figures that read the same are the same. Pure. */
export function worthOf(odds: string, fair: number): Worth {
  if (formatOdds(odds) === formatOdds(fair)) return "even";
  return (toNumber(odds) ?? 0) > fair ? "above" : "below";
}

const TONE: Record<Worth, string> = {
  above: "text-primary",
  even: "text-foreground-soft",
  below: "text-warning",
};

export function PickAtMine({ e, pickId }: { e: PickExplanation; pickId: number }) {
  const { mine } = useMyPlaces();
  const preview = usePreviewParam();
  const q = useQuery({
    ...live.pickHouses(pickId, preview),
    enabled: mine !== null && !e.started,
  });
  const p = toNumber(e.market.p_model);
  if (!mine || e.started || q.isError || p === null || p <= 0) return null;
  const fair = 1 / p;
  const rows = q.data ? paidAtMine(q.data.data, mine) : null;
  const some = q.data ? q.data.data.houses.length + q.data.data.exchanges.length > 0 : false;
  return (
    <section aria-labelledby="at-mine" data-testid="pick-at-mine">
      <h2 id="at-mine" className="text-title">
        {t("mybooks.pick.title")}
      </h2>
      <div className="card-surface mt-2 rounded-card p-4">
        <p className="text-sm text-muted-foreground">
          {t(rows && !some ? "mybooks.pick.noPrices" : "mybooks.pick.lead", {
            odds: formatOdds(fair),
          })}
        </p>
        {rows === null ? (
          <div className="mt-3 space-y-3" aria-hidden>
            {mine.all.map((place) => (
              <SkeletonBlock key={place.key} className="h-9" />
            ))}
          </div>
        ) : some ? (
          <ul className="mt-1 divide-y divide-border/60">
            {rows.map(({ place, odds }) => {
              const worth = odds === null ? null : worthOf(odds, fair);
              return (
                <li key={place.key} className="flex items-center gap-3 py-2.5 last:pb-0">
                  <Initial name={place.name} />
                  <span className="min-w-0 flex-1">
                    <span className="block break-words text-sm font-semibold">{place.name}</span>
                    <span
                      className={cn(
                        "block text-caption",
                        worth === null ? "text-muted-foreground" : TONE[worth],
                      )}
                      data-worth={worth ?? "none"}
                    >
                      {t(`mybooks.pick.${worth ?? "missing"}`, { odds: formatOdds(fair) })}
                    </span>
                  </span>
                  <span className="numeric text-base font-bold">
                    {odds === null ? (
                      <span aria-hidden className="text-subtle-foreground">
                        —
                      </span>
                    ) : (
                      formatOdds(odds)
                    )}
                  </span>
                </li>
              );
            })}
          </ul>
        ) : null}
      </div>
    </section>
  );
}

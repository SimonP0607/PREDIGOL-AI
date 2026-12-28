/**
 * «Explorar» of «Jugadores» (lámina J01; UX-373): every player of the competition season in one table that sorts by the header
 * touched, twenty at a time. The first column stays put when the rest slides on a phone, where the one it is sorted by goes beside it:
 * in its place it was beyond the edge, and the table looked like in no order (UX-390). «—» is what the league's sheets do not measure,
 * never a 0, and with few minutes a share or a mean goes in grey.
 */
import { ArrowDown } from "lucide-react";
import { Button } from "@/components/ui/button";
import type { SeasonPlayerRow, SeasonSort } from "@/lib/api/v1/types_seasonplayers";
import { intlTag } from "@/lib/i18n";
import { useMediaQuery } from "@/lib/useMediaQuery";
import { cn } from "@/lib/utils";
import { SECTION_TITLE } from "@/product/shared/pageTitle";
import { Card } from "@/product/shared/States";
import type { PositionKey } from "@/product/teams/playerTabs";
import { t as tp } from "@/product/teams/profileText";
import { PAGE } from "./hubApi";
import { cellText, COLUMNS, SHORT_IN_GREY } from "./hubModel";
import { t } from "./hubText";
import { PlayerLink } from "./pieces";
import { ofWomen, womenSide } from "@/lib/i18n/feminine";

/** «Delantero»; on a phone «Del.», as lámina J01 has it: «Frosinone · Centroc…» was cut (UX-438). */
function Place({
  position,
  short,
  women,
}: {
  position: PositionKey;
  short: boolean;
  women: boolean;
}) {
  const whole = ofWomen(tp(`playerprofile.position.${position}`), women);
  if (!short) return <>{whole}</>;
  return (
    <abbr title={whole} className="no-underline">
      {t(`playershub.explore.place.${position}`)}
    </abbr>
  );
}

export function ExploreTable({
  rows,
  total,
  sort,
  onSort,
  onMore,
  busy = false,
  minMinutes,
}: {
  rows: readonly SeasonPlayerRow[];
  /** The players the filters keep, shown or not. */
  total: number;
  sort: SeasonSort;
  onSort: (col: SeasonSort) => void;
  /** Brings the next ones; absent when they are all here. */
  onMore?: (() => void) | undefined;
  /** Another order or filter is on its way: the rows seen are the ones before. */
  busy?: boolean;
  minMinutes: number;
}) {
  const desk = useMediaQuery("(min-width: 1024px)");
  const tablet = useMediaQuery("(min-width: 640px)");
  const locale = intlTag();
  const all = COLUMNS.filter((c) => desk || c !== "yellow_cards");
  const columns = tablet ? all : [sort, ...all.filter((c) => c !== sort)];
  const head = (c: SeasonSort) => t(`playershub.explore.head.${c}`);
  const grey = rows.some((r) => r.short_sample);
  return (
    <section aria-labelledby="hub-explore-title" className="space-y-3" data-testid="hub-explore">
      <div className="flex flex-wrap items-baseline justify-between gap-x-3">
        <h2 id="hub-explore-title" className={SECTION_TITLE}>
          {t("playershub.explore.title")}
        </h2>
        <span className="text-caption text-muted-foreground" data-testid="hub-explore-count">
          {[
            t("playershub.explore.count", { count: total }),
            t("playershub.explore.sortedBy", { col: t(`playershub.explore.name.${sort}`) }),
          ].join(" · ")}
        </span>
      </div>
      <Card as="div" className="relative overflow-x-auto p-0" data-testid="hub-explore-scroll">
        <table
          className={cn(
            "w-full border-collapse text-[0.8125rem] transition-opacity",
            busy && "opacity-60",
          )}
          aria-busy={busy}
        >
          <thead>
            <tr className="border-b border-border text-muted-foreground">
              <th
                scope="col"
                className="sticky left-0 z-10 bg-card px-3 text-left text-xs font-semibold sm:px-4"
              >
                {t("playershub.explore.player")}
              </th>
              {columns.map((c) => (
                <th
                  key={c}
                  scope="col"
                  aria-sort={sort === c ? "descending" : "none"}
                  className="px-1.5 text-right last:pr-3 sm:last:pr-4"
                >
                  <button
                    type="button"
                    onClick={(e) => {
                      onSort(c);
                      if (!tablet) e.currentTarget.closest("table")?.parentElement?.scrollTo(0, 0);
                    }}
                    data-testid={`hub-sort-${c}`}
                    // relative: its hidden words stay inside the box that scrolls, or they would widen the page
                    className={cn(
                      "relative inline-flex min-h-11 min-w-6 cursor-pointer items-center justify-end gap-0.5 whitespace-nowrap rounded-md px-1 text-xs font-semibold hover:text-foreground focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring",
                      sort === c && "text-primary hover:text-primary",
                    )}
                  >
                    {head(c)}
                    {/* the letters that are seen stay in its name: whoever speaks to the page says «PJ» (WCAG 2.5.3) */}
                    <span className="sr-only">
                      {". "}
                      {t("playershub.explore.sortBy", { col: t(`playershub.explore.name.${c}`) })}
                    </span>
                    {sort === c ? <ArrowDown aria-hidden className="h-3 w-3" /> : null}
                  </button>
                </th>
              ))}
            </tr>
          </thead>
          <tbody className="divide-y divide-border">
            {rows.map((r) => (
              <tr key={r.player_id} data-testid="hub-row">
                <th
                  scope="row"
                  className="sticky left-0 z-10 w-36 min-w-36 max-w-36 bg-card px-3 py-2 text-left font-normal sm:w-52 sm:max-w-52 sm:px-4 lg:w-64 lg:max-w-64"
                >
                  <PlayerLink id={r.player_id} className="tap-y relative block min-w-0 rounded-md">
                    <span className="block break-words font-semibold leading-tight">{r.name}</span>
                    <span className="block break-words text-xs text-muted-foreground">
                      {r.team?.name}
                      {/* never a position alone in its line: it goes with the club's last word */}
                      {r.team?.name && r.position ? "\u00a0·\u00a0" : null}
                      {r.position ? (
                        <Place
                          position={r.position}
                          short={!tablet}
                          women={womenSide(r.team?.name)}
                        />
                      ) : null}
                    </span>
                  </PlayerLink>
                </th>
                {columns.map((c) => (
                  <td
                    key={c}
                    className={cn(
                      "numeric whitespace-nowrap px-2.5 py-2 text-right last:pr-4 sm:last:pr-5",
                      sort === c && "font-bold text-primary",
                      r.short_sample &&
                        SHORT_IN_GREY.has(c) &&
                        "font-normal text-subtle-foreground",
                    )}
                  >
                    {cellText(r, c, locale)}
                  </td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      </Card>
      <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <p className="text-caption text-subtle-foreground">
          {t(`playershub.explore.${desk ? "hintDesktop" : tablet ? "hint" : "hintPhone"}`)}
          {grey ? ` ${tp("playerprofile.sheet.shortNote", { min: minMinutes })}` : null}
        </p>
        {onMore ? (
          <Button
            variant="secondary"
            onClick={onMore}
            disabled={busy}
            className="w-full shrink-0 sm:w-auto"
            data-testid="hub-more"
          >
            {t("playershub.explore.more", { n: Math.min(PAGE, total - rows.length) })}
          </Button>
        ) : null}
      </div>
    </section>
  );
}

/**
 * The published picks one by one (plan de cierre UX, 1.5; UX-516): each pick PrediGol published with the odds and the forecast it was
 * frozen with and how it ended, newest first, a page at a time and in three lines each. The list is the summary's own rows - its
 * total is the whole history's «published» - and it shows only what a reader may see: the published set, never an evaluation item.
 *
 * `PickListView` is the pure part (a test renders it from rows); `PickListSection` reads the pages.
 */
import type { ReactNode } from "react";
import { useInfiniteQuery } from "@tanstack/react-query";
import { Loader2, Rows3 } from "lucide-react";
import { buttonVariants } from "@/components/ui/button";
import { live } from "@/lib/api/v1/queries";
import { formatOdds, fmtPct } from "@/lib/i18n/format";
import { t } from "@/lib/i18n";
import { formatDate } from "@/lib/time";
import { cn } from "@/lib/utils";
import { fmtUnits } from "@/product/records/units";
import { pickHeading } from "@/product/shared/markets";
import { ErrorState, SkeletonCards } from "@/product/shared/States";
import type { PublishedPick } from "@/lib/api/v1/types_transparency";
import { Block } from "./parts";
import { ExportLinks } from "./ExportLinks";
import { intText, resultTone, scoreText } from "./model";

/** Picks per page: a phone's screen and a half. */
export const PAGE_SIZE = 10;

const CHIP = {
  positive: "border-positive/40 text-positive",
  negative: "border-negative/40 text-negative",
  neutral: "border-border text-muted-foreground",
} as const;
const UNITS = {
  positive: "text-positive",
  negative: "text-negative",
  neutral: "text-muted-foreground",
} as const;

export function PublishedPickRow({ pick }: { pick: PublishedPick }) {
  const score = scoreText(pick.score_home, pick.score_away);
  const tone = resultTone(pick.result);
  const { choice: selection } = pickHeading({
    market_key: pick.market,
    selection: pick.selection,
    line: pick.line,
    home: pick.home,
    away: pick.away,
  });
  return (
    <li
      className="space-y-1 py-3 first:pt-0"
      data-testid="published-pick"
      data-result={pick.result}
    >
      <p className="flex items-start justify-between gap-2 text-sm">
        <span className="min-w-0 font-semibold leading-snug">
          {pick.home} – {pick.away}
          {score ? <span className="numeric ml-2 whitespace-nowrap">{score}</span> : null}
        </span>
        <span
          className={cn(
            "shrink-0 rounded-full border px-2 py-0.5 text-caption font-medium",
            CHIP[tone],
          )}
          data-testid="published-pick-result"
        >
          {t(`records.status.${pick.result}`)}
        </span>
      </p>
      <p className="flex items-baseline justify-between gap-2 text-sm">
        <span className="min-w-0">
          {t("transparency.list.at", { selection, odds: formatOdds(pick.odds) })}
        </span>
        {pick.units === null ? null : (
          <span className={cn("numeric shrink-0 font-semibold", UNITS[tone])}>
            {fmtUnits(pick.units)}
          </span>
        )}
      </p>
      <p className="text-caption text-muted-foreground">
        {[
          t("transparency.list.said", {
            ours: fmtPct(pick.p_model, 0),
            theirs: fmtPct(pick.p_market, 0),
          }),
          formatDate(pick.kickoff_at),
          pick.competition,
        ].join(" · ")}
      </p>
    </li>
  );
}

function ListBlock({
  className,
  children,
}: {
  className?: string | undefined;
  children: ReactNode;
}) {
  return (
    <Block
      id="list"
      title={t("transparency.list.title")}
      subtitle={t("transparency.list.subtitle")}
      icon={<Rows3 className="h-4 w-4" />}
      className={className}
    >
      {children}
    </Block>
  );
}

export function PickListView({
  items,
  total,
  hasMore,
  loadingMore,
  onMore,
  exportLinks,
  className,
}: {
  items: readonly PublishedPick[];
  total: number;
  hasMore: boolean;
  loadingMore: boolean;
  onMore: () => void;
  /** The download of the published picks (PM-14-08): drawn by `ExportLinks`, which is nothing while the switch is off. */
  exportLinks?: ReactNode;
  className?: string | undefined;
}) {
  if (items.length === 0) return null;
  return (
    <ListBlock className={className}>
      <ul className="divide-y divide-border" data-testid="transparency-pick-list">
        {items.map((p, i) => (
          <PublishedPickRow
            key={`${p.kickoff_at}-${p.market}-${p.selection}-${p.home}-${i}`}
            pick={p}
          />
        ))}
      </ul>
      {hasMore ? (
        <div className="flex flex-wrap items-center gap-3">
          <button
            type="button"
            onClick={onMore}
            disabled={loadingMore}
            data-testid="transparency-list-more"
            className={buttonVariants({ variant: "secondary", size: "sm" })}
          >
            {loadingMore ? <Loader2 aria-hidden className="h-4 w-4 animate-spin" /> : null}
            {t("transparency.list.more")}
          </button>
          <span
            className="numeric text-caption text-muted-foreground"
            data-testid="transparency-list-shown"
          >
            {t("transparency.list.shown", { shown: intText(items.length), total: intText(total) })}
          </span>
        </div>
      ) : null}
      {exportLinks}
    </ListBlock>
  );
}

export function PickListSection({
  preview,
  className,
}: {
  preview: "shadow" | undefined;
  className?: string | undefined;
}) {
  const q = useInfiniteQuery(live.transparencyPickPages(PAGE_SIZE, preview));
  if (q.isPending) {
    return (
      <ListBlock className={className}>
        <SkeletonCards count={2} />
      </ListBlock>
    );
  }
  if (q.isError) {
    return (
      <ListBlock className={className}>
        <ErrorState error={q.error} onRetry={() => void q.refetch()} />
      </ListBlock>
    );
  }
  const items = q.data.pages.flatMap((p) => (p.status === "ok" ? p.data : []));
  const total = q.data.pages[0]?.meta.total ?? items.length;
  return (
    <PickListView
      items={items}
      total={total}
      hasMore={q.hasNextPage}
      loadingMore={q.isFetchingNextPage}
      onMore={() => void q.fetchNextPage()}
      exportLinks={<ExportLinks preview={preview} />}
      className={className}
    />
  );
}

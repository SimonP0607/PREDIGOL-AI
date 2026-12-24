/**
 * The day's picks as PrediGol recorded them (GET /daily): up to five, chosen as their matches
 * came within 24 hours, frozen when chosen, kept after kick-off and settled after the match.
 * Never padded: a day with two picks shows two, a day with none says so - and, for today, why
 * (plan UX, A9: the honest sentence and the reason from the published set's own funnel).
 */
import { useState, type ComponentProps, type ReactNode } from "react";
import { useNoPrices } from "@/lib/auth/AuthProvider";
import { Segmented } from "@/components/ui/segmented";
import type { UseQueryResult } from "@tanstack/react-query";
import { ArrowRight, Target, Trophy } from "lucide-react";
import { Link } from "@tanstack/react-router";
import { t } from "@/lib/i18n";
import { cn } from "@/lib/utils";
import { currentLocaleTag, shiftDay } from "@/lib/time";
import type { Envelope } from "@/lib/api/v1/types";
import type { RelatedPick } from "@/lib/api/v1/types_me_today";
import type { DailyBoard } from "@/lib/api/v1/types_records";
import { MineChips } from "@/product/home/MineChips";
import { pickAnchor } from "@/product/home/related";
import {
  Card,
  EmptyState,
  ErrorState,
  SectionHeader,
  SkeletonBlock,
  StaleNote,
} from "@/product/shared/States";
import { EvaluationBadge } from "./Badges";
import { DailyItemCard } from "./DailyItemCard";
import { DayFacts } from "./DayNav";
import { DEFAULT_DAILY_ORDER, orderDaily, type DailyOrder } from "./dailyOrder";
import { noPickView, type NoPickLoad } from "./noPick";
import { DayHighlights } from "@/product/shared/DayHighlights";
import { NoPickState } from "./NoPickState";
import { TransparencyLink } from "@/product/transparency/TransparencyLink";

type BoardQuery = UseQueryResult<Envelope<DailyBoard>>;

/** «Picks de hoy», «Picks de ayer», «Picks del 4 de diciembre» (lámina K08): the set's title says its day. */
function dayTitle(day: string, today: string): string {
  if (day === today) return t("records.daily.titleToday");
  if (day === shiftDay(today, -1)) return t("records.daily.titleYesterday");
  const date = new Intl.DateTimeFormat(currentLocaleTag(), {
    day: "numeric",
    month: "long",
    timeZone: "America/Bogota",
  }).format(new Date(`${day}T12:00:00Z`));
  return t("records.daily.titleDay", { date });
}

export function EvaluationNote() {
  return (
    <div
      data-testid="evaluation-note"
      className="flex flex-wrap items-start gap-2 rounded-lg border border-info/30 bg-info-soft/60 px-3 py-2 text-xs text-info"
    >
      <EvaluationBadge />
      <span className="min-w-0 flex-1">{t("records.evaluation.body")}</span>
    </div>
  );
}

/** The shape of what comes: Home's picks are a sliding row on a phone (a card and the edge of the next), the page's a grid. */
function Skeleton({ count, home = false }: { count: number; home?: boolean }) {
  return (
    <div
      role="status"
      aria-busy="true"
      aria-label={t("common.loading")}
      className={
        home
          ? "-mx-4 flex gap-3 overflow-hidden px-4 md:mx-0 md:grid md:grid-cols-2 md:gap-4 md:px-0 @5xl:grid-cols-3"
          : "grid grid-cols-1 gap-3 sm:grid-cols-2 @5xl:grid-cols-3"
      }
    >
      {Array.from({ length: count }, (_, i) => (
        <SkeletonBlock
          key={i}
          className={home ? "h-72 w-[88%] max-w-[23rem] shrink-0 md:w-auto md:max-w-none" : "h-72"}
        />
      ))}
    </div>
  );
}

/** The picks of the day: none for a reader in «solo fútbol» or a pause (PM-14-07), and its route is not asked. */
export function DailySetBlock(props: ComponentProps<typeof DailySetBlockBody>) {
  if (useNoPrices()) return null;
  return <DailySetBlockBody {...props} />;
}

function DailySetBlockBody({
  query,
  variant = "page",
  title,
  nav,
  noPick,
  highlights = true,
  mine,
}: {
  query: BoardQuery;
  variant?: "page" | "home";
  /** A title of its own (Home's "Ayer · aún por terminar"). */
  title?: string | undefined;
  /**
   * The page's day (its strip of days is in the page's header, láminas K01/K08): the set says which day it is, its date
   * and what it came to; the previous days' sets stay readable, never gone.
   */
  nav?: { day: string; today: string } | undefined;
  /** Today's set: why it is empty (GET /today). Not for another day, never for the evaluation records. */
  noPick?: NoPickLoad | undefined;
  /** On a day without picks, whether «Lo más interesante de hoy» goes under the reason (Inicio turns it off when «Qué se juega» already says the same). */
  highlights?: boolean | undefined;
  /**
   * Home, with favourites (plan de Inicio, 3.4): which of these picks are the reader's, by rank. Each gets its chip and the
   * anchor «Para ti» takes the reader to; the card itself is the same for everyone.
   */
  mine?: ReadonlyMap<number, RelatedPick> | undefined;
}) {
  const board = query.data?.data;
  const [order, setOrder] = useState<DailyOrder>(variant === "page" ? "time" : DEFAULT_DAILY_ORDER);
  const raw = board?.set?.items ?? [];
  // «Mejores primero / Por hora / Por valor» (lámina K01): las mismas selecciones en otro orden; el rango de cada tarjeta
  // sigue siendo el de PrediGol. En Inicio y en la columna lateral va siempre del mejor al quinto (AP-K01).
  const items = orderDaily(raw, variant === "page" ? order : "best");
  const evaluation = board?.evaluation_mode ?? false;
  const reason = board?.reason ?? (evaluation ? "no_shadow_picks" : "no_qualified_picks");
  // a day gone by is not told as today: «Ese día no hubo picks de PrediGol» (UX-424)
  const past = !!nav && nav.day < nav.today;

  let body: ReactNode;
  if (query.isPending) {
    body = <Skeleton count={3} home={variant === "home"} />;
  } else if (query.isError && !board) {
    body = (
      <Card>
        <ErrorState error={query.error} onRetry={() => void query.refetch()} />
      </Card>
    );
  } else if (items.length === 0 && noPick && !evaluation) {
    body = (
      <>
        <NoPickState load={noPick} more={<TransparencyLink />} />
        {highlights && noPickView(noPick.status === "ok" ? noPick.value : null).kind === "none" ? (
          <div className="mt-6">
            <DayHighlights />
          </div>
        ) : null}
      </>
    );
  } else if (items.length === 0) {
    body = (
      <Card>
        <EmptyState
          icon={<Trophy aria-hidden className="h-6 w-6" />}
          title={t(
            past && reason === "no_qualified_picks"
              ? "records.daily.reason.no_qualified_picks_past"
              : `records.daily.reason.${reason}`,
          )}
          body={t("records.daily.emptyBody")}
        />
      </Card>
    );
  } else if (variant === "home") {
    // Every pick of the day on its full card - the owner's decision of 13-dic-2026: UX-315 had followed láminas I01/I06 (the best
    // one full, the others compact), and the owner wants them all whole, as before. A carousel on a phone, a grid from 768 px, the
    // way to Picks at its end, and how a price reaches Mi parlay under the list.
    body = (
      <>
        <ul
          aria-label={t("records.daily.list")}
          data-testid="daily-list"
          className="-mx-4 flex snap-x snap-mandatory scroll-px-4 gap-3 overflow-x-auto px-4 pb-1 [scrollbar-width:none] md:mx-0 md:grid md:grid-cols-2 md:gap-4 md:overflow-visible md:px-0 md:pb-0 @5xl:grid-cols-3 [&::-webkit-scrollbar]:hidden"
        >
          {items.map((item) => {
            const own = mine?.get(item.rank);
            const ours = own && own.fixture_id === item.match.fixture_id ? own : undefined;
            return (
              <li
                key={item.rank}
                id={ours ? pickAnchor(item.rank) : undefined}
                data-mine={ours ? "true" : undefined}
                className="w-[88%] max-w-[23rem] shrink-0 snap-start rounded-xl text-caption transition-shadow data-[highlight=true]:ring-2 data-[highlight=true]:ring-primary md:w-auto md:max-w-none"
              >
                {ours ? <MineChips related={ours} /> : null}
                <DailyItemCard item={item} compact evaluation={evaluation} />
              </li>
            );
          })}
          <li className="w-40 shrink-0 snap-start md:w-auto">
            <Link
              to="/picks"
              data-testid="daily-all-tile"
              className="flex h-full min-h-[9rem] flex-col items-center justify-center gap-2.5 rounded-xl border border-dashed border-border-strong p-5 text-center text-sm font-medium text-muted-foreground transition-colors hover:border-primary/50 hover:text-foreground focus-visible:outline-none focus-visible:ring-1 focus-visible:ring-ring"
            >
              <span className="flex h-10 w-10 items-center justify-center rounded-full bg-elevated text-primary">
                <ArrowRight aria-hidden className="h-5 w-5" />
              </span>
              {t("home.picks.allTile")}
            </Link>
          </li>
        </ul>
        <p className="text-caption text-muted-foreground" data-testid="daily-hint">
          {t("records.row.hint")}
        </p>
      </>
    );
  } else {
    body = (
      <>
        <div
          className="grid grid-cols-1 gap-3 sm:grid-cols-2 @5xl:grid-cols-3"
          data-testid="daily-list"
        >
          {items.map((item) => (
            <DailyItemCard key={item.rank} item={item} evaluation={evaluation} />
          ))}
        </div>
        {items.length < 5 ? (
          <p className="text-caption text-muted-foreground">
            {t(past ? "records.daily.partialPast" : "records.daily.partial", {
              count: items.length,
            })}
          </p>
        ) : null}
      </>
    );
  }

  return (
    <section
      className="space-y-3"
      data-testid="daily-set"
      data-evaluation={evaluation || undefined}
    >
      <div className="flex flex-wrap items-end justify-between gap-2">
        <SectionHeader
          className={cn("min-w-0", variant === "home" && "flex-1")}
          title={title ?? (nav ? dayTitle(nav.day, nav.today) : t("records.daily.title"))}
          // lámina I01: «Picks del día» and «Ver los N»; when it was read is said once, on «El día en PrediGol» (plan UX, A9)
          icon={
            // lámina K08: «Picks de hoy» on its own on the page; Inicio keeps its mark
            variant === "home" ? (
              <Target aria-hidden className="h-4 w-4 shrink-0 text-primary" />
            ) : nav ? undefined : (
              <Trophy aria-hidden className="h-4 w-4 text-gold" />
            )
          }
          action={
            variant === "home"
              ? {
                  label:
                    items.length > 0
                      ? t("home.picks.seeCount", { count: items.length })
                      : t("home.picks.seeAll"),
                  to: "/picks",
                }
              : undefined
          }
        />
        <div className="flex items-center gap-2">
          {variant === "page" && items.length > 1 ? (
            <span aria-hidden className="hidden text-caption text-muted-foreground sm:inline">
              {t("records.daily.orderShort")}
            </span>
          ) : null}
          {variant === "page" && items.length > 1 ? (
            <Segmented
              label={t("records.daily.order")}
              value={order}
              onChange={setOrder}
              testId="daily-order"
              // lámina K08: «Ordenar · Por hora / Por valor»; the rank of each pick stays on its card
              options={[
                { value: "time", label: t("records.daily.byTime") },
                { value: "value", label: t("records.daily.byValue") },
              ]}
            />
          ) : null}
        </div>
      </div>
      {nav ? <DayFacts day={nav.day} today={nav.today} items={items} /> : null}
      {evaluation ? <EvaluationNote /> : null}
      {query.isError && board ? <StaleNote onRetry={() => void query.refetch()} /> : null}
      {body}
    </section>
  );
}

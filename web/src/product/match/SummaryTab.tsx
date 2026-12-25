/**
 * Resumen, by the match's state (plan UX, A9; section 25: what matters first; UX-275: three experiences, one per moment of the
 * match, two columns each at a desk):
 *
 * before kick-off - the pre-match picks in a carousel under the header; left: PrediGol Intelligence (short, the whole
 *                   chronicle is in Análisis), head to head, the forecast, rest and calendar, absences; right: the best
 *                   prices, the match's news and the line-ups - one card each;
 * in play        - left: the match events, minute by minute; right: key figures, the table (live or provisional, with its
 *                  hour), in-play prices (suspended ones locked) and the pre-match picks as they were taken; below,
 *                  «Antes del partido»: form and head to head;
 * after          - the same frame: events; final figures, the table, reference odds from before kick-off, and the picks
 *                  with how they ended; below, form and head to head as they were before the kick-off. The result is
 *                  not told again (the header has it) and the forecast against the result, the post-mortem and the
 *                  chronicle are the Análisis';
 * not played     - what happened (postponed, cancelled, abandoned, awarded), the picks and the match's context.
 */
import { useId } from "react";
import { BarChart3, CalendarX2, Newspaper, Shirt } from "lucide-react";
import { Loading } from "@/components/system/Loading";
import { t } from "@/lib/i18n";
import { Card, EmptyState, ErrorState, SkeletonBlock } from "@/product/shared/States";
import { useNews } from "@/product/news/useNews";
import { byTopic, headline, whenText } from "@/product/news/news";
import { StatusChip } from "@/product/news/NewsCard";
import { whole } from "@/product/shared/whole";
import { CalendarBlock } from "./CalendarBlock";
import { hasTab, type MatchCtx } from "./context";
import { AbsencesBlock, FormBlock, H2HBlock, StandingsBlock } from "./ContextBlocks";
import { EventsBlock } from "./EventsTimeline";
import { ForecastBlock } from "./ForecastBlock";
import { IntelligenceBlock } from "./IntelligenceBlock";
import { OrderedColumns, type OrderedBlock } from "./layouts";
import { KEY_STATS, statRows } from "./model";
import { MatchNeeds } from "./needs/MatchNeeds";
import { usePicksPending } from "./picks";
import { PicksTab, UpcomingPicks } from "./PicksTab";
import { HistoricPricesBlock, LiveOddsBlock, QuickPricesBlock } from "./prices";
import { RefereeBlock } from "./RefereeBlock";
import { Block, CenterSection, MoreButton, StatBars, TeamsLegend } from "./ui";

export { OrderedColumns, type OrderedBlock } from "./layouts";

// ── Key figures ─────────────────────────────────────────────────────────────

export function KeyStatsBlock({ ctx, final = false }: { ctx: MatchCtx; final?: boolean }) {
  const { home, away } = ctx.match;
  return (
    <Block
      title={final ? t("match.stats.final") : t("match.stats.key")}
      icon={<BarChart3 />}
      right={<MoreButton onClick={() => ctx.goTo("stats")}>{t("match.stats.all")}</MoreButton>}
    >
      <CenterSection center={ctx.center} pick={(c) => c.statistics}>
        {(lines) => (
          <div className="space-y-4">
            <TeamsLegend home={home} away={away} />
            <StatBars rows={statRows(lines, KEY_STATS)} />
          </div>
        )}
      </CenterSection>
    </Block>
  );
}

// ── The cards that open another tab: news and line-ups, ONE of each ─────────

/** The match's latest headlines, with how many there are (nothing else of the news is told here). */
export function NewsPreview({ ctx }: { ctx: MatchCtx }) {
  const news = useNews(ctx.fixtureId);
  const items =
    news.status === "success" && news.envelope.status === "ok"
      ? byTopic(news.envelope.data?.items ?? []).slice(0, 2)
      : [];
  return (
    <div data-testid="summary-news-card">
      <Block title={t("match.deepen.rows.news")} icon={<Newspaper />}>
        {/* no news and no line-up are only told once they were asked for (UX-443) */}
        {news.status === "pending" ? (
          <Loading className="space-y-2">
            <SkeletonBlock className="h-4 w-1/3" />
            <SkeletonBlock className="h-4 w-4/5" />
          </Loading>
        ) : news.status === "error" ? (
          <ErrorState error={news.error} onRetry={news.retry} className="py-3" />
        ) : items.length > 0 ? (
          <ul className="divide-y divide-border/70" data-testid="summary-news">
            {items.map((i) => (
              <li
                key={i.id}
                className="space-y-1 py-2.5 first:pt-0"
                data-testid="summary-news-item"
              >
                <p className="flex flex-wrap items-center gap-x-2 gap-y-1">
                  <StatusChip status={i.status} bare />
                  <span className="text-caption text-muted-foreground">{whenText(i)}</span>
                </p>
                <p className="text-sm font-medium leading-snug">{whole(headline(i))}</p>
              </li>
            ))}
          </ul>
        ) : (
          <p className="text-sm text-muted-foreground">{t("match.deepen.noNews")}</p>
        )}
        <MoreButton onClick={() => ctx.goTo("news")}>{t("match.deepen.seeNews")}</MoreButton>
      </Block>
    </div>
  );
}

/** Whether the line-ups are confirmed, and the way to the tab that has them; nothing where the competition does not bring them. */
export function LineupsPreview({ ctx }: { ctx: MatchCtx }) {
  if (!hasTab(ctx, "lineups")) return null;
  const lineups = ctx.center.data?.lineups;
  const confirmed = lineups?.status === "ok" && lineups.data.length > 0;
  return (
    <div data-testid="summary-lineups-card">
      <Block title={t("match.lineups.title")} icon={<Shirt />}>
        {ctx.center.loading ? (
          <Loading>
            <SkeletonBlock className="h-5 w-4/5" />
          </Loading>
        ) : ctx.center.error ? (
          <ErrorState error={ctx.center.error} onRetry={ctx.center.retry} className="py-3" />
        ) : (
          <p className="text-sm text-muted-foreground">
            {confirmed ? t("match.lineups.confirmed") : t("match.deepen.lineupsPending")}
          </p>
        )}
        <MoreButton onClick={() => ctx.goTo("lineups")}>{t("match.lineups.view")}</MoreButton>
      </Block>
    </div>
  );
}

// ── Before the match (form and head to head), under the live and the final Resumen ──

/**
 * «Antes del partido»: form and head to head, side by side, as they were known before the kick-off (the table is not here:
 * the Resumen already shows it in its side column). One column on a phone, two from a container of 40 rem.
 */
export function PreMatchContext({ ctx }: { ctx: MatchCtx }) {
  const titleId = useId();
  return (
    <section aria-labelledby={titleId} className="space-y-3" data-testid="summary-prematch">
      <header>
        <h2 id={titleId} className="font-display text-lg font-semibold tracking-tight">
          {t("match.context.title")}
        </h2>
        <p className="text-caption text-muted-foreground">{t("match.context.subtitle")}</p>
      </header>
      <div className="@container">
        <div
          className="grid grid-cols-1 items-start gap-4 @[40rem]:grid-cols-2"
          data-testid="prematch-row"
        >
          <div className="min-w-0">
            <FormBlock ctx={ctx} />
          </div>
          <div className="min-w-0">
            <H2HBlock ctx={ctx} />
          </div>
        </div>
      </div>
    </section>
  );
}

// ── By state ────────────────────────────────────────────────────────────────

/**
 * Before kick-off, two columns (UX-275; second audit): on the left PrediGol Intelligence, head to head, the forecast, rest and
 * calendar and absences; on the right the picks, one at a time with arrows, then the best prices, the news and the line-ups.
 * On a phone the blocks read in this order: the picks, the reading, what each side needs of the other matches (UX-409, the last day of
 * a table), the forecast, the best prices, head to head, rest and calendar, absences, the news and the line-ups.
 */
function BeforeKickoff({ ctx }: { ctx: MatchCtx }) {
  return (
    <div className="settles space-y-4" data-testid="summary-before">
      {/* lámina P13: the picks, one to three in view, are a band across the page above the two columns, which wait to know whether
          there is one (`settles`) */}
      <div className="empty:hidden" data-testid="summary-picks">
        <UpcomingPicks ctx={ctx} band />
      </div>
      <OrderedColumns
        testId="summary-columns"
        main={[
          { key: "intelligence", node: <IntelligenceBlock ctx={ctx} picks={false} />, order: 2 },
          // UX-409: what each side needs of the other matches, on the last day of a table; nothing in almost every match
          { key: "needs", node: <MatchNeeds ctx={ctx} lead />, order: 3 },
          { key: "h2h", node: <H2HBlock ctx={ctx} />, order: 6 },
          { key: "forecast", node: <ForecastBlock ctx={ctx} />, order: 4 },
          { key: "calendar", node: <CalendarBlock ctx={ctx} />, order: 7 },
          { key: "absences", node: <AbsencesBlock ctx={ctx} />, order: 8 },
          // lámina I03 (BE-122, UX-330): the appointed referee, after the absences; nothing while FBI_REFEREE_BLOCK is off
          { key: "referee", node: <RefereeBlock ctx={ctx} />, order: 8 },
        ]}
        side={[
          { key: "prices", node: <QuickPricesBlock ctx={ctx} />, order: 5 },
          { key: "news", node: <NewsPreview ctx={ctx} />, order: 9 },
          { key: "lineups", node: <LineupsPreview ctx={ctx} />, order: 10 },
        ]}
      />
    </div>
  );
}

/**
 * In play: the events on the left; key figures, the table, in-play prices and the pre-match picks on the right. On a phone
 * the picks come first - as they were taken, with what the match is doing -, then the figures, the events, the table and the
 * prices.
 */
function InPlay({ ctx }: { ctx: MatchCtx }) {
  const holding = usePicksPending(ctx);
  return (
    <div className="space-y-6" data-testid="summary-live-view">
      <OrderedColumns
        testId="summary-live"
        holding={holding}
        main={[{ key: "events", node: <EventsBlock ctx={ctx} />, order: 3 }]}
        side={[
          { key: "stats", node: <KeyStatsBlock ctx={ctx} />, order: 2 },
          { key: "table", node: <StandingsBlock ctx={ctx} />, order: 4 },
          { key: "odds", node: <LiveOddsBlock ctx={ctx} />, order: 5 },
          { key: "picks", node: <PicksTab ctx={ctx} />, order: 1 },
        ]}
      />
      <PreMatchContext ctx={ctx} />
    </div>
  );
}

/** After the match: the same frame as in play, with what was final. */
function AfterMatch({ ctx }: { ctx: MatchCtx }) {
  const holding = usePicksPending(ctx);
  return (
    <div className="space-y-6" data-testid="summary-after">
      <OrderedColumns
        testId="summary-final"
        holding={holding}
        main={[{ key: "events", node: <EventsBlock ctx={ctx} />, order: 3 }]}
        side={[
          { key: "stats", node: <KeyStatsBlock ctx={ctx} final />, order: 2 },
          { key: "table", node: <StandingsBlock ctx={ctx} />, order: 4 },
          { key: "odds", node: <HistoricPricesBlock ctx={ctx} />, order: 5 },
          { key: "picks", node: <PicksTab ctx={ctx} />, order: 1 },
        ]}
      />
      <PreMatchContext ctx={ctx} />
    </div>
  );
}

function NotPlayed({ ctx }: { ctx: MatchCtx }) {
  const key =
    ctx.phase === "postponed" || ctx.phase === "abandoned" || ctx.phase === "not_played"
      ? ctx.phase
      : "cancelled";
  return (
    <div className="space-y-6">
      <Card>
        <EmptyState
          icon={<CalendarX2 aria-hidden className="h-6 w-6" />}
          title={t(`match.notPlayed.${key}`)}
          body={t(`match.notPlayed.${key}Body`)}
        />
      </Card>
      <PicksTab ctx={ctx} />
      <PreMatchContext ctx={ctx} />
    </div>
  );
}

export function SummaryTab({ ctx }: { ctx: MatchCtx }) {
  switch (ctx.phase) {
    case "scheduled":
      return <BeforeKickoff ctx={ctx} />;
    case "live":
      return <InPlay ctx={ctx} />;
    case "postponed":
    case "cancelled":
    case "abandoned":
    case "not_played":
      return <NotPlayed ctx={ctx} />;
    default:
      return <AfterMatch ctx={ctx} />;
  }
}

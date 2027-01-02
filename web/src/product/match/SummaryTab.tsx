/**
 * Resumen, by the match's state (plan UX, A9; section 25: what matters first; UX-275: three experiences, one per moment of the
 * match, two columns each at a desk):
 *
 * before kick-off - the pre-match picks in a carousel under the header; left: PrediGol Intelligence (short, the whole
 *                   chronicle is in Análisis) and the forecast; right: the best prices, «Antes del partido» (a line for each
 *                   thing to know, with the way to the whole of it) and the match's news;
 * in play        - left: the match events, minute by minute, and the pre-match picks as they were taken, with their why; right: key
 *                  figures, the table (live or provisional, with its hour) and in-play prices (suspended ones locked); below,
 *                  closed, how the two arrived: form and head to head;
 * after          - the same frame: events and the picks with how they ended; final figures, the table and reference odds from before
 *                  kick-off; below, closed, form and head to head as they were before the kick-off. The result is not told again (the
 *                  header has it) and the forecast against the result, the post-mortem and the chronicle are the Análisis';
 * not played     - what happened (postponed, cancelled, abandoned, awarded), the picks and the match's context.
 */
import { BarChart3, CalendarX2, Newspaper } from "lucide-react";
import { Loading } from "@/components/system/Loading";
import { t } from "@/lib/i18n";
import { Card, EmptyState, ErrorState, SkeletonBlock } from "@/product/shared/States";
import { useNews } from "@/product/news/useNews";
import { byTopic, headline, whenText } from "@/product/news/news";
import { StatusChip } from "@/product/news/NewsCard";
import { whole } from "@/product/shared/whole";
import type { MatchCtx } from "./context";
import { FormBlock, H2HBlock, StandingsBlock } from "./ContextBlocks";
import { EventsBlock } from "./EventsTimeline";
import { ForecastBlock } from "./ForecastBlock";
import { IntelligenceBlock } from "./IntelligenceBlock";
import { OrderedColumns, type OrderedBlock } from "./layouts";
import { KEY_STATS, statRows } from "./model";
import { MatchFacts } from "./MatchFacts";
import { MatchStreaksBlock } from "@/product/streaks/MatchStreaks";
import { MatchVoteBlock } from "@/product/votes/MatchVote";
import { MatchNeeds } from "./needs/MatchNeeds";
import { MatchServesBlock } from "@/product/serves/blocks";
import { useHadPicks, usePicksPending } from "./picks";
import { PicksTab, UpcomingPicks } from "./PicksTab";
import { HistoricPricesBlock, LiveOddsBlock, QuickPricesBlock } from "./prices";
import { broughtBy } from "./stats/coverage";
import { Block, CenterSection, Fold, MoreButton, StatBars, TeamsLegend } from "./ui";

export { OrderedColumns, type OrderedBlock } from "./layouts";

// ── Key figures ─────────────────────────────────────────────────────────────

export function KeyStatsBlock({ ctx, final = false }: { ctx: MatchCtx; final?: boolean }) {
  const { home, away } = ctx.match;
  // «Ver todas» of a match that brought none opened a section without one (UX-646)
  const none = ctx.center.data !== null && !broughtBy(ctx.center.data).has("team_stats");
  return (
    <Block
      title={final ? t("match.stats.final") : t("match.stats.key")}
      icon={<BarChart3 />}
      right={
        none ? null : (
          <MoreButton onClick={() => ctx.goTo("stats")}>{t("match.stats.all")}</MoreButton>
        )
      }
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

// ── The card that opens another tab: the news ──────────────────────────────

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

// ── Before the match (form and head to head), under the live and the final Resumen ──

/**
 * «Cómo llegaban los dos equipos»: form and head to head, side by side, as they were known before the kick-off (the table is not here:
 * the Resumen already shows it in its side column). One column on a phone, two from a container of 40 rem. Closed until it is asked for
 * (UX-505): it was four screens of the past under a match that is being played or over.
 */
export function PreMatchContext({ ctx }: { ctx: MatchCtx }) {
  return (
    <Fold title={t("match.context.title")} testId="summary-prematch">
      <PreMatchRow ctx={ctx} />
    </Fold>
  );
}

/** What it opens. */
export function PreMatchRow({ ctx }: { ctx: MatchCtx }) {
  return (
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
  );
}

// ── By state ────────────────────────────────────────────────────────────────

/** «¿Quién gana?» of this match (UX-527): its two sides as the header writes them. */
function VoteBlock({ ctx, coming = false }: { ctx: MatchCtx; coming?: boolean }) {
  return <MatchVoteBlock fixtureId={ctx.fixtureId} teams={ctx.match} coming={coming} />;
}

/**
 * Before kick-off (UX-275; UX-505, the owner's review of 25-dic): what matters first and nothing twice. On the left the forecast - who
 * wins is what a reader comes for -, their own vote (UX-527) and the chronicle; on the right the best prices, «Antes del partido» - who is
 * missing, head to head, rest, the referee and the line-ups, a line each with the way to the whole of it - and the news. On a phone they
 * read in this order: the picks, the forecast, the vote, the chronicle, what each side needs of the other matches (UX-409, the last day of a
 * table), the best prices, «Antes del partido», where each result leaves the two in the table (UX-532), what they arrive repeating
 * (UX-522) and the news.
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
          { key: "forecast", node: <ForecastBlock ctx={ctx} />, order: 2 },
          { key: "vote", node: <VoteBlock ctx={ctx} coming />, order: 3 },
          { key: "intelligence", node: <IntelligenceBlock ctx={ctx} picks={false} />, order: 4 },
          // UX-409: what each side needs of the other matches, on the last day of a table; nothing in almost every match
          { key: "needs", node: <MatchNeeds ctx={ctx} lead />, order: 5 },
        ]}
        side={[
          { key: "prices", node: <QuickPricesBlock ctx={ctx} />, order: 6 },
          { key: "facts", node: <MatchFacts ctx={ctx} />, order: 7 },
          { key: "serves", node: <MatchServesBlock ctx={ctx} />, order: 8 },
          { key: "streaks", node: <MatchStreaksBlock fixtureId={ctx.fixtureId} />, order: 9 },
          { key: "news", node: <NewsPreview ctx={ctx} />, order: 10 },
        ]}
      />
    </div>
  );
}

/**
 * What goes under the events at a desk, for neither column to end long before the other (UX-588, UX-599): the picks of the match, with their
 * why the tallest of the page, or, without any - almost every match -, these blocks: the events alone were a card over nothing beside the
 * figures, the table and the prices. On a phone each is where `order` says, either way.
 */
function useUnderEvents(ctx: MatchCtx, blocks: readonly OrderedBlock[]) {
  return useHadPicks(ctx) ? { main: [], side: blocks } : { main: blocks, side: [] };
}

/**
 * In play: the events on the left and, under them, the pre-match picks or the in-play prices (`useUnderEvents`); key figures and the table on
 * the right. On a phone the picks come first - as they were taken, with what the match is doing -, then the events (what happened, before how
 * much of it there was; UX-505), the figures, the table, the prices and, for who voted, their vote (UX-527).
 */
function InPlay({ ctx }: { ctx: MatchCtx }) {
  const holding = usePicksPending(ctx);
  const under = useUnderEvents(ctx, [
    { key: "odds", node: <LiveOddsBlock ctx={ctx} />, order: 5 },
    { key: "vote", node: <VoteBlock ctx={ctx} />, order: 6 },
  ]);
  return (
    <div className="space-y-6" data-testid="summary-live-view">
      <OrderedColumns
        testId="summary-live"
        holding={holding}
        main={[
          { key: "events", node: <EventsBlock ctx={ctx} />, order: 2 },
          ...under.main,
          { key: "picks", node: <PicksTab ctx={ctx} />, order: 1 },
        ]}
        side={[
          { key: "stats", node: <KeyStatsBlock ctx={ctx} />, order: 3 },
          { key: "table", node: <StandingsBlock ctx={ctx} />, order: 4 },
          ...under.side,
        ]}
      />
      <PreMatchContext ctx={ctx} />
    </div>
  );
}

/** After the match: the same frame as in play, with what was final; after the events, whether the reader's vote was right (UX-527). */
function AfterMatch({ ctx }: { ctx: MatchCtx }) {
  const holding = usePicksPending(ctx);
  const under = useUnderEvents(ctx, [
    { key: "odds", node: <HistoricPricesBlock ctx={ctx} />, order: 6 },
  ]);
  return (
    <div className="space-y-6" data-testid="summary-after">
      <OrderedColumns
        testId="summary-final"
        holding={holding}
        main={[
          { key: "events", node: <EventsBlock ctx={ctx} />, order: 2 },
          ...under.main,
          { key: "picks", node: <PicksTab ctx={ctx} />, order: 1 },
        ]}
        side={[
          // a match whose result is awaited may still be being played: its figures are not the final ones yet
          {
            key: "stats",
            node: <KeyStatsBlock ctx={ctx} final={ctx.phase !== "awaiting"} />,
            order: 4,
          },
          { key: "table", node: <StandingsBlock ctx={ctx} />, order: 5 },
          ...under.side,
          { key: "vote", node: <VoteBlock ctx={ctx} />, order: 3 },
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

/**
 * Postpartido (plan UX, A9 - the base - and B4), since UX-275 the third part of the Análisis tab: what happened in a match that
 * is over, set against what PrediGol said before it. The result itself is in the header and how each pick ended in the
 * Resumen's carousel, so neither is told again here. It holds: what happened against what PrediGol and the bookmakers expected
 * (`Expected`, one table since UX-505); what happened put together (plan F7: the score and the best of the match - the internal layers
 * stay the owner's); how each pick PrediGol published ended and why - the match's own facts as the post-mortem found them, never what
 * it judges; how what the reader saved ended, with its units; and the news published once it had started.
 * Facts only: the forecast is not re-written after the fact and a pick is never re-priced.
 */
import { Suspense } from "react";
import { Link } from "@tanstack/react-router";
import { useQuery } from "@tanstack/react-query";
import { BookmarkCheck, ChevronRight, Newspaper, Scale } from "lucide-react";
import { lazily } from "@/lib/onDemand";
import { cn } from "@/lib/utils";
import { t } from "@/lib/i18n";
import { formatOdds } from "@/lib/i18n/format";
import { live } from "@/lib/api/v1/queries";
import { useNoPrices, usePreviewParam } from "@/lib/auth/AuthProvider";
import type { PostmatchPick } from "@/lib/api/v1/types_postmatch";
import type { UserPick } from "@/lib/api/v1/types_records";
import { NewsCard } from "@/product/news/NewsCard";
import { useNews } from "@/product/news/useNews";
import { OriginLabel, ResultBadge, Units } from "@/product/records/Badges";
import { pickHeading, selectionLabel } from "@/product/shared/markets";
import { ErrorState, LoadingBlock } from "@/product/shared/States";
import type { MatchCtx } from "./context";
import { ExpectedBlock } from "./Expected";
import {
  causeLines,
  causesEmptyText,
  chancesText,
  newsAfterKickoff,
  outcomeText,
  type Sides,
} from "./postmatch";
import { useUsefulMoment } from "@/product/feedback/moments";
import { KnowledgeBlock } from "./KnowledgeBlock";
import { OrderedColumns, type OrderedBlock } from "./layouts";
import { useTransparencyOpen } from "@/product/transparency/useTransparencyOpen";
import { Block } from "./ui";

// only the admin sees them: a reader does not download them (UX-349)
const Postmortems = lazily(() => import("./Postmortems").then((m) => ({ default: m.Postmortems })));

function sidesOf(ctx: MatchCtx): Sides {
  return { home: ctx.match.home.name, away: ctx.match.away.name };
}

/** A saved pick's line: what, at what price, and how it ended - or that it waits for the official result. */
export function SavedOutcome({ pick, sides }: { pick: UserPick; sides: Sides }) {
  const label = selectionLabel({
    market_key: pick.market_key,
    selection: pick.selection,
    line: pick.line,
    home: sides.home,
    away: sides.away,
  });
  const price = pick.user_odds ?? pick.odds;
  return (
    <li
      className="space-y-1 border-t border-border/70 pt-2.5 first:border-t-0 first:pt-0"
      data-testid="postmatch-saved-pick"
      data-status={pick.status}
    >
      <div className="flex flex-wrap items-center justify-between gap-x-3 gap-y-1">
        <span className="min-w-0 break-words text-sm font-semibold">{label}</span>
        <ResultBadge status={pick.status} />
      </div>
      <div className="flex flex-wrap items-center gap-x-3 gap-y-1 text-caption text-muted-foreground">
        <OriginLabel origin={pick.origin === "predigol_pick" ? "predigol" : "mine"} />
        {price ? (
          <span className="numeric">
            {pick.user_odds
              ? t("match.postmatch.saved.yourPrice", { odds: formatOdds(pick.user_odds) })
              : t("match.postmatch.saved.price", { odds: formatOdds(price) })}
          </span>
        ) : null}
        {pick.status !== "PENDING" ? <Units value={pick.profit_units} /> : null}
      </div>
      {pick.status === "PENDING" ? (
        <p className="text-caption text-subtle-foreground">{t("match.postmatch.saved.pending")}</p>
      ) : pick.corrections?.length ? (
        <p className="text-caption text-subtle-foreground">
          {t("match.postmatch.saved.corrected")}
        </p>
      ) : null}
    </li>
  );
}

/**
 * Under a pick's card in the Postpartido: why it ended as it did - how it ended, the chances it had, and the facts of the match
 * behind it, each for it or against it; or that nothing out of the ordinary explains it, or that the analysis is not written yet.
 */
export function PublishedWhy({ pick, sides }: { pick: PostmatchPick; sides: Sides }) {
  const lines = causeLines(pick, sides);
  const empty = lines.length ? null : causesEmptyText(pick);
  return (
    <div
      className="space-y-1.5"
      data-testid="postmatch-why-pick"
      data-result={pick.result ?? "pending"}
      data-analysed={pick.analysed ? "true" : "false"}
    >
      <p className="text-caption font-semibold uppercase tracking-wider text-muted-foreground">
        {t("match.postmatch.why.cardTitle")}
      </p>
      <p className="text-sm leading-relaxed" data-testid="postmatch-why-outcome">
        {outcomeText(pick)} {chancesText(pick)}
      </p>
      {lines.length ? (
        <ul className="space-y-1" data-testid="postmatch-why-causes">
          {lines.map((line, i) => (
            <li
              key={i}
              className="flex items-start gap-2 text-sm leading-relaxed text-foreground/90"
            >
              {line.effect === "neutral" ? (
                <span
                  aria-hidden
                  className="mt-2 h-1.5 w-1.5 shrink-0 rounded-full bg-muted-foreground"
                />
              ) : (
                <span
                  className={cn(
                    "mt-0.5 shrink-0 rounded border px-1 text-micro font-semibold uppercase tracking-wider",
                    line.effect === "for"
                      ? "border-positive/40 text-positive"
                      : "border-negative/40 text-negative",
                  )}
                  data-testid="postmatch-why-effect"
                  data-effect={line.effect}
                >
                  {t(`match.postmatch.why.effect.${line.effect}`)}
                </span>
              )}
              <span className="min-w-0 break-words">{line.text}</span>
            </li>
          ))}
        </ul>
      ) : empty ? (
        <p className="text-caption text-subtle-foreground" data-testid="postmatch-why-empty">
          {empty}
        </p>
      ) : null}
    </div>
  );
}

/** What the reader saved on the match, each with its settlement - nothing while they saved nothing here. */
function SavedBlock({ saved, sides }: { saved: UserPick[]; sides: Sides }) {
  if (!saved.length) return null;
  return (
    <Block title={t("match.postmatch.saved.title")} icon={<BookmarkCheck />}>
      <p className="mb-2.5 text-caption text-muted-foreground">
        {t("match.postmatch.saved.intro")}
      </p>
      <ul className="space-y-2.5" data-testid="postmatch-saved">
        {saved.map((pick) => (
          <SavedOutcome key={pick.id} pick={pick} sides={sides} />
        ))}
      </ul>
      <MyPicksLink />
    </Block>
  );
}

/** The news first published after the kick-off, when there are any (the rest stay in Noticias). */
function NewsAfter({ ctx }: { ctx: MatchCtx }) {
  const load = useNews(ctx.fixtureId);
  if (load.status !== "success" || load.envelope.status !== "ok" || !load.envelope.data)
    return null;
  const items = newsAfterKickoff(load.envelope.data.items, ctx.match.kickoff_at);
  if (!items.length) return null;
  return (
    <Block title={t("match.postmatch.news.title")} icon={<Newspaper />}>
      <p className="mb-2.5 text-caption text-muted-foreground">{t("match.postmatch.news.intro")}</p>
      <div className="space-y-2.5" data-testid="postmatch-news">
        {items.map((item) => (
          <NewsCard key={item.id} item={item} />
        ))}
      </div>
    </Block>
  );
}

/** The way to «Cómo le va a PrediGol» (sheet P10): only while that page is open to this reader. */
function TrackRecordLink() {
  const open = useTransparencyOpen();
  if (!open) return null;
  return (
    <Link
      to="/transparency"
      data-testid="postmatch-track"
      className="flex min-h-11 items-center justify-between gap-3 rounded-xl border border-border bg-card px-4 py-2 transition-colors hover:bg-elevated/60"
    >
      <span>
        <span className="block text-sm font-semibold">{t("transparency.page.title")}</span>
        <span className="block text-caption text-muted-foreground">
          {t("match.postmatch.trackBody")}
        </span>
      </span>
      <ChevronRight aria-hidden className="h-4 w-4 shrink-0 text-subtle-foreground" />
    </Link>
  );
}

function MyPicksLink() {
  return (
    <Link
      to="/my-picks"
      data-testid="postmatch-my-picks"
      className="tap-y relative mt-2 inline-flex min-h-8 items-center gap-1 text-xs font-semibold text-primary hover:underline focus-visible:outline-none focus-visible:ring-1 focus-visible:ring-ring"
    >
      {t("match.postmatch.myPicksAction")}
      <ChevronRight aria-hidden className="h-3.5 w-3.5" />
    </Link>
  );
}

/** Each pick PrediGol published before the match, with why it ended as it did - the match's own facts, never a re-pricing. */
function PickReasons({ ctx, picks }: { ctx: MatchCtx; picks: PostmatchPick[] }) {
  const sides = sidesOf(ctx);
  // with none, one line (UX-505): it was a card with a title, a box and a note on how the reasons are found
  if (picks.length === 0)
    return (
      <p className="px-1 text-sm text-muted-foreground" data-testid="postmatch-no-picks">
        {t("match.analysisTab.pickWhyNone")}
      </p>
    );
  return (
    <Block title={t("match.analysisTab.pickWhyTitle")} icon={<Scale />}>
      <ul className="space-y-4" data-testid="postmatch-pick-reasons">
        {picks.map((pick) => (
          <li
            key={pick.pick_id}
            className="space-y-2 border-t border-border/70 pt-3 first:border-t-0 first:pt-0"
            data-testid="postmatch-pick-reason"
          >
            <p className="break-words text-sm font-semibold">
              {
                pickHeading({
                  market_key: pick.market_key,
                  selection: pick.selection,
                  line: pick.line,
                  home: sides.home,
                  away: sides.away,
                }).choice
              }
            </p>
            <PublishedWhy pick={pick} sides={sides} />
          </li>
        ))}
      </ul>
    </Block>
  );
}

/**
 * «Después del partido» of the Análisis (UX-275): what happened put together, the forecast against the result, why each pick
 * ended as it did and, for the owner, the AI's post-mortem; at the side what the reader saved, the news published after the
 * kick-off and the ways to «Cómo le va a PrediGol» and Mis picks. Nothing here is the result again. In «solo fútbol», what
 * happened, the forecast and the news: the picks are neither drawn nor asked for.
 */
export function PostmatchAnalysis({ ctx }: { ctx: MatchCtx }) {
  const preview = usePreviewParam();
  const noPrices = useNoPrices();
  // a result seen: a useful moment, after which the monthly survey may come (plan UX, B6)
  useUsefulMoment("result_seen", ctx.phase === "finished");
  // GET /matches/{id}/postmatch: what the reader saved, and how and why each published pick ended (plan UX, B4). Nothing of it
  // while the owner keeps the after-match from readers (FBI_KNOWLEDGE_USERS=0): the base blocks say what there is.
  const q = useQuery({ ...live.matchPostmatch(ctx.fixtureId, preview), enabled: !noPrices });
  const data = q.data?.status === "ok" ? q.data.data : null;
  const sides = sidesOf(ctx);
  const news: OrderedBlock = { key: "news", node: <NewsAfter ctx={ctx} />, order: 6 };
  // what was expected against what happened, first: it is what this tab is for (UX-505)
  const expected: OrderedBlock = { key: "forecast", node: <ExpectedBlock ctx={ctx} />, order: 1 };
  // what happened, put together once its data stopped changing (plan F7)
  const score: OrderedBlock = { key: "knowledge", node: <KnowledgeBlock ctx={ctx} />, order: 2 };
  const main: OrderedBlock[] = [
    expected,
    {
      key: "reasons",
      node: q.isPending ? (
        <LoadingBlock className="h-24" />
      ) : q.isError ? (
        <ErrorState error={q.error} onRetry={() => void q.refetch()} className="py-4" />
      ) : data ? (
        <PickReasons ctx={ctx} picks={data.published} />
      ) : null,
      order: 3,
    },
    {
      key: "postmortems",
      node: ctx.showAdmin ? (
        <Suspense fallback={<LoadingBlock className="h-24" />}>
          <Postmortems ctx={ctx} />
        </Suspense>
      ) : null,
      order: 4,
    },
  ];
  const side: OrderedBlock[] = [
    score,
    {
      key: "saved",
      node: data ? <SavedBlock saved={data.saved} sides={sides} /> : null,
      order: 5,
    },
    news,
    // the record counts published picks: under a match without any it led to nothing of this match (UX-505)
    { key: "track", node: data?.published.length ? <TrackRecordLink /> : null, order: 7 },
  ];
  return (
    <div data-testid="postmatch">
      <OrderedColumns
        testId="postmatch-columns"
        main={noPrices ? [expected, news] : main}
        side={noPrices ? [score] : side}
      />
    </div>
  );
}

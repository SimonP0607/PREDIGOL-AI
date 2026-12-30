/**
 * The picks of a match (REVIEW PREDIGOL, point 4; plan UX, A9: in the Resumen before and during the match - the published
 * ones with their state - and in the Postpartido once it is over).
 *
 * before kick-off  every qualified pick of the match, the best value first, in a horizontal carousel (UX-275) - only when there is one
 *                  (inside PrediGol Intelligence, plan Partidos y Match Center, R2-R3);
 * after kick-off   the picks PrediGol made before it, as they were taken, with what the match is doing and,
 *                  at the end, their result (En juego / Ganado / Perdido) - never re-priced.
 *
 * Under them, before and after, the whole justification of one of them (UX-431, láminas P22), when Intelligence wrote it.
 */
import type { ReactNode } from "react";
import { History } from "lucide-react";
import { Loading } from "@/components/system/Loading";
import { useNoPrices } from "@/lib/auth/AuthProvider";
import { cn } from "@/lib/utils";
import { t } from "@/lib/i18n";
import { PICK_GRID_HOST, ShadowBadge } from "@/product/shared/Bits";
import { Carousel } from "@/product/shared/Carousel";
import type { PickCard as PickCardData, StartedPick } from "@/lib/api/v1/types_product";
import { ErrorState, SkeletonBlock, LoadingBlock } from "@/product/shared/States";
import type { MatchCtx } from "./context";
import { isIdeaPick } from "@/product/ideas/ideaId";
import { FullWhySection } from "@/product/picks/FullWhySection";
import { marketName, selectionLabel } from "@/product/shared/markets";
import { matchPicks, useMatchPicks } from "./picks";
import { Block, SectionNote } from "./ui";
import { MatchPickSlide, TakenPickSlide } from "./MatchPickSlide";
import { PickAnchor, useFocusedPick } from "./pickFocus";
import { useToldPick, type ToldBelow } from "./toldPick";

export type UpcomingPicksLoad =
  | { status: "pending" }
  | { status: "error"; error: unknown; retry?: (() => void) | undefined }
  | {
      status: "success";
      /** This match's picks on the board, the best value first. */
      picks: PickCardData[];
      /** The owner's shadow preview: the picks in evaluation, labelled as such. */
      shadow: boolean;
      /** The board's own ranking (its «top»), for each pick's number. */
      top: readonly PickCardData[];
    };

/** «Goles totales · Más de 2,5»: which pick the text under the band is about; «Ambos marcan: Sí» names its market by itself (UX-584). */
export function pickName(
  p: Pick<PickCardData | StartedPick, "market_key" | "selection" | "line" | "home" | "away">,
): string {
  const label = selectionLabel({
    market_key: p.market_key,
    selection: p.selection,
    line: p.line,
    home: p.home.name,
    away: p.away.name,
  });
  const market = marketName(p.market_key);
  return label.startsWith(market) ? label : `${market} · ${label}`;
}

/**
 * The picks of a match before kick-off, inside PrediGol Intelligence (plan Partidos y Match Center, R2-R3): the ones PrediGol
 * published, and ONLY when there is one - no picks is no block and no notice (a reader is never told that selections are in
 * evaluation). With the owner's shadow preview on, the picks in evaluation, each labelled. Apart from the query, so that a
 * test can render it with a stub card.
 */
export function UpcomingPicksView({
  load,
  renderPick,
  focused = null,
  band = false,
}: {
  load: UpcomingPicksLoad;
  /**
   * The full-width band above the Resumen's columns (lámina P13): its own title, one to three compact cards in view as the
   * width allows, no notes on the two probabilities (the band's cards show no probability).
   */
  band?: boolean;
  /** Kept for the callers that name the match; the carousel starts at the first pick on its own. */
  resetKey?: string;
  renderPick: (
    pick: PickCardData,
    rank: number | undefined,
    shadow: boolean,
    focused: boolean,
    below: ToldBelow | null,
  ) => ReactNode;
  /** The pick a link names («Más sobre este pick», `?pick=`): brought into view, marked, its why opened. */
  focused?: number | null;
}) {
  const picks = load.status === "success" ? load.picks : [];
  const shadow = load.status === "success" && load.shadow;
  const { told, several, below, onView } = useToldPick(picks, focused);
  if (load.status === "pending") {
    return (
      <Loading data-testid="match-picks-loading">
        {/* over the Resumen it is all there is under the match until it is known whether there are any */}
        <SkeletonBlock className={band ? "h-64" : "h-24"} />
      </Loading>
    );
  }
  if (load.status === "error") {
    return <ErrorState error={load.error} onRetry={load.retry} className="py-4" />;
  }
  if (picks.length === 0) {
    // The owner's preview says the board was looked at; a reader gets nothing at all.
    return shadow ? <SectionNote>{t("match.picks.noneShadow")}</SectionNote> : null;
  }
  const rankOf = new Map(load.top.map((p, i) => [p.pick_id, i + 1]));
  // they came out of the match's reading (UX-581): ordered by their reasons, not by their value
  const readings = picks.every((p) => isIdeaPick(p.pick_id));
  // a match's only pick has its why beside it at a desk, and not two thirds of a row with nothing (UX-584)
  const beside = band && told !== null && !several;
  const cards = (
    <section
      aria-label={shadow ? t("match.intelligence.picksShadow") : t("match.intelligence.picks")}
      data-testid="match-picks"
      data-shadow={shadow ? "true" : "false"}
      className={cn(
        PICK_GRID_HOST,
        "space-y-3 rounded-lg",
        beside && "flex flex-col",
        shadow && "border border-info/40 p-3",
      )}
    >
      {band ? (
        <div className="space-y-1">
          <div className="flex items-center gap-2">
            <h2 className="text-subheading font-semibold">
              {shadow ? t("match.intelligence.picksShadow") : t("match.picksBand.title")}
            </h2>
            {shadow ? <ShadowBadge compact /> : null}
          </div>
          {/* one alone is not first of anything */}
          {picks.length > 1 ? (
            <p className="text-caption text-muted-foreground">
              {t(readings ? "match.picksBand.subtitleReading" : "match.picksBand.subtitle")}
            </p>
          ) : null}
        </div>
      ) : (
        <>
          <div className="flex items-center justify-between gap-3">
            <h3 className="text-caption font-semibold uppercase tracking-[0.08em] text-muted-foreground">
              {shadow ? t("match.intelligence.picksShadow") : t("match.intelligence.picks")}
            </h3>
            {shadow ? <ShadowBadge compact /> : null}
          </div>
          {shadow ? null : (
            <p className="text-caption text-muted-foreground">{t("match.picksTab.intro")}</p>
          )}
        </>
      )}
      {/* The two probabilities (plan Partidos y Match Center, decision 4): a pick's probability comes from the decision
          layer's model and the forecast's from its own, so the same selection can carry two numbers on one page; each
          says where it comes from instead of looking like a mistake. The picks of a reading carry the page's own (UX-581). */}
      {band || readings ? null : (
        <p className="text-caption text-muted-foreground" data-testid="match-picks-origin">
          {t("match.intelligence.picksOrigin")}
        </p>
      )}
      <Carousel
        label={t("match.carousel.picksLabel")}
        slideLabel={(place, total) => t("match.carousel.slideOf", { place, total })}
        single={!band}
        stretch={band}
        className={beside ? "-mb-1 flex flex-1 flex-col *:last:flex-1" : undefined}
        onView={onView}
      >
        {picks.map((p) => {
          const under = band ? below(p.pick_id) : null;
          return (
            <PickAnchor
              key={p.pick_id}
              pickId={p.pick_id}
              focused={focused === p.pick_id}
              marked={focused === p.pick_id && !under}
            >
              {renderPick(p, rankOf.get(p.pick_id), shadow, focused === p.pick_id, under)}
            </PickAnchor>
          );
        })}
      </Carousel>
    </section>
  );
  if (!band) return cards;
  return (
    <div className="@container">
      <div
        className={cn(
          "space-y-5",
          beside &&
            "@[64rem]:grid @[64rem]:grid-cols-[minmax(0,1fr)_minmax(0,2fr)] @[64rem]:gap-5 @[64rem]:space-y-0",
        )}
        data-testid="match-picks-band"
      >
        {cards}
        {told ? (
          <FullWhySection
            pickId={told.pick.pick_id}
            why={told.why}
            name={several ? pickName(told.pick) : null}
            model={told.pick.p_model}
            market={told.pick.p_market}
          />
        ) : null}
      </div>
    </div>
  );
}

/**
 * The match's picks before kick-off, from the picks board (`/picks`), as PrediGol Intelligence shows them. A reader in «solo fútbol» or a
 * pause (PM-14-07) gets nothing, and their route, which answers 403, is not asked.
 */
export function UpcomingPicks(props: { ctx: MatchCtx; band?: boolean }) {
  return useNoPrices() ? null : <Upcoming {...props} />;
}

function Upcoming({ ctx, band = false }: { ctx: MatchCtx; band?: boolean }) {
  const q = useMatchPicks(ctx);
  const focused = useFocusedPick();
  const board = q.data?.data;
  const load: UpcomingPicksLoad = q.isPending
    ? { status: "pending" }
    : q.isError
      ? { status: "error", error: q.error, retry: () => void q.refetch() }
      : {
          status: "success",
          picks: matchPicks(board, Number(ctx.fixtureId)),
          shadow: board?.source === "shadow_preview",
          top: board?.top ?? [],
        };
  return (
    <UpcomingPicksView
      load={load}
      focused={focused}
      band={band}
      renderPick={(p, _rank, _shadow, isFocused, below) => (
        <MatchPickSlide pick={p} autoOpenWhy={isFocused} below={below} />
      )}
    />
  );
}

function Taken({ ctx, why }: { ctx: MatchCtx; why?: ((pickId: number) => ReactNode) | undefined }) {
  const q = useMatchPicks(ctx);
  const board = q.data?.data;
  const shadow = board?.source === "shadow_preview";
  const picks = (board?.started ?? []).filter((p) => p.fixture_id === Number(ctx.fixtureId));
  const focused = useFocusedPick();
  const { told, several, below, onView } = useToldPick(picks, focused);
  // UX-505: a reader who opens a match that had none does not start by reading so; the owner's preview does say it
  if (q.isSuccess && picks.length === 0 && !shadow) return null;
  const cards = (
    <Block
      title={t("match.picksTab.takenTitle")}
      icon={<History />}
      right={shadow ? <ShadowBadge /> : null}
      className={cn(shadow && "border-info/40")}
    >
      {q.isPending ? (
        <LoadingBlock className="h-40" />
      ) : q.isError ? (
        <ErrorState error={q.error} onRetry={() => void q.refetch()} className="py-5" />
      ) : picks.length === 0 ? (
        <SectionNote>{t("match.picks.noneStarted")}</SectionNote>
      ) : (
        <div className={cn(PICK_GRID_HOST, "space-y-3")} data-testid="prematch-picks">
          {/* láminas P14/P15: one line on what these are, then the compact cards; the probabilities are in each pick's why */}
          <p className="text-caption text-muted-foreground">{t("match.picks.prematchHelp")}</p>
          <Carousel
            label={t("match.carousel.takenLabel")}
            slideLabel={(place, total) => t("match.carousel.slideOf", { place, total })}
            stretch
            onView={onView}
          >
            {picks.map((p) => {
              const under = below(p.pick_id);
              return (
                <PickAnchor
                  key={p.pick_id}
                  pickId={p.pick_id}
                  focused={focused === p.pick_id}
                  marked={focused === p.pick_id && !under}
                >
                  <TakenPickSlide
                    pick={p}
                    shadow={shadow}
                    autoOpenWhy={focused === p.pick_id}
                    below={under}
                    footer={why?.(p.pick_id)}
                  />
                </PickAnchor>
              );
            })}
          </Carousel>
        </div>
      )}
    </Block>
  );
  return (
    <div className="space-y-5">
      {cards}
      {told ? (
        <FullWhySection
          pickId={told.pick.pick_id}
          why={told.why}
          name={several ? pickName(told.pick) : null}
          model={told.pick.p_model}
          market={told.pick.p_market}
          started
        />
      ) : null}
    </div>
  );
}

/**
 * ``why``: in the Postpartido, what each pick taken before kick-off gets under its card - how it ended and the facts of the match
 * behind it (plan UX, B4).
 */
export function PicksTab({
  ctx,
  why,
}: {
  ctx: MatchCtx;
  why?: ((pickId: number) => ReactNode) | undefined;
}) {
  // «solo fútbol» or a pause (PM-14-07): the picks of the match are not shown (and not asked for: their route answers 403)
  if (useNoPrices()) return null;
  if (ctx.phase === "scheduled") return <UpcomingPicks ctx={ctx} />;
  return <Taken ctx={ctx} why={why} />;
}

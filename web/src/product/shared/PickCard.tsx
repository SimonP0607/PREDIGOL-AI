/**
 * One pick as the product shows it: the match, the selection, the best price now and
 * the two numbers that justify it (model vs market, expected value) - nothing more.
 * Research fields (model version, lineage, rule) live in the Admin Console.
 */
import type { ComponentProps, ReactNode } from "react";
import { Link } from "@tanstack/react-router";
import { cn } from "@/lib/utils";
import { t } from "@/lib/i18n";
import { serverWhy } from "./serverWhy";
import { fmtSignedPp } from "@/lib/i18n/format";
import type { PickCard as PickCardData } from "@/lib/api/v1/types_product";
import { CompetitionTag, Matchup } from "@/components/football/Logos";
import { Hint } from "@/components/system/Hint";
import { GlossaryTerm } from "@/components/system/GlossaryTerm";
import { track } from "@/lib/track";
import { useNoPrices } from "@/lib/auth/AuthProvider";
import { ExplainButton } from "@/product/explain/ExplainSheet";
import { WhyPickLink } from "@/product/picks/WhyPick";
import { PickDetailLink } from "@/product/picks/PickDetailLink";
import { PickBrief } from "@/product/picks/PickBrief";
import { PickNewsLine } from "@/product/picks/PickNewsLine";
import { t as pickWhy } from "@/product/picks/pickWhyText";
import { SaveToggle, SelectablePrice } from "@/product/odds/SelectablePrice";
import { pickableOfCard } from "@/product/records/pickable";
import {
  ASK_BUTTON,
  EvBadge,
  Freshness,
  Kickoff,
  OddsPill,
  ProbCompare,
  ShadowBadge,
  TAG,
} from "./Bits";
import { gateReason, marketName, selectionLabel } from "./markets";
import { PickWhyLine } from "./PickWhy";
import { onGoldCard } from "./userStatus";
import { UserStatusBadge } from "./UserStatusBadge";

/** The card's link to the match, or - on the match's own page - a plain box: it would link to the page it is on. */
function Wrapper({
  linked,
  fixtureId,
  onClick,
  children,
}: {
  linked: boolean;
  fixtureId: number;
  onClick: () => void;
  children: ReactNode;
}) {
  if (!linked) return <div className="block flex-1 rounded-feature">{children}</div>;
  // The whole card opens the match while its price is a button (design K01): the link lies under the content and the price
  // sits above it, so no button is inside a link. «Ver detalle» below is the keyboard's way in.
  return (
    <div className="relative block flex-1 rounded-feature">
      <Link
        to="/matches/$fixtureId"
        params={{ fixtureId: String(fixtureId) }}
        onClick={onClick}
        aria-hidden
        tabIndex={-1}
        data-testid="pick-card-link"
        className="absolute inset-0 z-0 rounded-feature"
      />
      <div className="pointer-events-none relative">{children}</div>
    </div>
  );
}

/** A pick is a bet to place: a reader in «solo fútbol» or a pause (PM-14-07) is shown none, wherever the card would be drawn. */
export function PickCard(props: ComponentProps<typeof PickCardBody>) {
  if (useNoPrices()) return null;
  return <PickCardBody {...props} />;
}

function PickCardBody({
  pick,
  rank,
  shadow = false,
  compact = false,
  className,
  actions,
  why,
  autoOpenWhy = false,
  hideMatch = false,
  onMatch = false,
  choosable = false,
}: {
  pick: PickCardData;
  /** 1-5 for the Top 5. */
  rank?: number | undefined;
  /** Built from the admin's shadow preview: labelled, never a recommendation. */
  shadow?: boolean;
  compact?: boolean;
  className?: string | undefined;
  /** Save / add to parlay: below the card's link, never inside it. */
  actions?: ReactNode;
  /** Why the reader is shown it (plan UX, B2): «Sigues a Nacional», «Tu liga» - one line under the teams. */
  why?: ReactNode;
  /** The explanation opens by itself: the reader came from «Más sobre este pick» (plan de Inicio, 2.3). */
  autoOpenWhy?: boolean;
  /** Inside the match's own page the league and the teams are the page's header: not said again (sheet P11). */
  hideMatch?: boolean;
  /**
   * The card sits inside the match's own page (second audit): it does not link to the page it is on, its price is the
   * yellow one with «+» that puts it in Mi parlay (no second price at the bottom), and «¿Por qué este pick?» gives way to
   * the reason in brief and the way to the Análisis.
   */
  onMatch?: boolean;
  /**
   * Its price is the yellow one with «+» that puts it in Mi parlay and a bookmark saves it (design K01): the list of all the
   * selections, with no second price row at the bottom. Always so on the match's own page.
   */
  choosable?: boolean;
}) {
  const own = onMatch || choosable;
  const whyText = serverWhy(pick.why);
  const label = selectionLabel({
    market_key: pick.market_key,
    selection: pick.selection,
    line: pick.line,
    home: pick.home.name,
    away: pick.away.name,
  });
  // «Noche de partido» (the system's sheet 4, plan maestro UX/UI 2026, PR-13): what PrediGol recommends is drawn on the
  // gold card, its seal first. The rule is the one the seal already follows; the card adds no state of its own.
  const recommended = onGoldCard(pick);
  return (
    <div
      data-testid="pick-card"
      data-recommended={recommended || undefined}
      className={cn(
        "group flex flex-col rounded-feature transition-colors",
        recommended ? "surface-gold hairline-gold" : "card-surface hover:border-border-strong",
        !pick.value_now && "opacity-80",
        className,
      )}
    >
      <Wrapper
        linked={!onMatch}
        fixtureId={pick.fixture_id}
        onClick={() => track("pick_opened", { pick_id: pick.pick_id })}
      >
        {/* The seal and the hour share the first line; the hour drops below when a narrow card cannot hold both. */}
        <div className="flex flex-wrap items-start gap-x-2 gap-y-1.5 px-4 pt-4">
          <div className="flex min-w-0 items-start gap-2">
            {rank ? (
              <span
                aria-label={`#${rank}`}
                className="numeric flex h-6 w-6 shrink-0 items-center justify-center rounded-full bg-gold text-xs font-extrabold leading-none text-gold-foreground"
              >
                {rank}
              </span>
            ) : null}
            {/* Plan UX, B3: the state a reader is shown, in words (the one table). */}
            <UserStatusBadge state={pick} />
          </div>
          <div className="ml-auto flex min-w-0 flex-wrap items-center justify-end gap-1.5 pt-0.5">
            {shadow ? <ShadowBadge compact /> : null}
            <Kickoff at={pick.kickoff_at} />
          </div>
        </div>

        {hideMatch ? null : (
          <div className="px-4 pt-2.5">
            {/* The league whole, on its own line (plan PICKS, U1: the name broke letter by letter beside «SHADOW»). */}
            <CompetitionTag
              name={pick.competition.name}
              logo={pick.competition.logo_url}
              flag={pick.competition.flag_url}
              country={pick.competition.country}
            />
            {/* Home above away, every name whole (mobile UX audit). */}
            <Matchup
              home={{ name: pick.home.name, logo: pick.home.logo_url }}
              away={{ name: pick.away.name, logo: pick.away.logo_url }}
              className="mt-2"
            />
          </div>
        )}
        {why ? <div className="flex min-w-0 px-4 pt-1.5">{why}</div> : null}

        <div className={cn("px-4", compact ? "pb-2 pt-3" : "pb-2.5 pt-3.5")}>
          <div className="flex items-end justify-between gap-3">
            <div className="min-w-0">
              <div className="text-overline text-muted-foreground">
                {marketName(pick.market_key)}
              </div>
              <div
                className={cn("mt-1 break-words", compact ? "text-subheading" : "text-heading")}
                data-testid="pick-selection"
              >
                {label}
              </div>
            </div>
            {/* Reference odds: no bookmaker for a reader (plan PICKS, D6); the owner finds it in the audit. */}
            {own ? (
              <span className="pointer-events-auto relative z-10">
                <SelectablePrice sel={pickableOfCard(pick)} best={pick.value_now} size="md" />
              </span>
            ) : (
              <OddsPill odds={pick.best_odds} best={pick.value_now} size={compact ? "md" : "lg"} />
            )}
          </div>

          {!compact ? (
            <ProbCompare model={pick.p_model} market={pick.p_market} className="mt-3.5" />
          ) : whyText ? (
            // IA-277: with Intelligence's short why present, it is the card's reason as it comes - never the distance to the
            // market, which is not a reason (IA-270).
            <p
              className="mt-2.5 text-sm leading-snug text-muted-foreground"
              data-testid="pick-server-why"
            >
              {whyText}
            </p>
          ) : (
            <PickWhyLine model={pick.p_model} market={pick.p_market} className="mt-2.5" />
          )}
          {!pick.value_now && pick.value_reason ? (
            <p className="mt-2 text-caption text-warning">{gateReason(pick.value_reason)}</p>
          ) : null}
        </div>
      </Wrapper>
      {/* The figures with their help, beside the card's link and not inside it (plan UX, A1, defect F16): a tap, a
          hover or the keyboard opens each definition without opening the match. */}
      <div
        className="flex flex-wrap items-center gap-x-2 gap-y-1.5 px-4 pb-2.5"
        data-testid="pick-card-figures"
      >
        {pick.plausibility === "anomalia_datos" ? (
          <Hint text={pickWhy("pickwhy.anomaly.hint")} className="no-underline">
            <span className={cn(TAG, "text-warning")} data-testid="pick-anomaly">
              {pickWhy("pickwhy.anomaly.tag")}
            </span>
          </Hint>
        ) : (
          <>
            <GlossaryTerm term="expectedValue" className="no-underline">
              <EvBadge ev={pick.ev} hint={false} />
            </GlossaryTerm>
            {pick.edge !== null ? (
              <GlossaryTerm term="edge" className={cn(TAG, "no-underline")}>
                {t("common.edge")} {fmtSignedPp(pick.edge)}
              </GlossaryTerm>
            ) : null}
          </>
        )}
        <Hint text={t(`common.freshnessLevel.${pick.freshness}`)} className="ml-auto no-underline">
          <Freshness at={pick.price_at} level={pick.freshness} hint={false} />
        </Hint>
      </div>
      <div className={cn("flex flex-wrap gap-2 px-4", compact ? "pb-3" : "pb-3.5")}>
        {onMatch ? null : (
          <WhyPickLink
            pickId={pick.pick_id}
            fixtureId={pick.fixture_id}
            why={pick.why}
            autoOpen={autoOpenWhy}
            className={ASK_BUTTON}
          />
        )}
        <ExplainButton
          entity="pick"
          itemId={pick.pick_id}
          testId="explain-pick"
          className={ASK_BUTTON}
        />
        {/* The way in and the bookmark stay together when the row breaks (a narrow card in two columns). */}
        {choosable && !onMatch ? (
          <div className="flex flex-1 basis-auto items-center gap-2">
            <PickDetailLink pickId={pick.pick_id} />
            <SaveToggle sel={pickableOfCard(pick)} label={label} />
          </div>
        ) : (
          <PickDetailLink pickId={pick.pick_id} />
        )}
      </div>
      {pick.news && pick.news.length > 0 && !compact && !onMatch ? (
        <PickNewsLine news={pick.news} className="px-4 pb-3" />
      ) : null}
      {onMatch ? (
        <div className="border-t border-border/70 px-4 py-3">
          <PickBrief
            pickId={pick.pick_id}
            fixtureId={pick.fixture_id}
            why={pick.why ?? null}
            news={pick.news ?? null}
          />
        </div>
      ) : null}
      {actions ? <div className="border-t border-border/70 px-4 py-2.5">{actions}</div> : null}
    </div>
  );
}

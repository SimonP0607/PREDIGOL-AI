/**
 * What a row of «Más picks con valor» opens to (UX-510): what the row does not say - its league, its state, one reason, the news that
 * bears on it, what PrediGol gives it against the bookmakers, how old its odds are - and what can be done with it. The pick, its match
 * and its price are the row's: they are not said twice. Gold only for what PrediGol recommends and still has value (UX-002).
 */
import { Link } from "@tanstack/react-router";
import { CompetitionTag } from "@/components/football/Logos";
import { Hint } from "@/components/system/Hint";
import type { PickCard } from "@/lib/api/v1/types_product";
import { t } from "@/lib/i18n";
import { formatRelative } from "@/lib/time";
import { track } from "@/lib/track";
import { cn } from "@/lib/utils";
import { SaveToggle } from "@/product/odds/SelectablePrice";
import { pickableOfCard } from "@/product/records/pickable";
import { ProbCompare, ShadowBadge, TAG } from "@/product/shared/Bits";
import { EdgeWords } from "@/product/shared/EdgeWords";
import { gateReason } from "@/product/shared/markets";
import { PickWhyLine } from "@/product/shared/PickWhy";
import { serverWhy } from "@/product/shared/serverWhy";
import { onGoldCard } from "@/product/shared/userStatus";
import { UserStatusBadge } from "@/product/shared/UserStatusBadge";
import { PickNewsLine } from "./PickNewsLine";
import { t as pickWhy } from "./pickWhyText";
import { WhyPickLink } from "./WhyPick";

export function PickDetails({
  pick,
  label,
  shadow = false,
}: {
  pick: PickCard;
  /** «Gana Sevilla»: what the bookmark saves. */
  label: string;
  /** From the admin's shadow preview: labelled, never a recommendation. */
  shadow?: boolean;
}) {
  const why = serverWhy(pick.why);
  const gold = onGoldCard(pick);
  // a price flagged as a data problem says nothing of its value (IA-279)
  const odd = pick.plausibility === "anomalia_datos";
  return (
    <div
      data-testid="pick-card"
      data-recommended={gold || undefined}
      className={cn(
        "space-y-3 rounded-feature p-4",
        gold ? "surface-gold hairline-gold" : "card-surface",
      )}
    >
      <div className="flex flex-wrap items-start justify-between gap-x-3 gap-y-2">
        <UserStatusBadge state={pick} />
        <div className="flex min-w-0 items-center gap-2">
          {shadow ? <ShadowBadge compact /> : null}
          <CompetitionTag
            name={pick.competition.name}
            logo={pick.competition.logo_url}
            flag={pick.competition.flag_url}
            country={pick.competition.country}
          />
        </div>
      </div>
      {why ? (
        <p className="text-sm leading-snug text-foreground-soft" data-testid="pick-server-why">
          {why}
        </p>
      ) : (
        <PickWhyLine model={pick.p_model} market={pick.p_market} />
      )}
      <PickNewsLine news={pick.news} />
      <ProbCompare model={pick.p_model} market={pick.p_market} />
      <div
        className="-mt-1 flex flex-wrap items-baseline justify-between gap-x-3 gap-y-1"
        data-testid="pick-card-figures"
      >
        {odd ? (
          <Hint text={pickWhy("pickwhy.anomaly.hint")} className="no-underline">
            <span className={cn(TAG, "text-warning")} data-testid="pick-anomaly">
              {pickWhy("pickwhy.anomaly.tag")}
            </span>
          </Hint>
        ) : (
          <EdgeWords pickId={pick.pick_id} model={pick.p_model} market={pick.p_market} />
        )}
        {pick.price_at ? (
          <span className="ml-auto text-caption text-subtle-foreground">
            {t("records.card.readAt", { when: formatRelative(pick.price_at) })}
          </span>
        ) : null}
      </div>
      {!pick.value_now && pick.value_reason ? (
        <p className="text-caption text-warning">{gateReason(pick.value_reason)}</p>
      ) : null}
      <div className="flex flex-wrap items-center gap-2">
        <WhyPickLink pickId={pick.pick_id} fixtureId={pick.fixture_id} why={pick.why} />
        <Link
          to="/matches/$fixtureId"
          params={{ fixtureId: String(pick.fixture_id) }}
          onClick={() => track("pick_opened", { pick_id: pick.pick_id })}
          data-testid="pick-match"
          className="tap-y relative inline-flex min-h-9 items-center rounded-full border border-border-strong px-3 text-xs font-semibold transition-colors hover:bg-elevated focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
        >
          {t("records.slip.openMatch")}
        </Link>
        <span className="ml-auto">
          <SaveToggle sel={pickableOfCard(pick)} label={label} />
        </span>
      </div>
    </div>
  );
}

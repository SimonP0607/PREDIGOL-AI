/**
 * The automatic parlay builder's answer (REVIEW point 15; in plain words since UX-513): the parlay, how likely it is, and - one tap away -
 * how its selections were chosen; or why there is none, and what to change.
 */
import { useState } from "react";
import { useNavigate } from "@tanstack/react-router";
import { useMutation } from "@tanstack/react-query";
import { Check, ChevronDown, ListX } from "lucide-react";
import { toast } from "@/lib/toast";
import { buttonVariants } from "@/components/ui/button";
import { t } from "@/lib/i18n";
import { formatOdds, fmtPct, toNumber } from "@/lib/i18n/format";
import { formatDate, formatRelative } from "@/lib/time";
import { v1 } from "@/lib/api/v1/client";
import type { BuiltParlay } from "@/lib/api/v1/types_builder";
import { ShadowBadge } from "@/product/shared/Bits";
import { errorMessage } from "@/product/shared/States";
import { hundredsText, RiskPill } from "@/product/records/chance";
import { useRefreshMine } from "@/product/records/hooks";
import { useSlip } from "@/product/records/slipContext";
import { GlossaryTerm } from "@/components/system/GlossaryTerm";
import { adviceFor, builtToSlip, legsBody, termsFor } from "./builderForm";
import { LegRow } from "./LegRow";
import { viewOfBuilt } from "./legs";
import { noneText } from "./noneText";
import { track } from "@/lib/track";

/** How the selections were chosen, a line each: what they came from, and what is asked of each and of them together. */
function chosenLines(body: BuiltParlay): string[] {
  const f = body.funnel;
  const why = "parlays.builder.result.why";
  return [
    t(`${why}.funnel`, { passing: f.passing, combinable: f.combinable, matches: f.matches }),
    t(`${why}.value`),
    t(`${why}.apart`),
    t(`${why}.cap`, { max: formatOdds(f.max_odds ?? null) }),
    t(`${why}.better`),
    t(`${why}.news`),
    ...(body.correlated_pairs > 0 ? [t(`${why}.together`, { count: body.correlated_pairs })] : []),
  ];
}

export function Result({ body }: { body: BuiltParlay }) {
  const slip = useSlip();
  const navigate = useNavigate();
  const refresh = useRefreshMine();
  const [saved, setSaved] = useState(false);
  const save = useMutation({
    mutationFn: () =>
      v1.createParlay({
        name: t("parlays.builder.savedName", { date: formatDate(new Date().toISOString()) }).slice(
          0,
          80,
        ),
        legs: legsBody(body.legs),
      }),
    onSuccess: () => {
      setSaved(true);
      track("parlay_created", { legs: Math.min(Math.max(body.legs.length, 1), 30) });
      toast.success(t("parlays.builder.savedToast"), {
        action: {
          label: t("parlays.builder.seeMine"),
          onClick: () => void navigate({ to: "/my-picks", hash: "my-parlays" }),
        },
      });
      void refresh();
    },
    onError: (e) => toast.error(errorMessage(e)),
  });
  const shadow = body.source === "shadow_preview";
  const p = toNumber(body.p_all_low);
  const market = toNumber(body.p_all_market);
  const open = () => {
    if (slip.legs.length) toast(t("parlays.builder.replacedSlip"));
    slip.load(builtToSlip(body.legs));
    slip.setOpen(true);
    toast.success(t("parlays.builder.loadedToast"));
  };
  return (
    <div data-testid="builder-result" data-status={body.status}>
      <div className="flex items-start justify-between gap-3 px-4 pb-3 pt-4 sm:px-5">
        <div className="min-w-0 space-y-1">
          <h3 className="font-display text-base font-semibold">
            {t("parlays.builder.result.title")}
          </h3>
          <p className="text-caption text-muted-foreground">
            {t("parlays.legs", { count: body.legs.length })}
          </p>
          {shadow ? <ShadowBadge /> : null}
        </div>
        <p className="shrink-0 text-right">
          <span
            className="numeric block font-display text-2xl font-bold leading-none text-gold-strong"
            data-testid="builder-combined-odds"
          >
            {formatOdds(body.combined_odds)}
          </span>
          <span className="mt-1 block text-caption text-muted-foreground">
            {t("parlays.totalOdds")}
          </span>
        </p>
      </div>
      {shadow ? (
        <p className="px-4 pb-3 text-caption text-info sm:px-5">
          {t("parlays.builder.result.shadow")}
        </p>
      ) : null}
      <ol
        aria-label={t("parlays.legsList")}
        className="divide-y divide-border/60 border-y border-border/60"
      >
        {body.legs.map((leg, i) => (
          <LegRow key={`${leg.fixture_id}-${leg.pick_id}`} leg={viewOfBuilt(leg, i + 1)} />
        ))}
      </ol>
      <div className="space-y-4 px-4 py-4 sm:px-5" data-testid="builder-summary">
        <div className="space-y-1.5">
          <p className="text-sm font-semibold" title={t("parlays.builder.result.allHelp")}>
            {t("parlays.builder.result.all")}
          </p>
          <p className="flex flex-wrap items-baseline gap-x-5 gap-y-1">
            {(
              [
                [p, "records.slip.sum.ours"],
                [market, "records.slip.sum.market"],
              ] as const
            ).map(([value, whose]) =>
              value === null ? null : (
                <span key={whose} className="inline-flex items-baseline gap-1.5">
                  <b className="numeric text-lg font-semibold">
                    {fmtPct(value, value < 0.01 ? 2 : 0)}
                  </b>
                  <span className="text-caption text-muted-foreground">{t(whose)}</span>
                </span>
              ),
            )}
          </p>
          {p === null ? null : (
            <p className="text-sm text-muted-foreground" data-testid="builder-means">
              {hundredsText(p)}
            </p>
          )}
          {body.risk ? <RiskPill risk={body.risk} testId="builder-risk" /> : null}
          {body.prices_as_of ? (
            <p className="text-caption text-subtle-foreground">
              {t("parlays.builder.result.pricesAt", { when: formatRelative(body.prices_as_of) })}
            </p>
          ) : null}
        </div>
        <div className="flex flex-wrap gap-2">
          <button
            type="button"
            onClick={() => save.mutate()}
            disabled={saved || save.isPending}
            data-testid="builder-save"
            className={buttonVariants({ variant: "primary" })}
          >
            {saved ? <Check aria-hidden className="h-4 w-4" /> : null}
            {saved
              ? t("parlays.builder.saved")
              : save.isPending
                ? t("parlays.builder.saving")
                : t("parlays.builder.save")}
          </button>
          <button
            type="button"
            onClick={open}
            data-testid="builder-open-slip"
            className={buttonVariants({ variant: "secondary" })}
          >
            {t("parlays.builder.openSlip")}
          </button>
        </div>
        <details className="group/h" data-testid="builder-how">
          <summary className="inline-flex min-h-11 cursor-pointer list-none items-center gap-1 text-sm font-semibold text-primary focus-visible:outline-none focus-visible:ring-1 focus-visible:ring-ring [&::-webkit-details-marker]:hidden">
            {t("parlays.builder.result.why.title")}
            <ChevronDown
              aria-hidden
              className="h-4 w-4 transition-transform group-open/h:rotate-180"
            />
          </summary>
          <ul className="space-y-1.5 pt-1 text-caption text-muted-foreground">
            {chosenLines(body).map((line) => (
              <li key={line} className="flex items-start gap-1.5">
                <Check aria-hidden className="mt-0.5 h-3 w-3 shrink-0 text-primary" />
                <span>{line}</span>
              </li>
            ))}
          </ul>
        </details>
      </div>
    </div>
  );
}

export function NoParlay({ body }: { body: BuiltParlay }) {
  return (
    <div
      data-testid="builder-result"
      data-status={body.status}
      data-reason={body.reason ?? "no_candidates"}
      className="flex items-start gap-3 px-4 py-5 sm:px-5"
    >
      <span
        aria-hidden
        className="flex h-10 w-10 shrink-0 items-center justify-center rounded-full border border-border-strong bg-elevated text-subtle-foreground"
      >
        <ListX className="h-5 w-5" />
      </span>
      <div className="min-w-0 space-y-1.5 pt-0.5">
        <p className="text-sm font-semibold">{t("parlays.builder.none.title")}</p>
        <p className="text-sm text-muted-foreground">{noneText(body)}</p>
        <p className="text-sm text-muted-foreground">
          {t(`parlays.builder.advice.${adviceFor(body.reason)}`)}
        </p>
        <p
          className="flex flex-wrap items-center gap-x-2 gap-y-1 text-caption text-muted-foreground"
          data-testid="builder-terms"
        >
          <span>{t("parlays.builder.more_about")}</span>
          {termsFor(body.reason).map((term) => (
            <GlossaryTerm key={term} term={term} />
          ))}
        </p>
      </div>
    </div>
  );
}

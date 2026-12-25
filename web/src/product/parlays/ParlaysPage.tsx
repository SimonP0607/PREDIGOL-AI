/**
 * Parlays: the day's parlay and the multi-day parlay as PrediGol recorded them - built once,
 * frozen, followed to their result, each selection with why it is there - the automatic builder
 * (REVIEW point 15: the user's filters, PrediGol's rule), the way to build one's own (point 16)
 * and how they are chosen. With too few selections worth combining there is no parlay: never a
 * padded one.
 */
import { SECTION_TITLE } from "@/product/shared/pageTitle";
import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import {
  BadgeCheck,
  Check,
  ChevronDown,
  ChevronRight,
  History,
  Info,
  Layers,
  ListX,
  Sigma,
  TriangleAlert,
  Unlink,
} from "lucide-react";
import { Link } from "@tanstack/react-router";
import type { LucideIcon } from "lucide-react";
import { t } from "@/lib/i18n";
import { cn } from "@/lib/utils";
import { live } from "@/lib/api/v1/queries";
import { useAuth, usePreviewParam } from "@/lib/auth/AuthProvider";
import type { ParlayRecord, RecordKind } from "@/lib/api/v1/types_records";
import { GlossaryTerm } from "@/components/system/GlossaryTerm";
import { Card, ErrorState, PageTitle, LoadingBlock } from "@/product/shared/States";
import { ShadowToggle } from "@/product/shared/ShadowToggle";
import { EvaluationNote } from "@/product/records/DailySetBlock";
import { ParlayRecordCard } from "@/product/records/ParlayRecordCard";
import { useSlip } from "@/product/records/slipContext";
import { AddToSlipButton } from "./AddToSlipButton";
import { CopyParlayButton } from "./CopyParlayButton";
import { MultiDayNotes } from "./MultiDayNotes";
import { t as more } from "./moreText";
import { BuilderSheet } from "./BuilderSheet";
import { ParlayWhyBlock } from "./ParlayWhyBlock";
import { KindSwitch, kindVisibility } from "./KindSwitch";
import { useGuideScreen } from "@/product/guides/context";

function RuleGroup({
  icon: Icon,
  title,
  lines,
}: {
  icon: LucideIcon;
  title: string;
  lines: string[];
}) {
  return (
    <div>
      <h3 className="flex items-center gap-2 text-sm font-semibold">
        <Icon aria-hidden className="h-4 w-4 shrink-0 text-gold" />
        {title}
      </h3>
      <ul className="mt-2.5 space-y-2">
        {lines.map((line) => (
          <li key={line} className="flex items-start gap-2 text-sm text-muted-foreground">
            <Check aria-hidden className="mt-0.5 h-3.5 w-3.5 shrink-0 text-primary" />
            <span>{line}</span>
          </li>
        ))}
      </ul>
    </div>
  );
}

function HowWeBuild() {
  return (
    <details className="group rounded-xl border border-border bg-card" data-testid="parlays-how">
      <summary className="flex min-h-12 cursor-pointer list-none items-center justify-between gap-3 rounded-xl px-4 py-3 text-sm font-semibold transition-colors hover:bg-elevated/40 focus-visible:outline-none focus-visible:ring-1 focus-visible:ring-ring sm:px-5 [&::-webkit-details-marker]:hidden">
        <span className="flex items-center gap-2">
          <Info aria-hidden className="h-4 w-4 shrink-0 text-primary" />
          {t("parlays.how.title")}
        </span>
        <ChevronDown
          aria-hidden
          className="h-4 w-4 shrink-0 text-muted-foreground transition-transform group-open:rotate-180"
        />
      </summary>
      <div className="grid gap-5 border-t border-border px-4 py-5 sm:px-5">
        <RuleGroup
          icon={BadgeCheck}
          title={t("parlays.how.value.title")}
          lines={[
            t("parlays.how.value.qualified"),
            t("parlays.how.value.fresh"),
            t("parlays.how.value.ev"),
            t("parlays.how.value.consensus"),
            t("parlays.how.value.books"),
            t("parlays.how.value.interval"),
            t("parlays.how.value.risk"),
            t("parlays.how.value.ai"),
          ]}
        />
        <RuleGroup
          icon={Unlink}
          title={t("parlays.how.independence.title")}
          lines={[
            t("parlays.how.independence.oneMatch"),
            t("parlays.how.independence.noTeam"),
            t("parlays.how.independence.perCompetition"),
            t("parlays.how.independence.noQuarter"),
            t("parlays.how.independence.measured"),
          ]}
        />
        <RuleGroup
          icon={Sigma}
          title={t("parlays.how.choice.title")}
          lines={[
            t("parlays.how.choice.growth"),
            t("parlays.how.choice.positive"),
            t("parlays.how.choice.frozen"),
          ]}
        />
        <RuleGroup
          icon={ListX}
          title={t("parlays.how.noPadding.title")}
          lines={[t("parlays.how.noPadding.body")]}
        />
      </div>
    </details>
  );
}

function BuildYourOwn() {
  const slip = useSlip();
  return (
    <Card className="flex flex-wrap items-center justify-between gap-3 px-4 py-4 sm:px-5">
      <div className="min-w-0">
        <p className="font-display text-sm font-semibold">{t("parlays.own.title")}</p>
        <p className="mt-0.5 text-xs text-muted-foreground">{t("parlays.own.body")}</p>
      </div>
      <button
        type="button"
        onClick={() => slip.setOpen(true)}
        data-testid="parlays-build-own"
        data-guide="parlays-own"
        className="inline-flex min-h-10 items-center gap-1.5 rounded-full border border-gold/50 bg-gold-soft px-4 text-sm font-semibold text-gold-strong transition-colors hover:bg-gold-soft/70 pointer-coarse:min-h-11"
      >
        <Layers aria-hidden className="h-4 w-4" />
        {t("records.mine.parlays.build")}
        {slip.legs.length > 0 ? (
          <span
            data-testid="parlays-own-count"
            className="numeric ml-0.5 inline-flex h-5 min-w-5 items-center justify-center rounded-full bg-gold px-1.5 text-xs font-bold text-gold-foreground"
          >
            {slip.legs.length}
          </span>
        ) : null}
      </button>
    </Card>
  );
}

const KINDS: readonly RecordKind[] = ["daily", "multiday"];

/** Under a parlay PrediGol recorded: the way into Mi parlay and «Copiar» (sheet L01). */
function ParlayActions({ kind, parlay }: { kind: RecordKind; parlay: ParlayRecord | null }) {
  if (!parlay || parlay.legs.length === 0) return null;
  return (
    <div className="flex items-stretch gap-2 border-t border-gold/20 px-4 py-3 sm:px-5">
      <div className="min-w-0 flex-1">
        <AddToSlipButton parlay={parlay} bare />
      </div>
      <CopyParlayButton parlay={parlay} kind={kind} />
    </div>
  );
}

/** The parlays' history lives in Mis picks (sheet L05, kept there in production). */
function HistoryLink() {
  return (
    <Link
      to="/parlays/history"
      data-testid="parlays-history-link"
      className="flex items-center gap-3 rounded-xl border border-border bg-card px-4 py-3.5 transition-colors hover:bg-elevated/40 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring sm:px-5"
    >
      <span className="flex h-10 w-10 shrink-0 items-center justify-center rounded-full bg-elevated text-muted-foreground">
        <History aria-hidden className="h-5 w-5" />
      </span>
      <span className="min-w-0 flex-1">
        <span className="block text-sm font-semibold">{more("parlaysmore.history.title")}</span>
        <span className="block text-xs text-muted-foreground">
          {more("parlaysmore.history.body")}
        </span>
      </span>
      <ChevronRight aria-hidden className="h-4 w-4 shrink-0 text-muted-foreground" />
    </Link>
  );
}

export function ParlaysPage() {
  const auth = useAuth();
  const preview = usePreviewParam();
  const board = useQuery(live.daily(preview));
  useGuideScreen("parlays", { ready: !board.isPending });
  const data = board.data?.data;
  const [active, setActive] = useState<RecordKind>("daily");
  const adminToggle = auth.showAdmin && auth.can("admin.shadow_preview");
  return (
    <div className="space-y-6" data-testid="parlays-page">
      <PageTitle
        quiet
        guide="parlays"
        title={t("nav.parlays")}
        subtitle={
          <>
            {t("parlays.subtitle")}{" "}
            <GlossaryTerm term="parlay">{t("parlays.whatIsParlay")}</GlossaryTerm>
          </>
        }
        right={adminToggle ? <ShadowToggle /> : undefined}
      />
      {data?.evaluation_mode ? <EvaluationNote /> : null}
      <KindSwitch active={active} onChange={setActive} />
      {/* Lámina L01: the chosen parlay on the left; «Arma el tuyo», how parlays are built, the warning and the history on the
          right (one column under 1024 px). */}
      <div className="max-lg:settles grid gap-6 lg:grid-cols-[minmax(0,1fr)_minmax(0,1fr)] lg:items-start">
        <div className="min-w-0 space-y-4" data-testid="parlays-cards">
          {KINDS.map((kind) =>
            data ? (
              <ParlayRecordCard
                key={kind}
                kind={kind}
                parlay={kind === "daily" ? data.daily_parlay : data.multiday_parlay}
                evaluation={data.evaluation_mode}
                className={kindVisibility(kind, active)}
                footer={
                  <ParlayActions
                    kind={kind}
                    parlay={kind === "daily" ? data.daily_parlay : data.multiday_parlay}
                  />
                }
              />
            ) : board.isError ? (
              <Card key={kind} className={kindVisibility(kind, active)}>
                <ErrorState error={board.error} onRetry={() => void board.refetch()} />
              </Card>
            ) : (
              <LoadingBlock
                key={kind}
                className={cn("h-80 rounded-xl", kindVisibility(kind, active))}
              />
            ),
          )}
          {KINDS.map((kind) => (
            <div key={`why-${kind}`} className={kindVisibility(kind, active)}>
              <ParlayWhyBlock kind={kind} />
            </div>
          ))}
          {data?.multiday_parlay && data.multiday_parlay.legs.length > 0 ? (
            <div className={kindVisibility("multiday", active)}>
              <MultiDayNotes />
            </div>
          ) : null}
        </div>
        <div className="min-w-0 space-y-6">
          <section className="space-y-4" aria-labelledby="parlays-arma" data-testid="parlays-arma">
            <h2 id="parlays-arma" className={SECTION_TITLE}>
              {t("parlays.arma.title")}
            </h2>
            <BuilderSheet />
            <BuildYourOwn />
          </section>
          <HowWeBuild />
          {/* Sheet L01: one clear warning about what a parlay is, in view and not only in the folded rules. */}
          <p
            data-testid="parlays-risk"
            className="flex items-start gap-2.5 rounded-xl border border-warning/40 bg-warning/5 px-4 py-3 text-sm text-muted-foreground"
          >
            <TriangleAlert aria-hidden className="mt-0.5 h-4 w-4 shrink-0 text-warning" />
            {t("parlays.risk")}
          </p>
          <HistoryLink />
        </div>
      </div>
    </div>
  );
}

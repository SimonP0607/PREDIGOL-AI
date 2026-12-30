/**
 * «¿Por qué este pick?» (plan UX, B3; section 28): a button on every published pick - the list of picks, the day's set, a match's
 * analysis - and a sheet with the five layers: one sentence, why it has value - both in view -, and folded under 44 px rows the facts
 * of the match, what can go wrong and how it was decided (section 36: on a phone it comes up from the bottom; at a desk, from the
 * side). The pick's own page has the same names in the same order, one tap away, and so has «Explícame» (UX-510: a card asked the two
 * questions side by side). The pick's state is said in words with its reason, the pick of the day's state when it was chosen beside
 * it, and the notice «no garantiza · +18» with the responsible gaming resources closes every explanation.
 *
 * Opening it records `pick_explanation_opened` (once per opening); nothing is asked of the API until it opens.
 */
import { useEffect, useId, useState, type ReactNode } from "react";
import { useQuery } from "@tanstack/react-query";
import { Link } from "@tanstack/react-router";
import { ChevronDown, ChevronRight, CircleHelp } from "lucide-react";
import { Loading } from "@/components/system/Loading";
import { live } from "@/lib/api/v1/queries";
import { usePreviewParam } from "@/lib/auth/AuthProvider";
import type { PickExplanation } from "@/lib/api/v1/types_explanation";
import type { PickWhy } from "@/lib/api/v1/types_product";
import { t } from "@/lib/i18n";
import { t as pt } from "./pickWhyText";
import { track } from "@/lib/track";
import { cn } from "@/lib/utils";
import {
  Sheet,
  SheetContent,
  SheetDescription,
  SheetHeader,
  SheetTitle,
  SheetTrigger,
} from "@/components/ui/sheet";
import { Disclaimer } from "@/components/system/Disclaimer";
import { ExplainButton } from "@/product/explain/ExplainSheet";
import { ProbCompare } from "@/product/shared/Bits";
import { serverWhy } from "@/product/shared/serverWhy";
import { ErrorState, SkeletonBlock } from "@/product/shared/States";
import { HelpfulVote } from "@/product/feedback/HelpfulVote";
import { isIdeaPick } from "@/product/ideas/ideaId";
import { readerLines } from "@/lib/i18n/format";
import { UserStatusBadge } from "@/product/shared/UserStatusBadge";
import { reasonText } from "@/product/shared/userStatus";
import { useTransparencyOpen } from "@/product/transparency/useTransparencyOpen";
import { ExpectedValue } from "./ExpectedValue";
import {
  HOW_STEPS,
  conclusionText,
  serverHighlight,
  serverReason,
  contextEmptyText,
  dayText,
  contextLines,
  howText,
  marketLines,
  riskLines,
  selectionOf,
  writtenByAi,
  type Layer,
} from "./explanation";

/** A finger, or a screen too narrow for a side panel: the sheet comes up from the bottom (the «Reportar» sheet's rule). */
const SHEET_QUERY = "(pointer: coarse), (max-width: 639px)";

function fromBottom(): boolean {
  return typeof window !== "undefined" && !!window.matchMedia?.(SHEET_QUERY).matches;
}

const BUTTON =
  "tap-y relative inline-flex min-h-9 items-center gap-1.5 rounded-full border border-border-strong px-3 text-xs font-semibold text-foreground transition-colors hover:bg-elevated focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring";

const asked = (pickId: number) => track("pick_explanation_opened", { pick_id: pickId });

interface WhyButton {
  pickId: number;
  testId?: string;
  className?: string | undefined;
  /** Opens the sheet once, after the page is up: «Más sobre este pick» arrives from Inicio with the pick named in the link. */
  autoOpen?: boolean;
  /** The layer that opens unfolded, besides the conclusion: «Cómo lo decidimos» leads to its own (UX-431). */
  layer?: Layer;
  /** The reason its card gives, in one sentence: the sheet starts with it (UX-510); without one, with the two figures. */
  lead?: string | null;
  /** «Explícame» at its end; not when it is «Explícame» that opened it. */
  questions?: boolean;
  /** Its words when they are not «¿Por qué este pick?». */
  children?: ReactNode;
}

/** The sheet with the pick's explanation; one that came out of its match's reading (C-19, UX-581) has a page that answers it instead. */
export function WhyPickButton(props: WhyButton) {
  return isIdeaPick(props.pickId) ? <IdeaPageLink {...props} /> : <WhySheetButton {...props} />;
}

function IdeaPageLink({
  pickId,
  testId = "why-pick",
  className,
  children,
}: Pick<WhyButton, "pickId" | "testId" | "className" | "children">) {
  return (
    <Link
      to="/picks/$pickId"
      params={{ pickId: String(pickId) }}
      onClick={() => asked(pickId)}
      data-testid={testId}
      className={cn(BUTTON, className)}
    >
      {children ?? <WhyWords />}
    </Link>
  );
}

function WhySheetButton({
  pickId,
  testId = "why-pick",
  className,
  autoOpen = false,
  layer,
  lead = null,
  questions = true,
  children,
}: WhyButton) {
  const [open, setOpen] = useState(false);
  const [side, setSide] = useState<"bottom" | "right">("bottom");
  useEffect(() => {
    if (!autoOpen) return;
    setSide(fromBottom() ? "bottom" : "right");
    setOpen(true);
    asked(pickId);
    // once, when the link brought the reader here
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [autoOpen]);
  return (
    <Sheet open={open} onOpenChange={setOpen}>
      {/* The sheet's own trigger: it opens it, says so (aria-haspopup, aria-expanded) and gets the focus back on close. */}
      <SheetTrigger asChild>
        <button
          type="button"
          data-testid={testId}
          onClick={() => {
            setSide(fromBottom() ? "bottom" : "right");
            asked(pickId);
          }}
          className={cn(BUTTON, className)}
        >
          {children ?? <WhyWords />}
        </button>
      </SheetTrigger>
      <SheetContent
        side={side}
        closeLabel={t("picks.why.close")}
        data-testid="why-sheet"
        className={cn(
          "overflow-y-auto",
          side === "bottom"
            ? "max-h-[92dvh] px-4 pb-[calc(1.25rem+env(safe-area-inset-bottom))] pt-5"
            : "w-full px-5 py-5 sm:max-w-md",
        )}
      >
        {open ? (
          <WhyPickContent pickId={pickId} layer={layer} lead={lead} questions={questions} />
        ) : null}
      </SheetContent>
    </Sheet>
  );
}

function WhyWords() {
  return (
    <>
      <CircleHelp aria-hidden className="h-3.5 w-3.5 shrink-0" />
      {t("picks.why.open")}
    </>
  );
}

/**
 * «¿Por qué este pick?» on a card outside its match (UX-431, láminas P22): with a whole justification it goes to the match, which tells it
 * under that pick; without one it opens the sheet, as always.
 */
export function WhyPickLink({
  pickId,
  fixtureId,
  why,
  testId = "why-pick",
  className,
  autoOpen = false,
}: {
  pickId: number;
  fixtureId: number;
  why: PickWhy | null | undefined;
  testId?: string;
  className?: string | undefined;
  /** As `WhyPickButton`'s, for the sheet. */
  autoOpen?: boolean;
}) {
  if (!why?.has_full || isIdeaPick(pickId))
    return (
      <WhyPickButton
        pickId={pickId}
        testId={testId}
        className={className}
        autoOpen={autoOpen}
        lead={serverWhy(why)}
      />
    );
  return (
    <Link
      to="/matches/$fixtureId"
      params={{ fixtureId: String(fixtureId) }}
      search={{ s: "resumen", pick: pickId }}
      onClick={() => asked(pickId)}
      data-testid={testId}
      className={cn(BUTTON, className)}
    >
      <WhyWords />
    </Link>
  );
}

function WhyPickContent({
  pickId,
  layer,
  lead,
  questions,
}: {
  pickId: number;
  layer: Layer | undefined;
  lead: string | null;
  questions: boolean;
}) {
  const preview = usePreviewParam();
  const transparency = useTransparencyOpen();
  const q = useQuery(live.pickExplanation(pickId, preview));
  const e = q.data?.data;
  return (
    <div className="space-y-4">
      <SheetHeader className="space-y-1 pr-8 text-left">
        <SheetTitle className="font-display text-lg leading-snug">
          {t("picks.why.title")}
        </SheetTitle>
        <SheetDescription className="text-sm text-muted-foreground">
          {e
            ? `${selectionOf(e)} · ${e.match.home.name} – ${e.match.away.name}`
            : t("picks.why.subtitle")}
        </SheetDescription>
      </SheetHeader>
      {q.isPending ? (
        <Loading className="space-y-3">
          <SkeletonBlock className="h-24" />
          <SkeletonBlock className="h-40" />
        </Loading>
      ) : q.isError || !e ? (
        <ErrorState error={q.error} onRetry={() => void q.refetch()} className="py-5" />
      ) : (
        <PickExplanationView
          e={e}
          unfolded={layer}
          lead={lead}
          transparency={transparency}
          footer={
            <>
              <div className="flex flex-wrap items-center justify-between gap-x-4 gap-y-2 border-t border-border pt-3">
                <Link
                  to="/picks/$pickId"
                  params={{ pickId: String(pickId) }}
                  data-testid="pick-detail-link"
                  className="tap-y relative inline-flex min-h-9 items-center gap-0.5 text-sm font-semibold text-primary underline-offset-4 hover:underline focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
                >
                  {t("picks.why.page")}
                  <ChevronRight aria-hidden className="h-4 w-4" />
                </Link>
                {questions ? (
                  <ExplainButton entity="pick" itemId={pickId} testId="explain-pick" />
                ) : null}
              </div>
              <HelpfulVote subject="explanation" subjectId={pickId} />
            </>
          }
        />
      )}
    </div>
  );
}

/** One layer folded under its title (a 44 px row); the conclusion is never folded. */
function Fold({ layer, open, children }: { layer: string; open: boolean; children: ReactNode }) {
  return (
    <details
      open={open}
      data-testid={`why-layer-${layer}`}
      className="group border-t border-border pt-1"
    >
      <summary className="flex min-h-11 cursor-pointer list-none items-center justify-between gap-2 text-xs font-semibold uppercase tracking-[0.08em] text-muted-foreground focus-visible:outline-none focus-visible:ring-1 focus-visible:ring-ring [&::-webkit-details-marker]:hidden">
        <h3 className="min-w-0 break-words">{t(`picks.why.layers.${layer}`)}</h3>
        <ChevronDown
          aria-hidden
          className="h-4 w-4 shrink-0 transition-transform group-open:rotate-180"
        />
      </summary>
      <div className="space-y-2 pb-3">{children}</div>
    </details>
  );
}

function Lines({ lines, testId }: { lines: string[]; testId: string }) {
  const shown = readerLines(lines);
  if (shown.length === 0) return null;
  return (
    <ul className="space-y-1.5" data-testid={testId}>
      {shown.map((line, i) => (
        <li key={i} className="text-sm leading-relaxed text-foreground/90">
          {line}
        </li>
      ))}
    </ul>
  );
}

export function PickExplanationView({
  e,
  unfolded,
  lead = null,
  transparency = false,
  footer,
}: {
  e: PickExplanation;
  /** The layer the reader asked for: open from the start. */
  unfolded?: Layer | undefined;
  /** The reason its card gives, when it was opened from one. */
  lead?: string | null;
  /** «Cómo le va a PrediGol» is open to this account: layer 5 links to it. */
  transparency?: boolean;
  /** After the layers, before the notice that closes it: «¿Te sirvió?» (plan UX, B6). */
  footer?: ReactNode;
}) {
  const conclusionId = useId();
  // what the server wrote is checked before it is drawn: no rumour, no foreign script (AP-T02)
  const context = readerLines(contextLines(e));
  const highlight = serverHighlight(e);
  const day = e.day;
  return (
    <div className="space-y-3" data-testid="why-explanation" data-status={e.user_status}>
      <div className="space-y-1.5">
        <UserStatusBadge state={e} testId="why-status" />
        <p className="text-xs text-muted-foreground" data-testid="why-status-reason">
          {e.started ? t("picks.why.startedState") : null} {reasonText(e.status_reason)}
        </p>
        {day ? (
          <div
            className="flex flex-wrap items-center gap-x-2 gap-y-1 text-xs text-muted-foreground"
            data-testid="why-day"
          >
            <span>{dayText(e)}</span>
            {day.user_status !== e.user_status || day.context_pending !== e.context_pending ? (
              <UserStatusBadge state={day} pendingNote={false} testId="why-day-status" />
            ) : null}
          </div>
        ) : null}
      </div>

      <section
        aria-labelledby={conclusionId}
        data-testid="why-layer-conclusion"
        className="space-y-1.5 rounded-lg border border-primary/30 bg-primary/5 px-3 py-2.5"
      >
        <h3
          id={conclusionId}
          className="text-xs font-semibold uppercase tracking-[0.08em] text-muted-foreground"
        >
          {t("picks.why.layers.conclusion")}
        </h3>
        <p className="text-sm font-medium leading-relaxed" data-testid="why-conclusion">
          {lead ?? serverReason(e) ?? conclusionText(e)}
        </p>
        {highlight ? (
          <div
            className="space-y-0.5 border-t border-primary/20 pt-1.5"
            data-testid="why-highlight"
          >
            <p className="text-xs font-semibold text-muted-foreground">{pt("pickwhy.highlight")}</p>
            <p className="text-sm leading-relaxed">{highlight.text}</p>
            <p className="text-caption text-subtle-foreground">
              {pt("pickwhy.source", { source: highlight.source, when: highlight.asOf })}
            </p>
          </div>
        ) : null}
      </section>

      <div>
        <Fold layer="market" open>
          <ProbCompare model={e.market.p_model} market={e.market.p_market} />
          <Lines lines={marketLines(e)} testId="why-market" />
          <ExpectedValue e={e} />
        </Fold>
        <Fold layer="context" open={unfolded === "context"}>
          {context.length ? (
            <Lines lines={context} testId="why-context" />
          ) : (
            <p className="text-sm text-muted-foreground" data-testid="why-context-empty">
              {contextEmptyText(e)}
            </p>
          )}
          {writtenByAi(e) ? (
            <p className="text-caption text-subtle-foreground">
              {t("picks.why.context.narrative")}
            </p>
          ) : null}
        </Fold>
        <Fold layer="risks" open={unfolded === "risks"}>
          <Lines lines={riskLines(e)} testId="why-risks" />
          {e.review && readerLines(e.review.risks).length > 0 ? (
            <div className="space-y-1" data-testid="why-review">
              <p className="text-xs font-semibold text-muted-foreground">
                {t("picks.why.risks.review")}
              </p>
              <Lines lines={e.review.risks} testId="why-review-risks" />
            </div>
          ) : null}
        </Fold>
        <Fold layer="how" open={unfolded === "how"}>
          <ol className="list-decimal space-y-1 pl-5 text-sm" data-testid="why-how-steps">
            {HOW_STEPS.map((s) => (
              <li key={s}>{t(`transparency.how.steps.${s}`)}</li>
            ))}
          </ol>
          <p className="text-sm font-medium" data-testid="why-how">
            {howText(e)}
          </p>
          {transparency ? (
            <Link
              to="/transparency"
              data-testid="why-how-more"
              className="tap-y relative inline-flex text-xs font-semibold text-primary underline-offset-2 hover:underline"
            >
              {t("picks.why.how.more")}
            </Link>
          ) : null}
        </Fold>
      </div>
      {footer}
      <Disclaimer className="border-t border-border pt-3 text-center text-caption text-muted-foreground" />
    </div>
  );
}

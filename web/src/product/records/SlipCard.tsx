/**
 * «Mi parlay» as a card at the side of a desk (plan maestro unificado, sheets C06 and K08): the same parlay as the sheet - one store, the
 * same selections, the same words (UX-513) - shown while the reader picks prices. Its figures are the sheet's own client figures (the
 * product of the prices; PrediGol's estimate only when the selections carry it); saving opens the sheet, where the server checks the
 * parlay before it is kept. Several selections of one match are one bet: they go under its name with what they pay together (UX-650), which
 * is the server's to say, and the card asks for it as the sheet does (UX-649). Nothing here calls an AI.
 *
 * It is never taller than the window: with many selections in a low one it is their list that scrolls, and the total and the button
 * to save stay in view (UX-585).
 */
import { useEffect, useRef } from "react";
import { Layers, Trash2, X } from "lucide-react";
import { buttonVariants } from "@/components/ui/button";
import { t } from "@/lib/i18n";
import { DASH, formatOdds, fmtPct, toNumber } from "@/lib/i18n/format";
import { cn } from "@/lib/utils";
import { keepable } from "@/product/odds/parlay";
import { selectionLabel } from "@/product/shared/markets";
import { JointOdds } from "./JointOdds";
import { KeepOne } from "./KeepOne";
import { LegMarket } from "./LegMarket";
import {
  MAX_SLIP_LEGS,
  MIN_SLIP_LEGS,
  byMatch,
  sharesMatch,
  slipEstimate,
  slipOdds,
  toProbability,
  type SlipLeg,
} from "./model";
import { clashes, issueText, useSlipCheck } from "./slipCheck";
import { useSlip, type PanelFrom } from "./slipContext";

function CardLeg({
  leg,
  under,
  inMatch = false,
  onRemove,
}: {
  leg: SlipLeg;
  /** What is said under the selection: its match and the house, or the house alone when the match is already said. */
  under: string;
  /** Under its match with others of it: closer, as one thing. */
  inMatch?: boolean;
  onRemove: () => void;
}) {
  const selection = selectionLabel({
    market_key: leg.market_key,
    selection: leg.selection,
    line: leg.line,
    home: leg.home,
    away: leg.away,
  });
  return (
    <li
      className={cn("flex items-start gap-2", inMatch ? "py-1.5" : "py-2.5")}
      data-testid="slip-card-leg"
      data-leg={leg.key}
    >
      <div className="min-w-0 flex-1">
        <p className="break-words text-sm font-semibold leading-snug">{selection}</p>
        <LegMarket market={leg.market_key} />
        {under ? <p className="break-words text-caption text-muted-foreground">{under}</p> : null}
      </div>
      <span className="numeric shrink-0 text-sm font-semibold">{formatOdds(leg.odds)}</span>
      <button
        type="button"
        onClick={onRemove}
        title={t("records.slip.remove")}
        aria-label={t("records.slip.removeLeg", {
          selection,
          match: `${leg.home} – ${leg.away}`,
        })}
        className="tap relative -mr-1 inline-flex h-7 w-7 shrink-0 items-center justify-center rounded-full text-muted-foreground hover:bg-elevated hover:text-foreground focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
      >
        <X aria-hidden className="h-3.5 w-3.5" />
      </button>
    </li>
  );
}

export function SlipCard({
  className,
  from,
}: {
  className?: string | undefined;
  /** The width from which the page shows this card: the floating button gives way from there. */
  from?: PanelFrom | undefined;
}) {
  const slip = useSlip();
  const { registerPanel } = slip;
  useEffect(() => (from ? registerPanel(from) : undefined), [from, registerPanel]);
  const legs = slip.legs;
  // one more, in a list that no longer fits: it is the one to see, at the end or beside those of its match
  const list = useRef<HTMLDivElement>(null);
  const held = useRef(legs);
  useEffect(() => {
    const before = new Set(held.current.map((l) => l.key));
    const last = legs.length > held.current.length && legs.find((l) => !before.has(l.key));
    held.current = legs;
    const box = list.current;
    const row = last && box?.querySelector<HTMLElement>(`[data-leg="${CSS.escape(last.key)}"]`);
    if (box && row) box.scrollTo({ top: row.offsetTop + row.offsetHeight - box.clientHeight });
  }, [legs]);
  const shared = sharesMatch(legs);
  const { validation, failed } = useSlipCheck(legs, shared);
  const clash = clashes(validation);
  const total = shared ? toNumber(validation?.combined_odds) : slipOdds(legs);
  const p =
    slipEstimate(
      legs.map((l) => ({
        fixture_id: l.fixture_id,
        home: l.home,
        away: l.away,
        p_model: toProbability(l.p_model),
      })),
      validation,
    ).probability?.value ?? null;
  const missing = Math.max(0, MIN_SLIP_LEGS - legs.length);
  const alone = keepable(legs);
  return (
    <section
      data-testid="slip-card"
      aria-labelledby="slip-card-title"
      className={cn(
        "card-surface flex max-h-[calc(100dvh-6rem)] flex-col gap-4 rounded-feature border-gold/45 p-5",
        className,
      )}
    >
      <header className="space-y-1">
        <div className="flex items-center justify-between gap-2">
          <h2
            id="slip-card-title"
            className="flex items-center gap-2 font-display text-lg font-semibold"
          >
            <Layers aria-hidden className="h-5 w-5 text-gold" />
            {t("records.slip.title")}
          </h2>
          {legs.length > 0 ? (
            <span
              className="numeric flex h-6 min-w-6 items-center justify-center rounded-full bg-gold px-1.5 text-xs font-bold text-gold-foreground"
              data-testid="slip-card-count"
            >
              <span aria-hidden>{legs.length}</span>
              <span className="sr-only">
                {t("records.slip.count", { count: legs.length, max: MAX_SLIP_LEGS })}
              </span>
            </span>
          ) : null}
        </div>
        <p className="text-caption text-muted-foreground">
          {t("records.slip.subtitle", { min: MIN_SLIP_LEGS, max: MAX_SLIP_LEGS })}
        </p>
      </header>
      {legs.length === 0 ? (
        <p className="rounded-control border border-dashed border-border px-3 py-4 text-sm text-muted-foreground">
          {t("records.slip.guide.how")}
        </p>
      ) : (
        <>
          {/* as wide as the card, so that the taps that reach past a row do not widen it */}
          <div
            ref={list}
            className="relative -mx-5 min-h-14 overflow-y-auto overscroll-contain px-5"
            data-testid="slip-card-legs"
          >
            <ol className="divide-y divide-border/70 border-y border-border/70">
              {byMatch(legs, (l) => l.fixture_id).map(({ match, legs: of }) => {
                const first = of[0]!;
                const name = `${first.leg.home} – ${first.leg.away}`;
                const house = (l: SlipLeg) => l.bookmaker ?? "";
                if (of.length === 1)
                  return (
                    <CardLeg
                      key={match}
                      leg={first.leg}
                      under={[name, house(first.leg)].filter(Boolean).join(" · ")}
                      onRemove={() => slip.remove(first.leg.key)}
                    />
                  );
                const wrong = clash.filter((e) => of.some((x) => x.n === e.leg));
                return (
                  <li key={match} className="py-2.5" data-testid="slip-card-same-match">
                    <p className="break-words text-caption text-muted-foreground">{name}</p>
                    <div className="mt-1 border-l-2 border-gold/50 pl-3">
                      <ol>
                        {of.map(({ leg }) => (
                          <CardLeg
                            key={leg.key}
                            leg={leg}
                            under={house(leg)}
                            inMatch
                            onRemove={() => slip.remove(leg.key)}
                          />
                        ))}
                      </ol>
                      {wrong.length > 0 ? (
                        wrong.map((e, i) => (
                          <p
                            key={i}
                            data-testid="slip-card-clash"
                            className="mt-1 rounded-md bg-negative-soft px-2.5 py-1.5 text-xs text-negative"
                          >
                            {issueText("error", e)}
                          </p>
                        ))
                      ) : (
                        <JointOdds
                          of={validation?.together?.find((g) => g.legs.includes(first.n))}
                          waiting={validation === null && !failed}
                          className="pt-1"
                        />
                      )}
                    </div>
                  </li>
                );
              })}
            </ol>
          </div>
          {alone ? (
            <KeepOne leg={alone} />
          ) : missing > 0 ? (
            <p className="text-sm text-muted-foreground">
              {t("records.slip.needMore", { count: missing })}
            </p>
          ) : (
            <>
              <dl className={cn("space-y-2", clash.length > 0 && "hidden")}>
                <div className="flex items-baseline justify-between gap-3">
                  <dt className="text-sm font-semibold">{t("records.slip.total")}</dt>
                  {total === null && shared && !failed && validation === null ? (
                    <dd className="text-xs text-muted-foreground" data-testid="slip-card-odds">
                      {t("records.slip.sum.calculating")}
                    </dd>
                  ) : (
                    <dd
                      className="numeric font-display text-2xl font-bold leading-none text-gold-strong"
                      data-testid="slip-card-odds"
                    >
                      {total === null ? DASH : formatOdds(total)}
                    </dd>
                  )}
                </div>
                {p === null ? null : (
                  <div className="flex items-baseline justify-between gap-3 text-sm">
                    <dt className="text-muted-foreground">{t("records.slip.sum.all")}</dt>
                    <dd>
                      <b className="numeric font-semibold">{fmtPct(p, p < 0.01 ? 2 : 0)}</b>{" "}
                      <span className="text-caption text-muted-foreground">
                        {t("records.slip.sum.ours")}
                      </span>
                    </dd>
                  </div>
                )}
              </dl>
              <button
                type="button"
                onClick={() => slip.setOpen(true)}
                data-testid="slip-card-save"
                className={buttonVariants({ variant: "primary", block: true })}
              >
                {t("records.slip.review")}
              </button>
            </>
          )}
          <button
            type="button"
            onClick={() => slip.clear()}
            data-testid="slip-card-clear"
            className="tap-y relative inline-flex items-center gap-1 self-start text-caption font-semibold text-primary hover:underline focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
          >
            <Trash2 aria-hidden className="h-3.5 w-3.5" />
            {t("records.slip.clear")}
          </button>
        </>
      )}
    </section>
  );
}

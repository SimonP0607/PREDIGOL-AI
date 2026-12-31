/**
 * What a day says of its picks when it has none, in one line over its forecasts (UX-617). Today's keeps why behind it, in the words of
 * always (`noPick`): how far the day's selections got, how they are chosen, how PrediGol does and the notice of the days that have some.
 * While the day is still being looked at it says that, and a reason that cannot be read is not guessed. Of a day gone by, that it had none;
 * of one to come, when they are chosen.
 */
import type { ReactNode } from "react";
import { Link } from "@tanstack/react-router";
import { ChevronDown, ChevronRight, Target } from "lucide-react";
import { GlossaryTerm } from "@/components/system/GlossaryTerm";
import { Loading } from "@/components/system/Loading";
import { t } from "@/lib/i18n";
import { noPickView, type NoPickLoad } from "@/product/records/noPick";
import { SkeletonBlock } from "@/product/shared/States";
import { TransparencyLink } from "@/product/transparency/TransparencyLink";

const WAY =
  "tap-y relative inline-flex min-h-9 items-center gap-0.5 text-sm font-semibold text-primary underline-offset-4 hover:underline focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring";
const ROW = "flex min-h-14 items-center gap-3 px-4 py-2.5";

function Said({ what, then }: { what: string; then?: string | undefined }) {
  return (
    <>
      <Target aria-hidden className="h-5 w-5 shrink-0 text-gold" />
      <span className="min-w-0 flex-1 text-sm">
        <b className="font-semibold" data-testid="no-pick-title">
          {what}
        </b>
        {then ? <span className="text-muted-foreground"> {then}</span> : null}
      </span>
    </>
  );
}

/** A day that is not today: its picks were none, or are still to be chosen. */
export function OtherDayLine({ ahead }: { ahead: boolean }) {
  return (
    <p data-testid="no-pick" className={`card-surface min-w-0 ${ROW}`}>
      {ahead ? (
        <Said what={t("picks.forecasts.yet")} then={t("picks.forecasts.yetBody")} />
      ) : (
        <Said what={t("picks.forecasts.noPicksPast")} />
      )}
    </p>
  );
}

export function NoPicksLine({
  load,
  bell,
}: {
  load: NoPickLoad;
  /** The notice of the days with picks (UX-521). */
  bell?: ReactNode;
}) {
  if (load.status === "pending") {
    return (
      <Loading>
        <SkeletonBlock className="h-14 rounded-card" />
      </Loading>
    );
  }
  const view = noPickView(load.status === "ok" ? load.value : null);
  const reviewing = view.kind === "reviewing";
  const why =
    view.kind === "none"
      ? view.why
      : view.kind === "no_matches"
        ? t("records.noPick.noMatchesBody")
        : null;
  return (
    <details
      data-testid="no-pick"
      data-state={reviewing ? "reviewing" : "none"}
      className="group card-surface min-w-0"
    >
      <summary
        className={`${ROW} cursor-pointer list-none rounded-[inherit] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring [&::-webkit-details-marker]:hidden`}
      >
        {reviewing ? (
          <Said what={t("picks.forecasts.reviewing")} then={t("picks.forecasts.reviewingBody")} />
        ) : (
          <Said what={t("picks.forecasts.noPicks")} then={t("picks.forecasts.noPicksBody")} />
        )}
        <span className="inline-flex shrink-0 items-center gap-1 text-sm font-semibold text-primary">
          {t("picks.forecasts.why")}
          <ChevronDown
            aria-hidden
            className="h-4 w-4 transition-transform group-open:rotate-180 motion-reduce:transition-none"
          />
        </span>
      </summary>
      <div className="max-w-prose space-y-2 px-4 pb-4 text-sm leading-relaxed text-muted-foreground sm:pl-12">
        {load.status === "error" ? (
          <p data-testid="no-pick-error">
            {t("records.noPick.reasonError")}{" "}
            <button
              type="button"
              onClick={load.retry}
              className="tap-y relative font-semibold text-primary underline-offset-4 hover:underline focus-visible:outline-none focus-visible:ring-1 focus-visible:ring-ring"
            >
              {t("common.retry")}
            </button>
          </p>
        ) : why ? (
          <p data-testid="no-pick-reason">{why}</p>
        ) : null}
        <p>
          {t("records.daily.emptyBody")}{" "}
          <GlossaryTerm term="pick">{t("picks.whatIsPick")}</GlossaryTerm>
        </p>
        <div className="flex flex-wrap items-center gap-x-5 gap-y-2" data-testid="no-pick-links">
          <Link to="/transparency/methodology" className={WAY} data-testid="no-pick-how">
            {t("records.noPick.how")}
            <ChevronRight aria-hidden className="h-3.5 w-3.5" />
          </Link>
          <TransparencyLink />
          {bell}
        </div>
      </div>
    </details>
  );
}

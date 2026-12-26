/**
 * The day's set, empty: why (plan UX, A9; section 24). One card at every state (UX-510): what happens, in a title anybody reads at a
 * glance; the reason in plain words; and what can be done from here. «Estamos revisando» while the set does not exist yet, a day
 * without matches - and, when the reason cannot be loaded, that and a retry: a failure never reads as a reason.
 */
import { Link } from "@tanstack/react-router";
import { ChevronRight, Hourglass, Trophy } from "lucide-react";
import type { ReactNode } from "react";
import { Loading } from "@/components/system/Loading";
import { t } from "@/lib/i18n";
import { Card, SkeletonBlock } from "@/product/shared/States";
import { noPickView, type NoPickLoad } from "./noPick";

const WAY =
  "tap-y relative inline-flex min-h-9 items-center gap-0.5 text-sm font-semibold text-primary underline-offset-4 hover:underline focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring";

function Frame({
  state,
  reason,
  title,
  children,
  ways,
}: {
  state: "none" | "reviewing";
  reason?: string | null | undefined;
  title: string;
  children?: ReactNode;
  /** What can be done from here. */
  ways?: ReactNode;
}) {
  const Icon = state === "reviewing" ? Hourglass : Trophy;
  return (
    <Card>
      <div
        data-empty-state
        data-testid="no-pick"
        data-state={state}
        data-reason={reason ?? undefined}
        className="grid grid-cols-[auto_minmax(0,1fr)] items-center gap-x-3.5 gap-y-2 px-4 py-5 sm:px-5"
      >
        <span
          aria-hidden
          className="flex h-10 w-10 shrink-0 items-center justify-center rounded-full border border-border-strong bg-elevated text-subtle-foreground"
        >
          <Icon className="h-5 w-5" />
        </span>
        <p className="text-subheading font-semibold text-foreground" data-testid="no-pick-title">
          {title}
        </p>
        {/* the text takes the whole card on a phone and stays under the title from 640 px */}
        <div className="col-span-2 min-w-0 max-w-prose space-y-1.5 sm:col-span-1 sm:col-start-2">
          {children}
          {ways ? (
            <div
              className="flex flex-wrap items-center gap-x-5 gap-y-1 pt-0.5"
              data-testid="no-pick-links"
            >
              {ways}
            </div>
          ) : null}
        </div>
      </div>
    </Card>
  );
}

const TEXT = "text-sm leading-relaxed text-muted-foreground";

function ToMatches() {
  return (
    <Link to="/matches" className={WAY} data-testid="no-pick-matches">
      {t("records.noPick.seeMatches")}
      <ChevronRight aria-hidden className="h-3.5 w-3.5" />
    </Link>
  );
}

export function NoPickState({
  load,
  more,
}: {
  load: NoPickLoad;
  /** What else a day without picks leads to (the way to «Cómo le va a PrediGol», A12): the caller decides. */
  more?: ReactNode;
}) {
  if (load.status === "pending") {
    return (
      <Card>
        <Loading className="space-y-2 px-4 py-5 sm:px-5">
          <SkeletonBlock className="h-5 w-1/2" />
          <SkeletonBlock className="h-4 w-3/4" />
          <SkeletonBlock className="h-4 w-2/3" />
        </Loading>
      </Card>
    );
  }
  const none = t("records.daily.reason.no_qualified_picks");
  if (load.status === "error") {
    return (
      <Frame state="none" title={none}>
        <p className={TEXT} data-testid="no-pick-error">
          {t("records.noPick.reasonError")}{" "}
          <button
            type="button"
            onClick={load.retry}
            className="tap-y relative font-semibold text-primary underline-offset-4 hover:underline focus-visible:outline-none focus-visible:ring-1 focus-visible:ring-ring"
          >
            {t("common.retry")}
          </button>
        </p>
      </Frame>
    );
  }
  const view = noPickView(load.value);
  if (view.kind === "reviewing") {
    return (
      <Frame state="reviewing" title={t("records.noPick.reviewing")} ways={<ToMatches />}>
        <p className={TEXT}>{t("records.noPick.reviewingBody")}</p>
      </Frame>
    );
  }
  if (view.kind === "no_matches") {
    return (
      <Frame
        state="none"
        reason="no_matches"
        title={t("records.noPick.noMatches")}
        ways={
          <>
            <ToMatches />
            {more}
          </>
        }
      >
        <p className={TEXT}>{t("records.noPick.noMatchesBody")}</p>
      </Frame>
    );
  }
  const why = view.kind === "none" ? view.why : null;
  return (
    <Frame
      state="none"
      reason={load.value?.reason}
      title={none}
      ways={
        <>
          <Link to="/transparency/methodology" className={WAY} data-testid="no-pick-how">
            {t("records.noPick.how")}
            <ChevronRight aria-hidden className="h-3.5 w-3.5" />
          </Link>
          {more}
        </>
      }
    >
      {why ? (
        <p className={TEXT} data-testid="no-pick-reason">
          {why}
        </p>
      ) : null}
      <p className={TEXT}>{t("records.daily.emptyBody")}</p>
    </Frame>
  );
}

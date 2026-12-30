/**
 * Picks (UX-510): the day's picks as PrediGol recorded them - up to five, frozen when chosen, kept after kick-off with their results -
 * and, today only, what else has value and what already started. Each pick is on the page once: the day's set is left out of the two
 * lists under it. A block with nothing to show is not there; a day without picks says so and why, and is never filled.
 *
 * Another day is that day alone: its picks and how they ended, not today's lists under them.
 */
import { useMemo, useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { live } from "@/lib/api/v1/queries";
import { formatTime, todayKey } from "@/lib/time";
import { useAuth, usePreviewParam } from "@/lib/auth/AuthProvider";
import { t } from "@/lib/i18n";
import { onDemand } from "@/lib/onDemand";
import { GlossaryTerm } from "@/components/system/GlossaryTerm";
import { PageTitle } from "@/product/shared/States";
import { DailySetBlock } from "@/product/records/DailySetBlock";
import { DayStrip } from "@/product/records/DayNav";
import { noPickLoad } from "@/product/records/noPick";
import { useGuideScreen } from "@/product/guides/context";
import { useIdeasOn } from "@/product/ideas/useIdeasOn";
import { PicksBell } from "@/product/push/PicksBell";
import { ShadowToggle } from "./Controls";
import { MorePicks, useMorePicks } from "./MorePicks";
import { PicksSide } from "./PicksSide";
import { StartedPicks } from "./StartedPicks";
import { keyOfItem } from "./samePick";

const DAY_ZONE = "America/Bogota";
/** What the owner's list of the readings' picks does not hold (UX-581): no reader brings its code. */
const IdeasApart = onDemand(
  () => import("@/product/ideas/IdeasApart").then((m) => m.IdeasApart),
  null,
);

export function PicksPage() {
  const auth = useAuth();
  const ideas = useIdeasOn();
  const preview = usePreviewParam();
  // The product day is Bogotá's; the previous days' sets stay one click away.
  const today = todayKey(DAY_ZONE);
  const [day, setDay] = useState(today);
  const now = day === today;
  const daily = useQuery(live.daily(preview, now ? undefined : day));
  // Plan UX, A9: today's empty set says why (the published set's own funnel); another day's does not.
  const reason = useQuery({ ...live.noPick, enabled: now });
  const set = daily.data?.data.set;
  const ofDay = useMemo(() => new Set((set?.items ?? []).map(keyOfItem)), [set]);
  const more = useMorePicks({ enabled: now, waiting: daily.isPending, ofDay });
  useGuideScreen("picks", { ready: !daily.isPending && !more.pending });

  return (
    <div className="space-y-8">
      {/* Láminas K01 y K08: «Picks», what it is and when it was read; the strip of days at its right at a desk, under it on
          a phone, the chosen day always in sight. */}
      <div className="flex flex-col gap-4 lg:flex-row lg:items-start lg:justify-between lg:gap-6">
        <PageTitle
          className="min-w-0 flex-1"
          guide="picks"
          title={t("nav.picks")}
          subtitle={
            <>
              {t("picks.subtitle")}{" "}
              {daily.dataUpdatedAt ? (
                <span data-testid="picks-updated">
                  {t("picks.updatedAt", { time: formatTime(daily.dataUpdatedAt) })}{" "}
                </span>
              ) : daily.isPending ? (
                // as long as it will be, so that its line is there from the start
                <span aria-hidden className="invisible">
                  {t("picks.updatedAt", { time: formatTime(Date.now()) })}{" "}
                </span>
              ) : null}
              <GlossaryTerm term="pick">{t("picks.whatIsPick")}</GlossaryTerm>
            </>
          }
        />
        <DayStrip
          day={day}
          today={today}
          onDay={setDay}
          className="w-full min-w-0 lg:mt-1 lg:w-[36rem] lg:shrink-0"
        />
      </div>
      {/* The owner's evaluation switch on a line of its own: beside the title it squeezed the subtitle to three lines. */}
      {auth.showAdmin ? (
        <div className="-mt-4 flex justify-end">
          <ShadowToggle />
        </div>
      ) : null}
      {/* At a desk (sheet K08) the picks are the main column and the parlay of the day a side column of 380 px; the
          cards lay out by the column's room. Under 1024 px, one column as always. Each block waits for the one over it
          (`settles`): five cards or a line, nobody knows how tall the day is until it comes. */}
      <div className="lg:grid lg:grid-cols-[minmax(0,1fr)_23.75rem] lg:items-start lg:gap-6">
        <div className="settles @container min-w-0 space-y-8" data-testid="picks-main">
          <div data-guide="picks-day">
            <DailySetBlock
              query={daily}
              nav={{ day, today }}
              noPick={now ? noPickLoad(reason, (n) => n) : undefined}
              bell={now ? (beside) => <PicksBell short={beside} /> : undefined}
            />
          </div>
          {now ? (
            <>
              <MorePicks {...more} />
              {/* it comes when what goes over it is known, so that nothing the reader is looking at is pushed down */}
              {more.pending ? null : <StartedPicks ofDay={ofDay} />}
              {ideas && !more.pending ? <IdeasApart /> : null}
            </>
          ) : null}
        </div>
        <PicksSide board={daily} day={day} today={today} />
      </div>
    </div>
  );
}

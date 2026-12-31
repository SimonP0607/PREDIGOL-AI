/**
 * «Pronósticos» (UX-617; «Picks» until then, UX-510): the likeliest result of each match of a day and how often one like it comes true, and
 * over them, on the days that have any, the day's picks as PrediGol recorded them - up to five, frozen when chosen, kept after kick-off
 * with their results - and, today only, what else has value and what already started. Each pick is on the page once: the day's set is left out
 * of the two lists under it. A forecast is not a recommendation, and a day without picks says so and why: its forecasts never stand in for them.
 *
 * Another day is that day alone: its picks and its forecasts, and how they ended. The next days have forecasts, and no picks yet.
 */
import { useMemo, useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { live } from "@/lib/api/v1/queries";
import { todayKey } from "@/lib/time";
import { useAuth, usePreviewParam } from "@/lib/auth/AuthProvider";
import { t } from "@/lib/i18n";
import { onDemand } from "@/lib/onDemand";
import { GlossaryTerm } from "@/components/system/GlossaryTerm";
import { Loading } from "@/components/system/Loading";
import { PageTitle, SkeletonBlock } from "@/product/shared/States";
import { DailySetBlock } from "@/product/records/DailySetBlock";
import { DayStrip } from "@/product/records/DayNav";
import { noPickLoad } from "@/product/records/noPick";
import { DayForecasts } from "@/product/forecasts/DayForecasts";
import { ForecastCheck } from "@/product/forecasts/ForecastCheck";
import { winnerBins } from "@/product/forecasts/model";
import { NoPicksLine, OtherDayLine } from "@/product/forecasts/NoPicksLine";
import { useTransparencyOpen } from "@/product/transparency/useTransparencyOpen";
import { useGuideScreen } from "@/product/guides/context";
import { useIdeasOn } from "@/product/ideas/useIdeasOn";
import { PicksBell } from "@/product/push/PicksBell";
import { ShadowToggle } from "./Controls";
import { MorePicks, useMorePicks } from "./MorePicks";
import { PicksSide } from "./PicksSide";
import { StartedPicks } from "./StartedPicks";
import { keyOfItem } from "./samePick";

const DAY_ZONE = "America/Bogota";
/** The days to come that already have forecasts: a match gets its own some three days before it. */
const AHEAD = 3;
/** What the owner's list of the readings' picks does not hold (UX-581): no reader brings its code. */
const IdeasApart = onDemand(
  () => import("@/product/ideas/IdeasApart").then((m) => m.IdeasApart),
  null,
);

export function PicksPage() {
  const auth = useAuth();
  const ideas = useIdeasOn();
  const preview = usePreviewParam();
  // The product day is Bogotá's; the days before and the next ones are one click away.
  const today = todayKey(DAY_ZONE);
  const [day, setDay] = useState(today);
  const now = day === today;
  // a day to come has no picks yet: nothing to ask, nothing to say of them
  const played = day <= today;
  const daily = useQuery({ ...live.daily(preview, now ? undefined : day), enabled: played });
  // Plan UX, A9: today's empty set says why (the published set's own funnel); another day's does not.
  const reason = useQuery({ ...live.noPick, enabled: now });
  const set = daily.data?.data.set;
  const ofDay = useMemo(() => new Set((set?.items ?? []).map(keyOfItem)), [set]);
  const more = useMorePicks({ enabled: now, waiting: daily.isPending, ofDay });
  // the record says how often a forecast like each one comes true; closed, the forecasts say only what they are
  const open = useTransparencyOpen();
  const record = useQuery({ ...live.transparency(preview), enabled: open });
  const said = open ? record.data?.data : null;
  const saying = open && record.isPending;
  const bins = useMemo(() => (saying ? null : winnerBins(said)), [saying, said]);
  const picked = (set?.items.length ?? 0) > 0;
  // the owner's evaluation records, and a set that could not be read, keep their own card
  const bare = played && daily.data !== undefined && !picked && !daily.data.data.evaluation_mode;
  useGuideScreen("picks", { ready: !daily.isPending && !more.pending });
  const others = now ? (
    <>
      <MorePicks {...more} />
      {/* it comes when what goes over it is known, so that nothing the reader is looking at is pushed down */}
      {more.pending ? null : <StartedPicks ofDay={ofDay} />}
      {ideas && !more.pending ? <IdeasApart /> : null}
    </>
  ) : null;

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
            picked ? (
              <>
                {t("picks.forecasts.subtitle")}{" "}
                <GlossaryTerm term="pick">{t("picks.whatIsPick")}</GlossaryTerm>
              </>
            ) : (
              t("picks.forecasts.subtitle")
            )
          }
        />
        <DayStrip
          day={day}
          today={today}
          onDay={setDay}
          ahead={AHEAD}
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
            {played && daily.isPending ? (
              // most days it is one line (UX-617): what goes under it waits for it, so nothing moves when it is more
              <Loading>
                <SkeletonBlock className="h-14 rounded-card" />
              </Loading>
            ) : !bare && played ? (
              <DailySetBlock
                query={daily}
                nav={{ day, today }}
                bell={now ? (beside) => <PicksBell short={beside} /> : undefined}
              />
            ) : now ? (
              <NoPicksLine load={noPickLoad(reason, (n) => n)} bell={<PicksBell />} />
            ) : (
              <OtherDayLine ahead={!played} />
            )}
          </div>
          {/* the picks together, and the forecasts after them; on a day without picks, the forecasts right under the line that says so */}
          {picked ? others : null}
          <DayForecasts day={day} today={today} bins={bins} />
          {said ? (
            <div className="lg:hidden">
              <ForecastCheck data={said} />
            </div>
          ) : null}
          {picked ? null : others}
        </div>
        <PicksSide
          board={daily}
          day={day}
          today={today}
          prices={now && (picked || more.picks.length > 0)}
          check={said ? <ForecastCheck data={said} /> : null}
        />
      </div>
    </div>
  );
}

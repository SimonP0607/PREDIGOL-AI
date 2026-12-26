/**
 * /transparency - «Cómo le va a PrediGol» (plan UX, A12; section 31 of the plan; UX-516): what PrediGol said, next to what happened.
 * While nothing has been published: whether its percentages hold up, then how many options it went through and what was missing.
 * Once there are picks: how they are going, their units day by day, the percentages, the picks one by one, by kind of bet, the
 * parlays, the line value and the days without picks. A block with nothing to show is not drawn, and every figure goes with its
 * sample - never a streak, a star pick or a projection. How a pick is decided and how PrediGol counts live on a page of their own.
 * Readers see it once the owner opens it (FBI_TRANSPARENCY, after P9); the owner always sees it, labelled as a preview meanwhile.
 */
import type { ReactNode } from "react";
import { useQuery } from "@tanstack/react-query";
import { Link2, Scale } from "lucide-react";
import { GlossaryTerm } from "@/components/system/GlossaryTerm";
import { t } from "@/lib/i18n";
import { useAuth } from "@/lib/auth/AuthProvider";
import { live } from "@/lib/api/v1/queries";
import { formatDateTime } from "@/lib/time";
import { cn } from "@/lib/utils";
import { fmtUnits } from "@/product/records/units";
import { Card, EmptyState, ErrorState, PageTitle, SkeletonCards } from "@/product/shared/States";
import type { Transparency } from "@/lib/api/v1/types_transparency";
import { PickListSection } from "./PickList";
import { MarketsBlock, UnitsBlock, unitsOf } from "./Insights";
import { DaysBlock, NoPicksYet } from "./NoPicks";
import { SaidBlock } from "./Said";
import { transparencyParts } from "./indexParts";
import { SectionIndex } from "./SectionIndex";
import { TransparencySummary } from "./Summary";
import { Block, Figure, Note } from "./parts";
import { countsText, intText, pctText } from "./model";

/** PrediGol's parlays of each kind there has been, in one line each. */
function ParlaysBlock({ data }: { data: Transparency }) {
  const kinds = data.parlays.filter((p) => p.published > 0);
  if (kinds.length === 0) return null;
  return (
    <Block
      id="parlays"
      title={t("transparency.parlays.title")}
      icon={<Link2 className="h-4 w-4" />}
    >
      <ul className="divide-y divide-border">
        {kinds.map((p) => (
          <li
            key={p.kind}
            className="space-y-0.5 py-2.5 text-sm first:pt-0 last:pb-0"
            data-testid={`transparency-parlay-${p.kind}`}
          >
            <p className="flex items-baseline justify-between gap-3 font-semibold">
              <span>{t(`transparency.parlays.kinds.${p.kind}`)}</span>
              <span className="numeric">
                {p.units === null ? intText(p.published) : fmtUnits(p.units)}
              </span>
            </p>
            <p className="text-muted-foreground">{countsText(p)}</p>
            {p.partial > 0 ? (
              <Note>{t("transparency.parlays.partial", { count: p.partial })}</Note>
            ) : null}
          </li>
        ))}
      </ul>
    </Block>
  );
}

/** Drawn from the picks it takes to give a mean; before that there is nothing to say. */
function LineValueBlock({ data }: { data: Transparency }) {
  const lv = data.line_value;
  if (lv.mean === null) return null;
  return (
    <Block
      id="line-value"
      title={<GlossaryTerm term="lineValue">{t("transparency.lineValue.title")}</GlossaryTerm>}
      subtitle={t("transparency.lineValue.text")}
      icon={<Scale className="h-4 w-4" />}
    >
      <dl className="grid grid-cols-2 gap-2">
        <Figure
          label={t("transparency.lineValue.mean")}
          value={pctText(lv.mean, 1, true)}
          note={t("transparency.lineValue.n", { count: lv.n })}
          testId="transparency-line-value-mean"
        />
        <Figure label={t("transparency.lineValue.positive")} value={pctText(lv.positive)} />
      </dl>
      {lv.minutes !== null ? (
        <Note>{t("transparency.lineValue.minutes", { minutes: intText(lv.minutes) })}</Note>
      ) : null}
    </Block>
  );
}

export function TransparencyBody({
  data,
  list = null,
}: {
  data: Transparency;
  /** The published picks one by one (it reads its own pages): drawn once there are any. */
  list?: ReactNode;
}) {
  const nothingYet = data.periods.find((p) => p.period === "all")?.published === 0;
  if (nothingYet)
    return (
      <div className="flex flex-col gap-4" data-testid="transparency-body" data-picks="none">
        <SaidBlock data={data} columns />
        <NoPicksYet data={data} />
      </div>
    );
  const units = unitsOf(data).length > 0;
  return (
    <div className="flex flex-col gap-4" data-testid="transparency-body" data-picks="some">
      {/* canvas sheet T08 (decision C-05): one page; on a phone and a tablet, its parts one tap away under the top bar */}
      <SectionIndex
        items={transparencyParts({ list: list !== null })}
        testId="transparency-index"
      />
      <TransparencySummary data={data} />
      {/* A phone reads units, percentages, picks, the rest. At a desk (sheet T07) the units and the picks go on the left, the
          percentages and the rest at the side: each column packs on its own, so no block waits for the one beside it. */}
      <div
        className="flex flex-col gap-4 lg:grid lg:grid-cols-[minmax(0,1fr)_minmax(0,24rem)] lg:grid-rows-[auto_auto_1fr] lg:items-start lg:gap-5"
        data-testid="transparency-columns"
      >
        <UnitsBlock data={data} className="min-w-0 lg:col-start-1 lg:row-start-1" />
        <div
          className={cn(
            "min-w-0 lg:col-start-2 lg:row-start-1",
            units ? "lg:row-span-2" : "lg:row-span-1",
          )}
        >
          <SaidBlock data={data} />
        </div>
        {list ? (
          <div
            className={cn(
              "min-w-0 lg:col-start-1",
              units ? "lg:row-span-2 lg:row-start-2" : "lg:row-span-3 lg:row-start-1",
            )}
          >
            {list}
          </div>
        ) : null}
        <div
          className={cn(
            "flex min-w-0 flex-col gap-4 empty:hidden lg:col-start-2 lg:gap-5",
            units ? "lg:row-start-3" : "lg:row-span-2 lg:row-start-2",
          )}
        >
          <MarketsBlock data={data} />
          <ParlaysBlock data={data} />
          <LineValueBlock data={data} />
          <DaysBlock data={data} />
        </div>
      </div>
      {data.data_as_of ? (
        <Note>{t("transparency.page.dataAsOf", { time: formatDateTime(data.data_as_of) })}</Note>
      ) : null}
    </div>
  );
}

export function TransparencyPage() {
  const auth = useAuth();
  // The owner reviews the page before readers see it (P9): the console's preview, always on for the owner here.
  const preview = auth.showAdmin ? "shadow" : undefined;
  const q = useQuery(live.transparency(preview));
  let body: ReactNode;
  if (q.isPending) body = <SkeletonCards count={3} />;
  else if (q.isError)
    body = (
      <Card>
        <ErrorState error={q.error} onRetry={() => void q.refetch()} />
      </Card>
    );
  else if (q.data.status !== "ok" || q.data.data === null)
    body = (
      <Card>
        <EmptyState title={t("transparency.page.notAvailable")} />
      </Card>
    );
  else body = <TransparencyBody data={q.data.data} list={<PickListSection preview={preview} />} />;
  return (
    <div
      className="mx-auto flex w-full max-w-3xl flex-col gap-4 lg:max-w-6xl lg:gap-5"
      data-testid="transparency-page"
    >
      <PageTitle title={t("transparency.page.title")} subtitle={t("transparency.page.subtitle")} />
      {preview && !auth.user?.transparency ? (
        <p
          className="rounded-lg border border-warning/40 bg-warning/10 px-3 py-2 text-sm text-foreground"
          data-testid="transparency-preview"
        >
          {t("transparency.page.preview")}
        </p>
      ) : null}
      {body}
    </div>
  );
}

/**
 * Mis picks (UX-512): what the reader keeps, in the order he looks for it - the picks and the parlays still to play, how he is doing and
 * the ones that are over -; at the desk, how he does goes in a column of its own. Who has kept nothing yet is told what the page is for.
 * Profit is in units of one stake: PrediGol handles no money.
 */
import { Link } from "@tanstack/react-router";
import { useInfiniteQuery, useQuery } from "@tanstack/react-query";
import { Bookmark } from "lucide-react";
import { buttonVariants } from "@/components/ui/button";
import { live } from "@/lib/api/v1/queries";
import { t } from "@/lib/i18n";
import { useGuideScreen } from "@/product/guides/context";
import { OrderedColumns } from "@/product/match/layouts";
import { Card, PageTitle } from "@/product/shared/States";
import { DONE_PARLAYS, DONE_PICKS, Finished } from "./mine/Finished";
import { HowYouDo } from "./mine/HowYouDo";
import { BuildParlay, OpenRecords } from "./mine/OpenRecords";
import { useReadOnly } from "./mine/ParlayCard";

export { UserParlayCard } from "./mine/ParlayCard";

/** What this page is for, for who has not kept anything: two ways to begin, and what happens then. */
export function NothingYet() {
  return (
    <Card
      className="mx-auto w-full max-w-2xl space-y-4 p-6 text-center sm:p-8"
      data-testid="mine-nothing"
    >
      <span className="mx-auto flex h-12 w-12 items-center justify-center rounded-full bg-primary-soft text-primary">
        <Bookmark aria-hidden className="h-5 w-5" />
      </span>
      <div className="space-y-2">
        <h2 className="font-display text-lg font-semibold">{t("records.mine.nothing.title")}</h2>
        <p className="text-sm text-muted-foreground">{t("records.mine.nothing.how")}</p>
        <p className="text-sm text-muted-foreground">{t("records.mine.nothing.then")}</p>
      </div>
      <div className="flex flex-wrap items-center justify-center gap-2">
        <Link to="/matches" className={buttonVariants({ variant: "primary" })}>
          {t("records.mine.open.seeMatches")}
        </Link>
        <Link to="/picks" className={buttonVariants({ variant: "secondary" })}>
          {t("records.mine.open.seePicks")}
        </Link>
        <span className="w-full">
          <BuildParlay />
        </span>
      </div>
    </Card>
  );
}

/** Whether the reader has kept anything at all, from the four answers the blocks ask for; null until it is known. */
function useKeptAnything(): boolean | null {
  const openPicks = useQuery(live.myOpenPicks);
  const openParlays = useQuery(live.myOpenParlays);
  const donePicks = useInfiniteQuery(DONE_PICKS);
  const doneParlays = useInfiniteQuery(DONE_PARLAYS);
  const all = [openPicks, openParlays, donePicks, doneParlays];
  const kept =
    (openPicks.data?.data.length ?? 0) +
    (openParlays.data?.data.length ?? 0) +
    (donePicks.data?.pages[0]?.meta.total ?? 0) +
    (doneParlays.data?.pages[0]?.meta.total ?? 0);
  if (kept > 0) return true;
  if (all.some((q) => q.isPending)) return null;
  // an answer that failed says nothing of what there is: the blocks tell the error
  return all.some((q) => q.isError);
}

export function MyPicksPage() {
  const readOnly = useReadOnly();
  const kept = useKeptAnything();
  // the guide explains the blocks: with nothing kept there is none, and what the page says is its own explanation
  useGuideScreen("my_picks", { ready: kept === true });
  return (
    <div className="settles mx-auto w-full max-w-6xl space-y-6" data-testid="my-picks-page">
      <PageTitle
        quiet
        {...(kept ? { guide: "my_picks" as const } : {})}
        title={t("records.mine.title")}
        subtitle={t("records.mine.subtitle")}
      />
      {readOnly ? (
        <p className="text-xs text-muted-foreground" data-testid="my-picks-read-only">
          {t("profile.membership.limited.readOnly")}
        </p>
      ) : null}
      {kept === false ? (
        <NothingYet />
      ) : (
        <OrderedColumns
          testId="my-picks-blocks"
          main={[
            { key: "open", order: 1, node: <OpenRecords /> },
            { key: "done", order: 3, node: <Finished /> },
          ]}
          side={[{ key: "how", order: 2, node: <HowYouDo /> }]}
        />
      )}
    </div>
  );
}

/** The reader's parlays alone, as the history of Parlays shows them. */
export function MyParlays() {
  return (
    <div className="space-y-6">
      <OpenRecords only="parlays" />
      <HowYouDo only="parlays" />
      <Finished only="parlays" />
    </div>
  );
}

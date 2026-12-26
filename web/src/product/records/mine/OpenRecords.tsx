/**
 * «Por jugar» (Mis picks, UX-512): the picks and the parlays of the reader still to be decided, the ones being played first and then the
 * ones that start soonest. It opens the page: until UX-512 they came after four cards of results, a recap without data and an empty list,
 * two screens and a half down on a phone.
 */
import { useState } from "react";
import { Link } from "@tanstack/react-router";
import { useQuery } from "@tanstack/react-query";
import { ChevronRight, Layers } from "lucide-react";
import { live } from "@/lib/api/v1/queries";
import type { UserParlay, UserPick } from "@/lib/api/v1/types_records";
import { t } from "@/lib/i18n";
import { SECTION_TITLE } from "@/product/shared/pageTitle";
import { Card, ErrorState, LoadingBlock } from "@/product/shared/States";
import { useSlip } from "../slipContext";
import { OpenParlayCard } from "./ParlayCard";
import { SavedPickRow } from "./PickRow";
import { byNext } from "./standing";

/** The parlays with their selections in sight before «Ver los demás»: one of seven selections is a screen of a phone. */
export const OPEN_SHOWN = 4;

/** «Armar un parlay»: opens Mi parlay, with how many selections it already holds. */
export function BuildParlay() {
  const slip = useSlip();
  return (
    <button
      type="button"
      onClick={() => slip.setOpen(true)}
      data-testid="build-parlay"
      className="tap-y relative inline-flex min-h-9 shrink-0 items-center gap-1.5 rounded-full border border-gold/50 bg-gold-soft px-3.5 text-xs font-semibold text-gold-strong transition-colors hover:bg-gold-soft/70"
    >
      <Layers aria-hidden className="h-3.5 w-3.5" />
      {t("records.mine.parlays.build")}
      {slip.legs.length > 0 ? <span className="numeric">· {slip.legs.length}</span> : null}
    </button>
  );
}

export function OpenView({
  picks,
  parlays,
}: {
  picks: readonly UserPick[];
  parlays: readonly UserParlay[];
}) {
  const [all, setAll] = useState(false);
  const soonest = byNext(parlays, (p) => p.legs);
  const shown = all ? soonest : soonest.slice(0, OPEN_SHOWN);
  return (
    <>
      {picks.length > 0 ? (
        <Card>
          <ul className="divide-y divide-border/70" data-testid="open-picks">
            {byNext(picks, (p) => [p]).map((p) => (
              <SavedPickRow key={p.id} pick={p} />
            ))}
          </ul>
          <p className="border-t border-border/60 px-4 py-2 text-caption text-subtle-foreground sm:px-5">
            {t("records.mine.picks.countsYours")}
          </p>
        </Card>
      ) : null}
      {shown.length > 0 ? (
        // at a desk in two columns that fill up by their own heights: a grid left a hole beside each long parlay
        <div className="gap-3 space-y-3 xl:columns-2" data-testid="open-parlays">
          {shown.map((p) => (
            <OpenParlayCard key={p.id} parlay={p} />
          ))}
        </div>
      ) : null}
      {shown.length < soonest.length ? (
        <button
          type="button"
          onClick={() => setAll(true)}
          data-testid="open-more"
          className="inline-flex min-h-11 items-center gap-1 text-sm font-semibold text-primary hover:underline focus-visible:outline-none focus-visible:ring-1 focus-visible:ring-ring"
        >
          {t("records.mine.open.more", { count: soonest.length - shown.length })}
          <ChevronRight aria-hidden className="h-4 w-4" />
        </button>
      ) : null}
    </>
  );
}

/** `only`: the parlays alone, as the history of Parlays shows them. */
export function OpenRecords({ only }: { only?: "parlays" | undefined }) {
  const picks = useQuery({ ...live.myOpenPicks, enabled: only !== "parlays" });
  const parlays = useQuery(live.myOpenParlays);
  const waiting = parlays.isPending || (only !== "parlays" && picks.isPending);
  const failed = parlays.isError ? parlays : picks.isError ? picks : null;
  const p = picks.data?.data ?? [];
  const l = parlays.data?.data ?? [];
  return (
    <section
      // Mi parlay leads here once it is saved (`SlipContents`)
      id="my-parlays"
      className="scroll-mt-24 space-y-3"
      aria-labelledby="mine-open-title"
      data-testid="open-records"
      data-guide="mine-saved"
    >
      <div className="flex items-center justify-between gap-3">
        <h2 id="mine-open-title" className={SECTION_TITLE}>
          {t("records.mine.open.title")}
        </h2>
        <BuildParlay />
      </div>
      {/* one that could not be read never hides the other */}
      {failed ? (
        <Card>
          <ErrorState error={failed.error} onRetry={() => void failed.refetch()} />
        </Card>
      ) : null}
      {waiting ? (
        <LoadingBlock className="h-64" />
      ) : p.length + l.length > 0 ? (
        <OpenView picks={p} parlays={l} />
      ) : failed ? null : (
        <Card className="space-y-1 p-4 sm:p-5" data-testid="open-none">
          <p className="text-sm font-semibold">{t("records.mine.open.none")}</p>
          <p className="text-sm text-muted-foreground">{t("records.mine.open.noneBody")}</p>
          <p className="flex flex-wrap gap-x-5">
            {(
              [
                ["/matches", "records.mine.open.seeMatches"],
                ["/picks", "records.mine.open.seePicks"],
              ] as const
            ).map(([to, label]) => (
              <Link
                key={to}
                to={to}
                className="inline-flex min-h-11 items-center gap-1 text-sm font-semibold text-primary hover:underline focus-visible:outline-none focus-visible:ring-1 focus-visible:ring-ring"
              >
                {t(label)}
                <ChevronRight aria-hidden className="h-4 w-4" />
              </Link>
            ))}
          </p>
        </Card>
      )}
    </section>
  );
}

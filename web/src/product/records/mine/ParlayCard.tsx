/**
 * A parlay of the reader (Mis picks, UX-512). Open: its name and its total odds, how it is going in a line, and each selection with its
 * match - when it starts, its minute and score, how it ended -, which opens the match (UX-490). Finished: one line with how many it got
 * right, its odds and its units; its selections, one tap away. When the prices were read is said once for the parlay: under each
 * selection it was seven more lines in a parlay of seven.
 */
import { useMutation } from "@tanstack/react-query";
import { Trash2 } from "lucide-react";
import { toast } from "@/lib/toast";
import { v1 } from "@/lib/api/v1/client";
import type { UserParlay } from "@/lib/api/v1/types_records";
import { useAuth } from "@/lib/auth/AuthProvider";
import { t } from "@/lib/i18n";
import { formatOdds } from "@/lib/i18n/format";
import { cn } from "@/lib/utils";
import { ConfirmAction } from "@/product/shared/Confirm";
import { Card, errorMessage } from "@/product/shared/States";
import { CorrectionNote } from "../CorrectionNote";
import { useRefreshMine } from "../hooks";
import { hasStarted } from "../model";
import { isSettled, LegBars } from "../parlayHistory";
import { parlayAnchor } from "./anchor";
import { OUTCOME, ParlayLegs, ParlayLine } from "./ParlayLine";
import { goingText, parlayName, pricesText } from "./parlayText";
import { goingOf } from "./standing";

/** A limited account reads its records and changes none of them (plan UX, A8): the server refuses the writes too. */
export function useReadOnly(): boolean {
  return useAuth().user?.membership?.limited ?? false;
}

function RemoveParlay({ parlay }: { parlay: UserParlay }) {
  const refresh = useRefreshMine();
  const remove = useMutation({
    mutationFn: () => v1.removeParlay(parlay.id),
    onSuccess: () => {
      toast(t("records.toast.parlayRemoved"));
      void refresh();
    },
    onError: (e) => toast.error(errorMessage(e)),
  });
  return (
    <ConfirmAction
      testId="remove-parlay"
      title={t("records.mine.parlays.confirmRemove.title")}
      body={t("records.mine.parlays.confirmRemove.body")}
      confirm={t("records.mine.parlays.confirmRemove.ok")}
      onConfirm={() => remove.mutate()}
      trigger={
        <button
          type="button"
          disabled={remove.isPending}
          data-testid="my-parlay-remove"
          className="-mr-2 inline-flex min-h-9 shrink-0 items-center gap-1 rounded-full px-2 text-xs font-medium text-muted-foreground hover:bg-elevated hover:text-foreground disabled:opacity-50 pointer-coarse:min-h-11"
        >
          <Trash2 aria-hidden className="h-3.5 w-3.5" />
          {t("records.mine.parlays.remove")}
        </button>
      }
    />
  );
}

/** A parlay still to be decided, with its selections in sight. */
export function OpenParlayCard({ parlay }: { parlay: UserParlay }) {
  const readOnly = useReadOnly();
  const removable =
    !readOnly && parlay.status === "READY" && !parlay.legs.some((l) => hasStarted(l.match));
  const playing = goingOf(parlay).state === "playing";
  const begun = parlay.legs.some((l) => l.status !== "PENDING") || playing;
  const prices = pricesText(parlay);
  return (
    <Card as="article" className="break-inside-avoid overflow-hidden">
      <div data-testid="my-parlay" data-status={parlay.status}>
        <header className="flex items-start justify-between gap-3 px-4 pb-3 pt-4 sm:px-5">
          <div className="min-w-0">
            <h3
              className="break-words font-display text-base font-semibold leading-snug"
              data-testid="my-parlay-name"
            >
              {parlayName(parlay)}
            </h3>
            <p
              className={cn(
                "mt-0.5 text-caption",
                playing ? "font-semibold text-primary" : "text-muted-foreground",
              )}
              data-testid="my-parlay-going"
            >
              {goingText(parlay)}
            </p>
          </div>
          <p className="shrink-0 text-right">
            <span className="numeric block font-display text-xl font-bold leading-tight text-gold-strong">
              {formatOdds(parlay.combined_odds)}
            </span>
            <span className="block text-caption text-muted-foreground">
              {t("records.mine.open.totalOdds")}
            </span>
          </p>
        </header>
        {begun ? <LegBars parlay={parlay} className="px-4 pb-3 sm:px-5" /> : null}
        <div className="border-t border-border/60">
          <ParlayLegs legs={parlay.legs} together={parlay.together} />
        </div>
        <CorrectionNote
          corrections={parlay.corrections}
          record="parlay"
          className="border-t border-border/60 px-4 py-2.5 sm:px-5"
        />
        {prices || removable ? (
          <footer className="flex items-center justify-between gap-3 border-t border-border/60 px-4 py-1.5 sm:px-5">
            <span
              className="numeric min-w-0 py-1 text-caption text-subtle-foreground"
              data-testid="my-parlay-prices"
            >
              {prices}
            </span>
            {removable ? <RemoveParlay parlay={parlay} /> : null}
          </footer>
        ) : null}
      </div>
    </Card>
  );
}

/** A parlay that is over: how it ended in a line; its selections, one tap away. */
export function DoneParlayRow({
  parlay,
  named,
}: {
  parlay: UserParlay;
  /** The address names it: it arrives open. */
  named?: boolean | undefined;
}) {
  return (
    <ParlayLine
      id={parlayAnchor(parlay.id)}
      named={named}
      name={parlayName(parlay)}
      outcome={OUTCOME[parlay.status as keyof typeof OUTCOME] ?? "void"}
      parlay={parlay}
      testId="my-parlay"
    />
  );
}

/** Either of the two, by its own state. */
export function UserParlayCard({ parlay }: { parlay: UserParlay }) {
  return isSettled(parlay) ? <DoneParlayRow parlay={parlay} /> : <OpenParlayCard parlay={parlay} />;
}

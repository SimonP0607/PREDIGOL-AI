/**
 * «Los de PrediGol» (Parlays, UX-513): the parlay of the day and the one over several days as PrediGol recorded them - built once,
 * frozen, followed to their result, each selection with why it is there. The switch comes only when both exist; one alone is shown as it
 * is. And when there is none, a line says why: until UX-513 a day without them - most days - opened the page with an empty card for each.
 */
import { useState } from "react";
import { Link } from "@tanstack/react-router";
import { useQuery } from "@tanstack/react-query";
import { ChevronRight, Hourglass, Layers } from "lucide-react";
import { live } from "@/lib/api/v1/queries";
import type { DailyBoard, ParlayRecord, RecordKind } from "@/lib/api/v1/types_records";
import { usePreviewParam } from "@/lib/auth/AuthProvider";
import { t } from "@/lib/i18n";
import { isSettled, ParlayRecordCard } from "@/product/records/ParlayRecordCard";
import { SECTION_TITLE } from "@/product/shared/pageTitle";
import { Card, ErrorState, LoadingBlock } from "@/product/shared/States";
import { AddToSlipButton } from "./AddToSlipButton";
import { CopyParlayButton } from "./CopyParlayButton";
import { KindSwitch } from "./KindSwitch";
import { MultiDayNotes } from "./MultiDayNotes";
import { OneIn } from "./OneIn";
import { ReadingNotes } from "./ReadingNotes";

const KINDS: readonly RecordKind[] = ["daily", "multiday"];

const parlayOf = (board: DailyBoard, kind: RecordKind) =>
  kind === "daily" ? board.daily_parlay : board.multiday_parlay;

/** The ones of a kind PrediGol has built today: of the readings there is one for each total people ask for (IA-726); before them, one alone. */
function builtOf(board: DailyBoard, kind: RecordKind): ParlayRecord[] {
  const given = (board.parlays ?? []).filter((p) => p.kind === kind && p.legs.length > 0);
  const one = parlayOf(board, kind);
  return given.length > 0 ? given : one && one.legs.length > 0 ? [one] : [];
}

/** The kinds PrediGol has built today: the ones with selections in them. */
export function builtKinds(board: DailyBoard | null | undefined): RecordKind[] {
  return board ? KINDS.filter((k) => builtOf(board, k).length > 0) : [];
}

/** Under a parlay PrediGol recorded: the way into Mi parlay and «Copiar» (sheet L01). */
function ParlayActions({ kind, parlay }: { kind: RecordKind; parlay: ParlayRecord }) {
  return (
    <div className="flex items-stretch gap-2 border-t border-gold/20 px-4 py-3 sm:px-5">
      <div className="min-w-0 flex-1 empty:hidden">
        <AddToSlipButton parlay={parlay} />
      </div>
      <CopyParlayButton parlay={parlay} kind={kind} />
    </div>
  );
}

/** Why there is none today, in a line: the day's picks are what a parlay is built with. */
export function NoneToday({ board }: { board: DailyBoard }) {
  const building = KINDS.some((k) => parlayOf(board, k)?.status === "BUILDING");
  const picks = board.set?.items.length ?? 0;
  const Icon = building ? Hourglass : Layers;
  return (
    <Card>
      <div
        className="grid grid-cols-[auto_minmax(0,1fr)] items-start gap-x-3.5 px-4 py-4 sm:px-5"
        data-empty-state
        data-testid={building ? "parlay-building" : "parlay-none"}
      >
        <span
          aria-hidden
          className="flex h-10 w-10 shrink-0 items-center justify-center rounded-full border border-border-strong bg-elevated text-subtle-foreground"
        >
          <Icon className="h-5 w-5" />
        </span>
        <div className="min-w-0 space-y-1">
          <p className="text-sm font-semibold">
            {t(building ? "parlays.ours.building" : "parlays.ours.none")}
          </p>
          <p className="text-sm text-muted-foreground">
            {t(
              board.parlays
                ? "parlays.ours.noReading"
                : building
                  ? "parlays.ours.buildingBody"
                  : picks > 0
                    ? "parlays.ours.noMix"
                    : "parlays.ours.noPicks",
            )}
          </p>
          {picks === 0 && !building && !board.parlays ? (
            <Link
              to="/picks"
              className="inline-flex min-h-11 items-center gap-1 text-sm font-semibold text-primary hover:underline focus-visible:outline-none focus-visible:ring-1 focus-visible:ring-ring"
            >
              {t("parlays.ours.why")}
              <ChevronRight aria-hidden className="h-4 w-4" />
            </Link>
          ) : null}
        </div>
      </div>
    </Card>
  );
}

export function OursView({ board }: { board: DailyBoard }) {
  const kinds = builtKinds(board);
  const [chosen, setChosen] = useState<RecordKind>("daily");
  const kind = kinds.includes(chosen) ? chosen : kinds[0];
  if (!kind) return <NoneToday board={board} />;
  return (
    <>
      {kinds.length > 1 ? <KindSwitch active={kind} onChange={setChosen} /> : null}
      {builtOf(board, kind).map((parlay) => (
        <ParlayRecordCard
          key={parlay.id}
          kind={kind}
          parlay={parlay}
          evaluation={board.evaluation_mode}
          chance={<OneIn kind={kind} market={parlay.reading?.p_market} />}
          notes={<ReadingNotes parlay={parlay} over={isSettled(parlay.status)} />}
          footer={<ParlayActions kind={kind} parlay={parlay} />}
        />
      ))}
      {kinds.length === 1 ? (
        <p className="text-caption text-subtle-foreground" data-testid="parlay-other-none">
          {t(`parlays.ours.only.${kind}`)}
        </p>
      ) : null}
      {kind === "multiday" ? <MultiDayNotes /> : null}
    </>
  );
}

export function OursBlock() {
  const board = useQuery(live.daily(usePreviewParam()));
  return (
    <section
      className="space-y-3"
      aria-labelledby="parlays-ours"
      data-testid="parlays-cards"
      data-guide="parlays-official"
    >
      <h2 id="parlays-ours" className={SECTION_TITLE}>
        {t("parlays.ours.title")}
      </h2>
      {board.data?.data ? (
        <OursView board={board.data.data} />
      ) : board.isError ? (
        <Card>
          <ErrorState error={board.error} onRetry={() => void board.refetch()} />
        </Card>
      ) : (
        <LoadingBlock className="h-40" />
      )}
    </section>
  );
}

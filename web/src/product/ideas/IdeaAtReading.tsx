/**
 * The pick at the end of the chronicle it comes from (C-19, UX-581): what was chosen, its first sentence, its probability and the odds it
 * is worth from; everything else is on its own page. Without one, what the reading said of each idea that had something behind it: a clear
 * reading whose odds already have it is an answer, not a hole. One that was withdrawn is said, with why.
 */
import { useId } from "react";
import { useQuery } from "@tanstack/react-query";
import { Link } from "@tanstack/react-router";
import { ChevronRight } from "lucide-react";
import { live } from "@/lib/api/v1/queries";
import type { IdeaPick, IdeaPicks } from "@/lib/api/v1/types_idea_picks";
import { fmtPct, formatOdds } from "@/lib/i18n/format";
import { cn } from "@/lib/utils";
import { OddsPill, ShadowBadge } from "@/product/shared/Bits";
import { whole } from "@/product/shared/whole";
import { IdeaState } from "./IdeaParts";
import { t } from "./ideasText";
import { given, ideaOf, said, selectionOf, sentences, standing } from "./model";

/** The ideas told when there is no pick: the ones with more behind them, not the whole catalogue. */
const TOLD = 3;

function PickHere({ pick }: { pick: IdeaPick }) {
  const selection = selectionOf(pick);
  const lead = sentences(pick, "idea")[0];
  return (
    <article
      className="relative flex flex-col gap-2.5 rounded-feature border border-border-strong/70 bg-elevated/40 p-4 transition-colors hover:border-border-strong"
      data-testid="idea-here"
      data-stands={pick.stands}
    >
      <div className="flex items-center justify-between gap-3">
        <h4 className="min-w-0 break-words text-subheading font-semibold">{selection}</h4>
        <OddsPill odds={pick.selection.odds} />
      </div>
      {lead ? (
        <p className="break-words text-pretty text-sm leading-relaxed text-foreground/90">
          {whole(lead)}
        </p>
      ) : null}
      <div className="mt-auto flex flex-wrap items-center gap-x-3 gap-y-2">
        <span className="relative z-10">
          <IdeaState pick={pick} />
        </span>
        <span className="text-[0.8125rem] text-muted-foreground">
          <b className="numeric font-bold text-foreground">
            {fmtPct(pick.selection.figure.pct / 100, 0)}
          </b>{" "}
          · {t("ideas.least.from", { odds: formatOdds(pick.selection.least_odds) })}
        </span>
        <Link
          to="/picks/$pickId"
          params={{ pickId: String(pick.id) }}
          aria-label={t("ideas.reading.whyOf", { selection })}
          className="ml-auto inline-flex min-h-6 items-center gap-1 text-sm font-semibold text-primary after:absolute after:inset-0 after:rounded-feature hover:underline focus-visible:outline-none focus-visible:after:ring-2 focus-visible:after:ring-ring"
        >
          {t("ideas.reading.why")}
          <ChevronRight aria-hidden className="h-4 w-4 shrink-0" />
        </Link>
      </div>
    </article>
  );
}

function NoPick({ data }: { data: IdeaPicks }) {
  const reading = given(data.reading);
  const withdrawn = data.picks.items.find((p) => p.stands === "retirado");
  if (withdrawn)
    return (
      <div className="space-y-1 text-sm leading-relaxed">
        <p className="font-semibold">{t("ideas.reading.withdrawn")}</p>
        <p className="text-foreground/90">{said(withdrawn.life.at(-1)?.text)}</p>
        <Link
          to="/picks/$pickId"
          params={{ pickId: String(withdrawn.id) }}
          className="tap-y relative inline-flex items-center gap-1 font-semibold text-primary hover:underline"
        >
          {t("ideas.reading.why")}
          <ChevronRight aria-hidden className="h-4 w-4 shrink-0" />
        </Link>
      </div>
    );
  if (!reading) return null;
  const told = reading.ideas
    .filter((i) => i.outcome === "sin_pick" && i.reasons > 0 && i.why_text !== null)
    .sort((a, b) => b.reasons - a.reasons)
    .slice(0, TOLD);
  return (
    <div className="space-y-2 text-sm leading-relaxed" data-testid="idea-none">
      <p className="font-semibold">{t("ideas.reading.none")}</p>
      {told.length > 0 ? (
        <ul className="space-y-1.5">
          {told.map((i) => (
            // one of each side: «es superior» comes twice
            <li key={`${i.idea.key}:${i.idea.side}`} className="text-foreground/90">
              <span className="font-semibold">{ideaOf(i)}.</span> {said(i.why_text)}
            </li>
          ))}
        </ul>
      ) : null}
      <p className="text-caption text-muted-foreground">
        {t("ideas.reading.looked", { count: reading.ideas.length })}
        {told.length === 0 ? ` ${t("ideas.reading.noReasons")}` : ""}
      </p>
    </div>
  );
}

/** Apart from the query, so that a test and a sample can draw it. */
export function IdeaAtReadingView({ data }: { data: IdeaPicks }) {
  const id = useId();
  const picks = data.picks.items.filter(standing);
  if (picks.length === 0 && data.picks.items.length === 0 && given(data.reading) === null)
    return null;
  return (
    <section
      aria-labelledby={id}
      className="space-y-3 border-t border-border pt-4"
      data-testid="idea-at-reading"
    >
      <div className="flex items-center justify-between gap-3">
        <h3
          id={id}
          className="min-w-0 break-words text-xs font-bold uppercase tracking-[0.1em] text-primary"
        >
          {t("ideas.reading.title", { count: Math.max(1, picks.length) })}
        </h3>
        <ShadowBadge compact />
      </div>
      {picks.length > 0 ? (
        <div
          className={cn(
            "grid gap-3",
            picks.length > 1 && "@[44rem]:auto-cols-fr @[44rem]:grid-flow-col",
          )}
        >
          {picks.map((p) => (
            <PickHere key={p.id} pick={p} />
          ))}
        </div>
      ) : (
        <NoPick data={data} />
      )}
    </section>
  );
}

export function IdeaAtReading({ fixtureId }: { fixtureId: number }) {
  const q = useQuery(live.matchIdeaPicks(fixtureId));
  const data = q.data?.data;
  return data ? <IdeaAtReadingView data={data} /> : null;
}

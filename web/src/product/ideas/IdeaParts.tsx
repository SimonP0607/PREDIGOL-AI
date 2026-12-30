/** Small pieces of a pick that comes out of a match's reading (UX-581), the same in its page, at the end of the chronicle and in a list. */
import type { ReactNode } from "react";
import { Link } from "@tanstack/react-router";
import {
  ArrowLeftRight,
  ChevronRight,
  CircleCheck,
  Timer,
  Undo2,
  type LucideIcon,
} from "lucide-react";
import { StatusBadge, type BadgeTone } from "@/components/primitives/StatusBadge";
import type { IdeaPick, IdeaStands } from "@/lib/api/v1/types_idea_picks";
import { formatOdds, fmtPct } from "@/lib/i18n/format";
import { formatKickoff } from "@/lib/time";
import { cn } from "@/lib/utils";
import { ResultBadge } from "@/product/records/Badges";
import { t } from "./ideasText";
import { resultOf, selectionOf } from "./model";

const STANDS: Record<IdeaStands, { tone: BadgeTone; icon: LucideIcon }> = {
  a_la_espera: { tone: "warning", icon: Timer },
  confirmado: { tone: "positive", icon: CircleCheck },
  cambiado: { tone: "info", icon: ArrowLeftRight },
  retirado: { tone: "neutral", icon: Undo2 },
};

/** Where it stands: a word and an icon, never the colour alone. */
export function StandsChip({ stands }: { stands: IdeaStands }) {
  const look = STANDS[stands] as (typeof STANDS)[IdeaStands] | undefined;
  if (!look) return null;
  const Icon = look.icon;
  return (
    <span data-testid="idea-stands" data-stands={stands} className="inline-flex">
      <StatusBadge tone={look.tone} dot={false}>
        <Icon aria-hidden className="h-3.5 w-3.5 shrink-0" />
        {t(`ideas.stands.${stands}`)}
      </StatusBadge>
    </span>
  );
}

/** How it ended, or where it stands until then. */
export function IdeaState({ pick }: { pick: IdeaPick }) {
  const result = resultOf(pick);
  return result ? <ResultBadge status={result.status} /> : <StandsChip stands={pick.stands} />;
}

/** One figure of the head: its name, itself and what it means. */
export function Figure({
  label,
  children,
  note,
  className,
}: {
  label: string;
  children: ReactNode;
  note?: ReactNode;
  className?: string | undefined;
}) {
  return (
    <div className={cn("min-w-0", className)}>
      <dt className="text-[0.8125rem] leading-tight text-muted-foreground">{label}</dt>
      <dd className="numeric mt-1 text-xl font-bold leading-tight">{children}</dd>
      {note ? <dd className="mt-1 text-caption text-muted-foreground">{note}</dd> : null}
    </div>
  );
}

/** A pick in one line of a list, with its match: the whole line goes to its page; what a result means is still one tap away. */
export function IdeaRow({ pick, note }: { pick: IdeaPick; note?: string | null }) {
  return (
    <li
      className="relative flex items-center gap-3 border-t border-border/70 px-4 py-3 transition-colors first:border-t-0 hover:bg-elevated/40"
      data-testid="idea-row"
      data-stands={pick.stands}
    >
      <div className="min-w-0 flex-1">
        <Link
          to="/picks/$pickId"
          params={{ pickId: String(pick.id) }}
          className="block break-words text-sm font-semibold after:absolute after:inset-0 focus-visible:outline-none focus-visible:after:ring-2 focus-visible:after:ring-inset focus-visible:after:ring-ring"
        >
          {selectionOf(pick)}
        </Link>
        <p className="mt-0.5 text-caption text-muted-foreground">
          {pick.match.home.name} – {pick.match.away.name} · {formatKickoff(pick.match.kickoff_at)}
        </p>
        {note ? <p className="mt-1 text-caption text-foreground-soft">{note}</p> : null}
        <div className="mt-2 flex flex-wrap items-center gap-x-3 gap-y-1">
          <span className="relative z-10">
            <IdeaState pick={pick} />
          </span>
          <span className="numeric text-caption text-muted-foreground">
            {fmtPct(pick.selection.figure.pct / 100, 0)} · {formatOdds(pick.selection.odds)}
          </span>
        </div>
      </div>
      <ChevronRight aria-hidden className="h-4 w-4 shrink-0 text-subtle-foreground" />
    </li>
  );
}

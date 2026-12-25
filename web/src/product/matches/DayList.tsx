/**
 * The day's competitions, one card each. Apart from the page (UX-489): the page's bar, its filters and its sheet are drawn at once, and
 * this - up to a thousand rows - only when what it shows changes.
 */
import {
  memo,
  useCallback,
  useLayoutEffect,
  useMemo,
  useRef,
  useState,
  type MouseEvent,
} from "react";
import { cn } from "@/lib/utils";
import { reasonOf, whyOf, type FollowSet } from "@/product/favorites/follow";
import type { Why } from "@/product/home/why";
import { rememberOpened } from "./backToList";
import { CompetitionSection } from "./CompetitionSection";
import type { CompetitionGroup, MatchItem } from "./model";
import { keepSizes, keptSizes } from "./sectionSize";

/** What the list shows: the competitions, whose they are and how many matches each shows before «Ver los N partidos». */
export interface DayListView {
  groups: CompetitionGroup[];
  follow: FollowSet | null;
  limit: number | undefined;
  /** The day and its filters: coming back to the same ones, the list has the heights it had. */
  key: string;
}

/** Why a competition is the reader's: a league they follow («Tu liga», or «Sugerida» while they chose none). */
function competitionWhy(id: number, name: string, follow: FollowSet | null): Why | null {
  if (!follow || !follow.leagues.has(id)) return null;
  return whyOf({ kind: "league", names: [name] }, follow.suggested);
}

/** Why a match is the reader's when its competition is not: a team they follow plays it. */
function rowWhyOf(follow: FollowSet) {
  return (item: MatchItem): Why | null => {
    const reason = reasonOf(item.match, follow);
    if (!reason || (reason.kind !== "team" && reason.kind !== "player")) return null;
    return whyOf(reason, follow.suggested);
  };
}

export const DayList = memo(function DayList({
  view,
  collapsed,
  onToggle,
  behind = false,
}: {
  view: DayListView;
  collapsed: ReadonlySet<number>;
  onToggle: (id: number) => void;
  /** Another list is being prepared: this one dims if it takes a moment. */
  behind?: boolean;
}) {
  const { groups, follow, limit, key } = view;
  const rowWhy = useMemo(() => (follow ? rowWhyOf(follow) : undefined), [follow]);
  const box = useRef<HTMLDivElement>(null);
  const [kept] = useState(() => keptSizes(key));
  const shown = useRef(key);
  useLayoutEffect(() => {
    shown.current = key;
  }, [key]);
  useLayoutEffect(() => {
    const el = box.current;
    return () => {
      const sizes = new Map<number, number>();
      for (const s of el?.querySelectorAll<HTMLElement>("[data-competition]") ?? [])
        sizes.set(Number(s.dataset["competition"]), s.clientHeight);
      keepSizes(shown.current, sizes);
    };
  }, []);

  // A row opened from here: «‹ Partidos» on the match goes back to this very entry (filters and scroll).
  const onListClick = useCallback((e: MouseEvent<HTMLDivElement>) => {
    const target = e.target instanceof Element ? e.target.closest("a[data-fixture-id]") : null;
    const id = Number(target?.getAttribute("data-fixture-id"));
    if (Number.isSafeInteger(id) && id > 0) rememberOpened(id);
  }, []);

  return (
    <div
      ref={box}
      className={cn("space-y-3 transition-opacity", behind && "opacity-60 delay-150")}
      data-testid="matches-list"
      data-guide="matches-list"
      onClickCapture={onListClick}
    >
      {groups.map((g) => (
        <CompetitionSection
          key={g.id}
          group={g}
          collapsed={collapsed.has(g.id)}
          onToggle={onToggle}
          why={competitionWhy(g.id, g.competition.name, follow)}
          rowWhy={follow && !follow.leagues.has(g.id) ? rowWhy : undefined}
          limit={limit}
          kept={kept.get(g.id)}
        />
      ))}
    </div>
  );
});

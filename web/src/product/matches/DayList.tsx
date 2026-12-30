/**
 * The day's competitions, one card each: in one column on a phone, and from 768 px in two, the second going on where the first ends
 * (UX-508). Apart from the page (UX-489): the page's bar, its filters and its sheet are drawn at once, and this - up to a thousand
 * rows - only when what it shows changes.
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
import { CompetitionSection, type Joined } from "./CompetitionSection";
import type { CompetitionGroup, MatchItem } from "./model";
import { limitOf, openByDefault, secondColumn } from "./open";
import { keepSizes, keptSizes, type RowPlaces } from "./sectionSize";

/** What the list shows: the competitions, whose they are and whether it is the whole day or what a search or a filter found. */
export interface DayListView {
  groups: CompetitionGroup[];
  follow: FollowSet | null;
  /** Which of the reader's houses and markets have each match (UX-568). */
  places: RowPlaces;
  /** The whole day: the big competitions and the reader's own come open and the rest closed. A search or a filter opens every one. */
  whole: boolean;
  /** The day and its filters: coming back to the same ones, the list has the heights it had. */
  key: string;
}

/** Whether a team or a player the reader follows plays in the competition, or the league is one of theirs. */
export function ownGroup(follow: FollowSet | null): (group: CompetitionGroup) => boolean {
  return (g) =>
    follow !== null &&
    (follow.leagues.has(g.id) || g.items.some((it) => reasonOf(it.match, follow) !== null));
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
  folds,
  onToggle,
  onStar,
  behind = false,
}: {
  view: DayListView;
  /** What the reader opened (true) or closed (false) themselves, by competition. */
  folds: ReadonlyMap<number, boolean>;
  onToggle: (id: number, open: boolean) => void;
  onStar?: (() => void) | undefined;
  /** Another list is being prepared: this one dims if it takes a moment. */
  behind?: boolean;
}) {
  const { groups, follow, places, whole, key } = view;
  const rowWhy = useMemo(() => (follow ? rowWhyOf(follow) : undefined), [follow]);
  const byItself = useMemo(() => openByDefault(groups, ownGroup(follow)), [groups, follow]);
  const second = useMemo(
    () => secondColumn(groups, (g) => !whole || byItself.has(g.id), whole),
    [groups, whole, byItself],
  );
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

  const isOpen = (g: CompetitionGroup) => folds.get(g.id) ?? (!whole || byItself.has(g.id));
  // the leagues the reader follows and the ones they opened, whole: they asked for them
  const limited = (g: CompetitionGroup) =>
    whole && folds.get(g.id) !== true && !(follow && !follow.suggested && follow.leagues.has(g.id));
  // closed ones one after another are one card; where the first column ends and the second begins, only on a phone
  const joined = (i: number, edge: number): Joined => {
    const [a, b] = [groups[i - 1], groups[i]];
    if (!a || !b || isOpen(a) || isOpen(b)) return "no";
    return i === edge ? "phone" : "always";
  };
  const section = (g: CompetitionGroup, i: number) => {
    const up = joined(i, second);
    return (
      <CompetitionSection
        key={g.id}
        group={g}
        open={isOpen(g)}
        up={up}
        down={joined(i + 1, second)}
        apart={up !== "no" || i === 0 ? "no" : i === second ? "phone" : "always"}
        onToggle={onToggle}
        onStar={onStar}
        rowWhy={follow && !follow.leagues.has(g.id) ? rowWhy : undefined}
        places={places}
        limit={limited(g) ? limitOf(g) : undefined}
        kept={kept.get(g.id)}
      />
    );
  };
  return (
    <div
      ref={box}
      className={cn(
        "transition-opacity md:grid md:grid-cols-2 md:items-start md:gap-4",
        behind && "opacity-60 delay-150",
      )}
      data-testid="matches-list"
      data-guide="matches-list"
      onClickCapture={onListClick}
    >
      <div>{groups.slice(0, second).map((g, i) => section(g, i))}</div>
      {second < groups.length ? (
        <div>{groups.slice(second).map((g, i) => section(g, second + i))}</div>
      ) : null}
    </div>
  );
});

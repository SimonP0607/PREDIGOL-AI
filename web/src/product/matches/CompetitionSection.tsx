/**
 * One competition of the day: a header that stays under the app bar and the list's bar of days
 * and states while its matches scroll past (tap to fold it away; the fold is kept for the tab),
 * then its matches by kick-off. A league the reader follows says so on its header («Tu liga» /
 * «Sugerida»), and a match shown because of a team they follow says so on its row (plan UX, B2).
 */
import { memo, useState } from "react";
import { ChevronDown } from "lucide-react";
import { CompetitionLogo, CountryFlag } from "@/components/football/Logos";
import { t } from "@/lib/i18n";
import { cn } from "@/lib/utils";
import { WhyChip } from "@/product/favorites/WhyChip";
import type { Why } from "@/product/home/why";
import { countryLabel } from "./country";
import { MatchRow } from "./MatchRow";
import type { CompetitionGroup, MatchItem } from "./model";
import { SIZED, sizeStyle } from "./sectionSize";

function whyKey(why: Why | null | undefined): string {
  if (!why) return "";
  return why.kind === "suggested" ? why.kind : `${why.kind}:${why.names.join("|")}`;
}

function CompetitionSectionView({
  group,
  collapsed,
  onToggle,
  why = null,
  rowWhy,
  limit,
  kept,
}: {
  group: CompetitionGroup;
  collapsed: boolean;
  onToggle: (id: number) => void;
  /** Why the whole competition is the reader's: a league they follow. */
  why?: Why | null;
  /** Why one of its matches is the reader's when the competition is not: a team they follow plays it. */
  rowWhy?: ((item: MatchItem) => Why | null) | undefined;
  /**
   * How many matches show before «Ver los N partidos» (lámina P01): the first ones by kick-off and every match in play. Only
   * a competition with more than one match beyond it is cut; a search or a filter passes none and shows every hit.
   */
  limit?: number | undefined;
  /** The height it had when the reader left the list, to come back to it as it was. */
  kept?: number | undefined;
}) {
  const [all, setAll] = useState(false);
  const cut = limit !== undefined && group.items.length > limit + 1;
  const items =
    cut && !all ? group.items.filter((it, i) => i < limit || it.group === "live") : group.items;
  const c = group.competition;
  const country = countryLabel(c.country, c.country_code);
  const headingId = `competition-${group.id}`;
  const listId = `competition-${group.id}-matches`;
  return (
    // what is far from the screen is there - for a search of the page, a screen reader, a link - and not drawn until it comes near
    <section
      aria-labelledby={headingId}
      style={sizeStyle(items, { more: cut, folded: collapsed }, kept)}
      className={cn("card-surface", SIZED)}
      data-testid="competition-group"
      data-competition={group.id}
    >
      <h2
        id={headingId}
        className={cn(
          // Under the app bar and under the list's own sticky bar of days and states (its height: --matches-bar-h). Above the
          // rows (the «N casas» chip is z-10) and below that bar (z-20): scrolling, no chip slides over it (AP-P02).
          "sticky top-[calc(var(--app-sticky-top)+var(--matches-bar-h,0px))] z-[15] rounded-t-card bg-card font-sans",
          collapsed ? "rounded-b-card" : "border-b border-border/70",
        )}
      >
        <button
          type="button"
          onClick={() => onToggle(group.id)}
          aria-expanded={!collapsed}
          aria-controls={listId}
          className={cn(
            "flex min-h-11 w-full items-center gap-2 px-3 py-2 text-left transition-colors hover:bg-elevated/40 focus-visible:outline-none focus-visible:ring-1 focus-visible:ring-inset focus-visible:ring-ring",
            "rounded-t-card",
            collapsed && "rounded-b-card",
          )}
        >
          <CompetitionLogo src={c.logo_url} name={c.name} size={18} />
          <span className="flex min-w-0 flex-wrap items-center gap-x-2 gap-y-0.5">
            <span className="min-w-0 break-words font-display text-[0.8125rem] font-bold leading-tight text-foreground-soft max-[299px]:text-xs">
              {c.name}
            </span>
            {why ? <WhyChip why={why} testId="competition-why" className="text-micro" /> : null}
            {/* without its flag the name is all there is: whole, on the next line if it does not fit */}
            {country && !c.flag_url ? (
              <span className="text-caption text-muted-foreground">{country}</span>
            ) : null}
          </span>
          {country && c.flag_url ? (
            <span className="flex min-w-0 shrink-[4] items-center gap-1.5 text-caption text-muted-foreground">
              <CountryFlag src={c.flag_url} name={country} height={11} />
              {/* On a phone the flag alone says it; the name joins it when there is room. */}
              <span className="hidden truncate sm:inline">{country}</span>
            </span>
          ) : null}
          <span className="ml-auto flex shrink-0 items-center gap-2 pl-1">
            {group.live > 0 ? (
              <span className="inline-flex items-center gap-1 text-caption font-semibold text-primary">
                <span aria-hidden className="h-1.5 w-1.5 rounded-full bg-primary" />
                {t("matches.group.live", { count: group.live })}
              </span>
            ) : null}
            <span className="numeric text-caption text-subtle-foreground">
              {t("matches.group.count", { count: group.items.length })}
            </span>
            <ChevronDown
              aria-hidden
              className={cn(
                "h-4 w-4 text-subtle-foreground transition-transform",
                collapsed && "-rotate-90",
              )}
            />
          </span>
        </button>
      </h2>
      {collapsed ? null : (
        <ul id={listId} className="divide-y divide-border/60 [&>li:last-child>div]:rounded-b-card">
          {items.map((item) => (
            <li key={item.match.id}>
              <MatchRow item={item} why={rowWhy ? rowWhy(item) : null} />
            </li>
          ))}
          {cut ? (
            <li>
              <button
                type="button"
                onClick={() => setAll((v) => !v)}
                aria-expanded={all}
                aria-controls={listId}
                data-testid="competition-more"
                className="flex min-h-11 w-full items-center justify-between gap-2 rounded-b-card px-3 py-2 text-left text-sm font-semibold text-foreground-soft transition-colors hover:bg-elevated/60 hover:text-foreground focus-visible:outline-none focus-visible:ring-1 focus-visible:ring-inset focus-visible:ring-ring"
              >
                {all
                  ? t("matches.group.fewer")
                  : t("matches.group.viewAll", { count: group.items.length })}
                <ChevronDown
                  aria-hidden
                  className={cn("h-4 w-4 text-subtle-foreground", all && "rotate-180")}
                />
              </button>
            </li>
          ) : null}
        </ul>
      )}
    </section>
  );
}

/** Drawn again only when something of it changes: folding one competition, or a chip of the bar, leaves the other hundred as they are. */
export const CompetitionSection = memo(
  CompetitionSectionView,
  (a, b) =>
    a.group === b.group &&
    a.collapsed === b.collapsed &&
    a.limit === b.limit &&
    a.onToggle === b.onToggle &&
    a.rowWhy === b.rowWhy &&
    whyKey(a.why) === whyKey(b.why),
);

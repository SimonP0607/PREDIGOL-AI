/**
 * One competition of the day: a header that stays under the app bar and the list's bar of days and states while its matches scroll past,
 * then its matches by kick-off. A tap on the header opens it or closes it (UX-508: the big ones and the reader's own come open, the
 * rest closed; what the reader opens or closes is kept for the tab). For a reader's account the star at its right follows the league, and
 * a match shown because of a team they follow says so on its row (plan UX, B2).
 */
import { memo, useState } from "react";
import { ChevronDown } from "lucide-react";
import { CompetitionLogo, CountryFlag } from "@/components/football/Logos";
import { t } from "@/lib/i18n";
import { cn } from "@/lib/utils";
import { LeagueStar } from "@/product/favorites/LeagueStar";
import type { Why } from "@/product/home/why";
import { countryLabel } from "./country";
import { MatchRow } from "./MatchRow";
import type { CompetitionGroup, MatchItem } from "./model";
import { firstOf } from "./open";
import { NO_ROW_PLACES, rowPlaces, SIZED, sizeStyle, type RowPlaces } from "./sectionSize";

/**
 * Closed competitions one after another are one card with a line between them, a table of contents of the day: whether the one before
 * (or the one after) is part of it. `phone`: only where the list is one column, the two being each in a column of their own on a wider
 * screen.
 */
export type Joined = "no" | "phone" | "always";

const UP: Record<Joined, string> = {
  no: "",
  phone: "max-md:rounded-t-none max-md:border-t-0",
  always: "rounded-t-none border-t-0",
};
const APART: Record<Joined, string> = { no: "", phone: "max-md:mt-2.5", always: "mt-2.5" };
const DOWN: Record<Joined, string> = {
  no: "",
  phone: "max-md:rounded-b-none",
  always: "rounded-b-none",
};

function CompetitionSectionView({
  group,
  open,
  up = "no",
  down = "no",
  apart = "no",
  onToggle,
  onStar,
  rowWhy,
  places = NO_ROW_PLACES,
  limit,
  kept,
}: {
  group: CompetitionGroup;
  open: boolean;
  up?: Joined;
  down?: Joined;
  /** The room above it: none for the first of a column nor for one joined to the one before. */
  apart?: Joined;
  onToggle: (id: number, open: boolean) => void;
  /** Just before the reader follows the league or stops following it. */
  onStar?: (() => void) | undefined;
  /** Why one of its matches is the reader's when the competition is not: a team they follow plays it. */
  rowWhy?: ((item: MatchItem) => Why | null) | undefined;
  /** Which of the reader's houses and markets have each match. */
  places?: RowPlaces | undefined;
  /**
   * How many matches show before «Ver los N partidos» (lámina P01): the first ones by kick-off, and any of a team they follow. Only a
   * competition with more than one match beyond it is cut; one the reader follows or opened, a search or a filter passes none and
   * shows every match.
   */
  limit?: number | undefined;
  /** The height it had when the reader left the list, to come back to it as it was. */
  kept?: number | undefined;
}) {
  const [all, setAll] = useState(false);
  const first = firstOf(group, limit, (it) => (rowWhy?.(it) ?? null) !== null);
  const cut = first.length < group.items.length;
  const items = all ? group.items : first;
  const c = group.competition;
  const country = countryLabel(c.country, c.country_code);
  const headingId = `competition-${group.id}`;
  const listId = `competition-${group.id}-matches`;
  return (
    // what is far from the screen is there - for a search of the page, a screen reader, a link - and not drawn until it comes near
    <section
      aria-labelledby={headingId}
      style={sizeStyle(items, { more: cut, folded: !open }, kept, places)}
      className={cn("card-surface", APART[apart], UP[up], DOWN[down], SIZED)}
      data-testid="competition-group"
      data-competition={group.id}
      data-open={open ? "true" : "false"}
    >
      <div
        className={cn(
          // Under the app bar and under the list's own sticky bar of days and states (its height: --matches-bar-h); above the rows
          // and below that bar (z-20) while it scrolls (AP-P02).
          "sticky top-[calc(var(--app-sticky-top)+var(--matches-bar-h,0px))] z-[15] flex bg-card",
          open ? "rounded-t-card border-b border-border/70" : "rounded-[inherit]",
        )}
      >
        <h2 id={headingId} className="min-w-0 flex-1 font-sans">
          <button
            type="button"
            onClick={() => onToggle(group.id, !open)}
            aria-expanded={open}
            aria-controls={listId}
            className={cn(
              "flex min-h-11 w-full items-center gap-2 rounded-l-[inherit] py-2 pl-3 pr-1 text-left transition-colors hover:bg-elevated/40 focus-visible:outline-none focus-visible:ring-1 focus-visible:ring-inset focus-visible:ring-ring",
            )}
          >
            {/* on the narrowest phones the name needs the crest's room: «Championship» was cut in two */}
            <CompetitionLogo
              src={c.logo_url}
              name={c.name}
              size={18}
              className="max-[319px]:hidden"
            />
            <span className="min-w-0 break-words font-display text-[0.8125rem] font-bold leading-tight text-foreground-soft max-[299px]:text-xs">
              {c.name}
              {country && c.flag_url ? (
                // after the last word, wherever the name ends
                <>
                  {" "}
                  <span className="ml-1 inline-block align-[-0.0625rem]">
                    <CountryFlag src={c.flag_url} name={country} height={11} />
                  </span>
                </>
              ) : country ? (
                <span className="ml-2 font-sans text-caption font-normal text-muted-foreground">
                  {country}
                </span>
              ) : null}
            </span>
            <span className="ml-auto flex shrink-0 items-center gap-2 pl-1">
              {group.live > 0 ? (
                <span className="inline-flex items-center gap-1 text-caption font-semibold text-primary">
                  <span aria-hidden className="h-1.5 w-1.5 rounded-full bg-primary" />
                  {t("matches.group.live", { count: group.live })}
                </span>
              ) : null}
              <span
                className={cn(
                  "numeric text-caption text-subtle-foreground",
                  // on a phone, what is in play is what the header says
                  group.live > 0 && "max-sm:sr-only",
                )}
              >
                {t("matches.group.count", { count: group.items.length })}
              </span>
              <ChevronDown
                aria-hidden
                className={cn(
                  "h-4 w-4 text-subtle-foreground transition-transform",
                  open && "rotate-180",
                )}
              />
            </span>
          </button>
        </h2>
        <LeagueStar
          league={{
            id: c.id,
            name: c.name,
            country: c.country,
            logo_url: c.logo_url ?? null,
            flag_url: c.flag_url ?? null,
          }}
          onChange={onStar}
        />
      </div>
      {open ? (
        <ul
          id={listId}
          className="divide-y divide-border/60 [&>li:last-child>*]:rounded-b-card"
          data-testid="competition-matches"
        >
          {items.map((item) => (
            <li key={item.match.id}>
              <MatchRow
                item={item}
                why={rowWhy ? rowWhy(item) : null}
                places={rowPlaces(item, places)}
              />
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
                className="flex min-h-11 w-full items-center justify-between gap-2 px-3 py-2 text-left text-sm font-semibold text-foreground-soft transition-colors hover:bg-elevated/60 hover:text-foreground focus-visible:outline-none focus-visible:ring-1 focus-visible:ring-inset focus-visible:ring-ring"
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
      ) : null}
    </section>
  );
}

/** Drawn again only when something of it changes: opening one competition, or a chip of the bar, leaves the other hundred as they are. */
export const CompetitionSection = memo(
  CompetitionSectionView,
  (a, b) =>
    a.group === b.group &&
    a.open === b.open &&
    a.up === b.up &&
    a.down === b.down &&
    a.apart === b.apart &&
    a.limit === b.limit &&
    a.onToggle === b.onToggle &&
    a.onStar === b.onStar &&
    a.rowWhy === b.rowWhy &&
    a.places === b.places,
);

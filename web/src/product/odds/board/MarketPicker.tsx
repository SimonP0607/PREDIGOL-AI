/**
 * «Más mercados» (UX-514): every market the day has prices for, by families that open and close, each with what is chosen in it in one
 * line and how many matches have it; and a search («córners», «hándicap», «goleador»). Choosing one shows its prices for every match,
 * in the same list. It takes the place of the tabs and the two rows of chips of the view by market.
 */
import { useMemo, useState } from "react";
import { ChevronDown, Search } from "lucide-react";
import { t } from "../oddsText";
import { cn } from "@/lib/utils";
import { fieldVariants } from "@/components/ui/field";
import {
  Sheet,
  SheetContent,
  SheetDescription,
  SheetHeader,
  SheetTitle,
} from "@/components/ui/sheet";
import { Loading } from "@/components/system/Loading";
import { SkeletonBlock } from "@/product/shared/States";
import { periodName } from "../data/markets";
import { searchMarkets, tabName, type FamilyTab, type TabMarket } from "../data/tabs";
import { marketAbout, marketNameOf } from "../data/marketNames";
import type { DayKey } from "../data/model";
import { dayLabel } from "./DayTabs";
import { MAIN_MARKETS } from "./model";

function MarketButton({
  market,
  on,
  onChoose,
}: {
  market: TabMarket;
  on: boolean;
  onChoose: (market: TabMarket) => void;
}) {
  const about = marketAbout(market.info);
  return (
    <button
      type="button"
      aria-pressed={on}
      onClick={() => onChoose(market)}
      data-testid="odds-market-option"
      data-market={market.key}
      className={cn(
        "flex min-h-11 w-full items-start gap-3 px-4 py-2.5 text-left transition-colors hover:bg-elevated/60 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-inset focus-visible:ring-ring",
        on && "bg-primary-soft",
      )}
    >
      <span className="min-w-0 flex-1">
        <span className={cn("block text-sm font-semibold", on && "text-primary")}>
          {marketNameOf(market.info)}
          {market.defaultPeriod === "FT" || market.defaultPeriod === "INTERVAL" ? null : (
            <span className="font-normal text-muted-foreground">
              {" · "}
              {periodName(market.defaultPeriod)}
            </span>
          )}
        </span>
        {about ? (
          <span className="mt-0.5 block text-caption text-muted-foreground">{about}</span>
        ) : null}
      </span>
      <span className="numeric mt-0.5 shrink-0 text-caption text-subtle-foreground">
        {t("matches.group.count", { count: market.fixtures })}
      </span>
    </button>
  );
}

/** The families without the markets a phone already has as chips: «Más» is what is not there. */
function besides(tabs: readonly FamilyTab[], keys: ReadonlySet<string>): FamilyTab[] {
  return tabs.flatMap((x) => {
    const markets = x.markets.filter((m) => !keys.has(m.key));
    return markets.length > 0 ? [{ ...x, markets }] : [];
  });
}

const CHIPS: ReadonlySet<string> = new Set(MAIN_MARKETS.map((m) => m.key));

/** The markets a search names, or the families: the first open - what most look for -, the others a tap away. */
function Options({
  tabs: all,
  chips,
  query,
  market,
  onChoose,
}: {
  tabs: readonly FamilyTab[];
  /** The main three are chips over the list: the families leave them out, a search still finds them. */
  chips: boolean;
  query: string;
  market: string | null;
  onChoose: (market: TabMarket) => void;
}) {
  const hits = useMemo(() => searchMarkets(all, query, 40), [all, query]);
  const tabs = useMemo(() => (chips ? besides(all, CHIPS) : all), [chips, all]);
  // what is on opens its own family; without a market, the first one
  const holder = tabs.find((x) => x.markets.some((m) => m.key === market)) ?? tabs[0];
  if (query.trim().length >= 3)
    return hits.length > 0 ? (
      <ul className="card-surface divide-y divide-border/60 overflow-hidden rounded-card">
        {hits.map((h) => (
          <li key={h.market.key}>
            <MarketButton market={h.market} on={h.market.key === market} onChoose={onChoose} />
          </li>
        ))}
      </ul>
    ) : (
      <p
        role="status"
        className="px-1 text-sm text-muted-foreground"
        data-testid="odds-market-none"
      >
        {t("oddspage.picker.none")}
      </p>
    );
  return (
    <div className="card-surface divide-y divide-border/60 overflow-hidden rounded-card">
      {tabs.map((tab) => (
        <details
          key={tab.key}
          open={tab === tabs[0] || tab === holder}
          className="group/f"
          data-testid="odds-market-family"
        >
          <summary className="flex min-h-12 cursor-pointer list-none items-center gap-3 px-4 py-2.5 hover:bg-elevated/40 [&::-webkit-details-marker]:hidden">
            <span className="min-w-0 flex-1 text-sm font-semibold">{tabName(tab.key)}</span>
            <span className="numeric text-caption text-muted-foreground">
              {t("oddspage.sheet.markets", { count: tab.markets.length })}
            </span>
            <ChevronDown
              aria-hidden
              className="h-4 w-4 shrink-0 text-subtle-foreground transition-transform group-open/f:rotate-180"
            />
          </summary>
          <ul className="divide-y divide-border/50 border-t border-border/60">
            {tab.markets.map((m) => (
              <li key={m.key}>
                <MarketButton market={m} on={m.key === market} onChoose={onChoose} />
              </li>
            ))}
          </ul>
        </details>
      ))}
    </div>
  );
}

export function MarketPicker({
  open,
  onOpenChange,
  tabs,
  day,
  pending,
  market,
  wide,
  onChoose,
}: {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  tabs: readonly FamilyTab[];
  day: DayKey;
  /** The markets are still being asked for. */
  pending: boolean;
  /** The one on show; null: the main ones. */
  market: string | null;
  /** On a wide screen it comes from the side; on a phone, from the bottom. */
  wide: boolean;
  onChoose: (market: TabMarket) => void;
}) {
  const [query, setQuery] = useState("");
  return (
    <Sheet
      open={open}
      onOpenChange={(next) => {
        if (!next) setQuery("");
        onOpenChange(next);
      }}
    >
      <SheetContent
        side={wide ? "right" : "bottom"}
        closeLabel={t("common.close")}
        data-testid="odds-markets-sheet"
        className={cn(
          "flex flex-col gap-3 overflow-y-auto",
          wide
            ? "w-full px-5 py-5 sm:max-w-lg"
            : "max-h-[92dvh] px-4 pb-[calc(1.25rem+env(safe-area-inset-bottom))] pt-5",
        )}
      >
        <SheetHeader className="space-y-1 pr-10 text-left">
          <SheetTitle className="text-subheading">{t("oddspage.market.more")}</SheetTitle>
          <SheetDescription className="text-small text-muted-foreground">
            {t("oddspage.picker.body")}
          </SheetDescription>
        </SheetHeader>
        <label className="relative block">
          <span className="sr-only">{t("oddspage.picker.search")}</span>
          <Search
            aria-hidden
            className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-subtle-foreground"
          />
          <input
            type="search"
            value={query}
            maxLength={60}
            autoComplete="off"
            onChange={(e) => setQuery(e.target.value)}
            placeholder={t("oddspage.picker.placeholder")}
            className={cn(fieldVariants(), "pl-9")}
            data-testid="odds-market-search"
          />
        </label>
        {tabs.length > 0 ? (
          <Options tabs={tabs} chips={!wide} query={query} market={market} onChoose={onChoose} />
        ) : pending ? (
          <Loading className="space-y-2">
            {[0, 1, 2, 3].map((i) => (
              <SkeletonBlock key={i} className="h-12 rounded-card" />
            ))}
          </Loading>
        ) : (
          <p className="text-sm text-muted-foreground">
            {t("oddspage.picker.empty", { day: dayLabel(day).toLowerCase() })}
          </p>
        )}
      </SheetContent>
    </Sheet>
  );
}

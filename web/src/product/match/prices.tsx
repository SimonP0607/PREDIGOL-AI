/**
 * Prices on the Match Center: the best price per selection across bookmakers before the
 * match, and the in-play price (withdrawn and suspended states shown as such).
 */
import type { ReactNode } from "react";
import { Lock, Radio, TrendingUp } from "lucide-react";
import { cn } from "@/lib/utils";
import { t } from "@/lib/i18n";
import { fmtLine, formatOdds, fmtPct } from "@/lib/i18n/format";
import { formatDateTime } from "@/lib/time";
import type { MarketPriceStatus } from "@/lib/api/v1/types";
import { useNoPrices } from "@/lib/auth/AuthProvider";
import { SelectablePrice } from "@/product/odds/SelectablePrice";
import { OddsPill } from "@/product/shared/Bits";
import { marketName } from "@/product/shared/markets";
import { priceVariants } from "@/product/shared/price";
import { priceChooser, type Choose } from "./choose";
import { probText } from "./marketMarks";
import type { MyHouse } from "./myBooks";
import { t as tb } from "@/product/favorites/myBooksText";
import type { MatchCtx } from "./context";
import {
  ageLevel,
  currentQuotes,
  latestCapture,
  liveMarkets,
  marketBoards,
  tileLabel,
  type BestPrice,
  type LivePrice,
} from "./model";
import { Block, CenterSection, FreshnessLabel, MoreButton, SectionNote } from "./ui";

/** One selection, stacked: label, best price, who offers it (and how many quote it). */
export function PriceTile({
  label,
  price,
  showBooks = false,
  choose,
  note,
}: {
  label: string;
  price: BestPrice | null;
  showBooks?: boolean;
  choose?: Choose | undefined;
  /** A line under the bookmaker: where the price opened. */
  note?: ReactNode;
}) {
  return (
    <div className="flex min-w-0 flex-col items-center gap-1.5 rounded-lg border border-border bg-elevated/40 px-1.5 py-2.5 text-center">
      <span className="min-h-8 w-full break-words text-xs leading-4 text-muted-foreground">
        {label}
      </span>
      {price ? (
        choose ? (
          <SelectablePrice sel={choose(price)} save />
        ) : (
          <OddsPill odds={price.odds} />
        )
      ) : (
        <span className="numeric py-1 text-sm text-subtle-foreground">—</span>
      )}
      <span className="w-full truncate text-micro leading-4 text-subtle-foreground">
        {price ? price.bookmaker : t("match.prices.noPrice")}
      </span>
      {showBooks && price ? (
        <span className="-mt-1 text-micro text-subtle-foreground">
          {t("match.markets.books", { count: price.books })}
        </span>
      ) : null}
      {note ? <span className="-mt-1 text-micro text-subtle-foreground">{note}</span> : null}
    </div>
  );
}

/** One selection on a line row: price, then bookmaker and how many quote it. */
export function PriceInline({
  price,
  prefix,
  choose,
  note,
}: {
  price: BestPrice | null;
  prefix?: ReactNode;
  choose?: Choose | undefined;
  /** A line under the bookmaker: how old the price is. */
  note?: ReactNode;
}) {
  if (!price) return <span className="numeric text-sm text-subtle-foreground">—</span>;
  return (
    <div className="flex min-w-0 flex-col items-start gap-0.5">
      <span className="flex items-center gap-1.5">
        {prefix}
        {choose ? (
          <SelectablePrice sel={choose(price)} size="sm" />
        ) : (
          <OddsPill odds={price.odds} size="sm" />
        )}
      </span>
      <span className="max-w-full truncate text-micro text-subtle-foreground">
        {price.bookmaker} · {t("match.markets.books", { count: price.books })}
      </span>
      {note ? <span className="max-w-full text-micro text-subtle-foreground">{note}</span> : null}
    </div>
  );
}

type LiveState = "open" | "suspended" | "withdrawn";

function liveState(price: LivePrice | null): LiveState {
  if (!price || price.odds === null) return "withdrawn";
  return price.suspended ? "suspended" : "open";
}

/** An in-play price: open, locked while suspended, or withdrawn for now. */
export function LiveOdds({ price, size = "md" }: { price: LivePrice | null; size?: "sm" | "md" }) {
  const state = liveState(price);
  if (state === "open") return <OddsPill odds={price?.odds} size={size} />;
  if (state === "suspended") {
    return (
      <span
        title={t("match.liveOdds.suspendedHelp")}
        aria-disabled="true"
        data-state="suspended"
        className={priceVariants({ size, tone: "locked" })}
      >
        <Lock aria-hidden className="h-3 w-3" />
        <span className="line-through opacity-70">{formatOdds(price?.odds)}</span>
        <span className="sr-only">{t("match.liveOdds.suspended")}</span>
      </span>
    );
  }
  return (
    <span
      title={t("match.liveOdds.withdrawnHelp")}
      className={cn(
        priceVariants({ size, tone: "none" }),
        size === "sm" ? "text-micro" : "text-xs",
      )}
    >
      {t("match.liveOdds.withdrawn")}
    </span>
  );
}

export function LiveTile({ label, price }: { label: string; price: LivePrice | null }) {
  const state = liveState(price);
  return (
    <div className="flex min-w-0 flex-col items-center gap-1.5 rounded-lg border border-border bg-elevated/40 px-1.5 py-2.5 text-center">
      <span className="min-h-8 w-full break-words text-xs leading-4 text-muted-foreground">
        {label}
      </span>
      <LiveOdds price={price} />
      <span className="w-full truncate text-micro leading-4 text-subtle-foreground">
        {state === "suspended"
          ? t("match.liveOdds.suspended")
          : state === "open" && price?.minute !== null && price?.minute !== undefined
            ? t("match.liveOdds.atMinute", { minute: price.minute })
            : " "}
      </span>
    </div>
  );
}

/**
 * One selection as a compact row (AP-P06, board «Match Center · Resumen»): the selection and who offers it on
 * the left, the price - the same SelectablePrice - on the right. One row per selection, so it reads the same in
 * the 400 px side column of the desktop and on a phone. Also the market-row piece of AP-P08.
 */
export function PriceRow({
  label,
  price,
  choose,
  note,
  prob,
  mine,
}: {
  label: string;
  price: BestPrice | null;
  choose?: Choose | undefined;
  /** After the bookmaker: how old the price is. */
  note?: ReactNode;
  /** PrediGol's probability of the selection, beside its price (second audit); nothing when the API sends none. */
  prob?: { pct: number; preliminary: boolean } | null | undefined;
  /** «Mis casas» (BE-132, P16): what the reader's houses pay; the price on the right stays the best of all. */
  mine?: MyHouse | null | undefined;
}) {
  return (
    // the name and its house on as many lines as they need, never cut; with less than 5.5 rem left beside them (a folded phone) the
    // figures go under (UX-492)
    <li className="flex min-h-11 flex-wrap items-center justify-between gap-x-3 gap-y-1 border-t border-border/60 py-1 first:border-t-0">
      <span className="flex min-w-[min(100%,5.5rem)] flex-1 basis-0 flex-col">
        <span className="break-words text-sm font-medium">{label}</span>
        {price && mine?.kind === "mine" ? (
          <span
            className="break-words text-micro leading-4 text-subtle-foreground"
            data-mine="mine"
          >
            {mine.name} · <span className="text-positive">{tb("mybooks.yours")}</span>
            {note ? <> · {note}</> : null}
          </span>
        ) : (
          <span className="break-words text-micro leading-4 text-subtle-foreground">
            {price ? price.bookmaker : t("match.prices.noPrice")}
            {price && note ? <> · {note}</> : null}
          </span>
        )}
        {price && mine?.kind === "elsewhere" ? (
          <span
            className="numeric break-words text-micro leading-4 text-foreground-soft"
            data-mine="elsewhere"
          >
            {tb("mybooks.inYours", { odds: formatOdds(String(mine.odds)), house: mine.name })}
          </span>
        ) : price && mine?.kind === "none" ? (
          <span
            className="break-words text-micro leading-4 text-subtle-foreground"
            data-mine="none"
          >
            {tb("mybooks.notInYours")}
          </span>
        ) : null}
      </span>
      <span className="ml-auto flex shrink-0 items-center gap-3">
        {prob ? (
          <span
            className="numeric flex flex-col items-end leading-tight"
            data-testid="row-prob"
            title={prob.preliminary ? t("match.prices.probPreliminary") : undefined}
          >
            <span className="text-sm font-semibold">
              {probText(prob.pct)}
              {prob.preliminary ? "*" : ""}
            </span>
            <span className="text-micro text-subtle-foreground">{t("match.prices.probLabel")}</span>
          </span>
        ) : null}
        {price ? (
          choose ? (
            <SelectablePrice sel={choose(price)} />
          ) : (
            <OddsPill odds={price.odds} />
          )
        ) : (
          <span className="numeric text-sm text-subtle-foreground">—</span>
        )}
      </span>
    </li>
  );
}

function RowList({ title, children }: { title: string; children: ReactNode }) {
  return (
    <div>
      <h3 className="mb-0.5 text-label text-subtle-foreground">{title}</h3>
      <ul className="m-0 list-none p-0">{children}</ul>
    </div>
  );
}

function TileRow({ title, children, cols }: { title: string; children: ReactNode; cols: 2 | 3 }) {
  return (
    <div>
      <h3 className="mb-1.5 text-label text-subtle-foreground">{title}</h3>
      <div className={cn("grid gap-2", cols === 3 ? "grid-cols-3" : "grid-cols-2")}>{children}</div>
    </div>
  );
}

/**
 * Before kick-off, at the end of the summary: 1X2, over/under 2.5 and both-teams-score at their best CURRENT price - the
 * quotes of the newest pre-match capture (plan Partidos y Match Center, R5), so a bookmaker that withdrew its price is never
 * the best one. A market left without a current quote is not shown. The note says what the best price is among: the
 * bookmakers PrediGol reads, not the whole market.
 */
export function QuickPricesBlock({ ctx }: { ctx: MatchCtx }) {
  // «solo fútbol» or a pause (PM-14-07): not the prices, nor the houses, nor the way to them - in the three blocks of the Resumen
  if (useNoPrices()) return null;
  const { markets, match: m } = ctx;
  const choose = priceChooser(ctx);
  const sides = { home: m.home.name, away: m.away.name };
  const quotes = markets.status === "ok" ? markets.data : [];
  const current = currentQuotes(quotes, "prematch");
  const boards = marketBoards(current, "prematch");
  const one = boards.find((b) => b.market === "1X2")?.rows[0];
  // D1 del dueño (5-dic-2026, lámina P13): the Resumen shows the 1X2 alone; every other market is one tap away in Mercados.
  const others = boards.some((b) => b.market !== "1X2" && b.rows.length > 0);
  const updated = latestCapture(current, "prematch");
  const books = new Set(current.map((q) => q.bookmaker_id)).size;
  const nothing = !one && !others;

  return (
    <Block
      title={t("match.prices.title")}
      icon={<TrendingUp />}
      right={updated ? <FreshnessLabel at={updated} level={ageLevel(updated, 60, 360)} /> : null}
    >
      {nothing ? (
        ctx.priceStatus.length ? (
          <PriceStatusNotes ctx={ctx} />
        ) : (
          <SectionNote status={markets.status === "ok" ? "empty" : markets.status}>
            {t("match.prices.none")}
          </SectionNote>
        )
      ) : (
        <div className="space-y-3.5">
          {one ? (
            <RowList title={marketName("1X2")}>
              {one.cells.map((c, i) => (
                <PriceRow
                  key={i}
                  label={tileLabel("1X2", ["Home", "Draw", "Away"][i] ?? "", null, sides)}
                  price={c}
                  choose={choose}
                />
              ))}
            </RowList>
          ) : (
            <p className="text-caption text-muted-foreground" data-testid="prices-no-1x2">
              {t("match.prices.no1x2")}
            </p>
          )}
          <PriceStatusNotes ctx={ctx} />
          <div className="flex flex-wrap items-center justify-between gap-x-3 gap-y-1 border-t border-border/70 pt-2">
            <span className="text-caption text-subtle-foreground">
              {t("match.prices.bestOf", { count: books })}
              {choose ? ` ${t("odds.parlay.help")}` : ""}
            </span>
            <MoreButton onClick={() => ctx.goTo("markets")}>
              {t("match.prices.allMarkets")}
            </MoreButton>
          </div>
        </div>
      )}
    </Block>
  );
}

/**
 * Once the match is over (UX-275): the last PRE-MATCH odds the capture kept, as history - labelled with the day and hour
 * they were seen, read-only (no «Mi parlay» button: they can no longer be bet on). The 1X2 at its best price of that last
 * capture (lámina P15, D1 del dueño), exactly as `QuickPricesBlock` reads it before kick-off; the rest in Mercados.
 */
export function HistoricPricesBlock({ ctx }: { ctx: MatchCtx }) {
  if (useNoPrices()) return null;
  const { markets, match: m } = ctx;
  const sides = { home: m.home.name, away: m.away.name };
  const quotes = markets.status === "ok" ? markets.data : [];
  const current = currentQuotes(quotes, "prematch");
  const boards = marketBoards(current, "prematch");
  const one = boards.find((b) => b.market === "1X2")?.rows[0];
  const seen = latestCapture(current, "prematch");
  // D1 del dueño (lámina P15): the 1X2 alone; the other markets stay in Mercados
  const nothing = !one;
  return (
    <Block title={t("match.historicPrices.title")} icon={<TrendingUp />}>
      {nothing ? (
        <SectionNote status={markets.status === "ok" ? "empty" : markets.status}>
          {t("match.historicPrices.none")}
        </SectionNote>
      ) : (
        <div className="space-y-3.5" data-testid="historic-prices" data-readonly="true">
          {one ? (
            <RowList title={marketName("1X2")}>
              {one.cells.map((c, i) => (
                <PriceRow
                  key={i}
                  label={tileLabel("1X2", ["Home", "Draw", "Away"][i] ?? "", null, sides)}
                  price={c}
                />
              ))}
            </RowList>
          ) : null}
          <div className="flex flex-wrap items-center justify-between gap-x-3 gap-y-1 border-t border-border/70 pt-2">
            {seen ? (
              <p className="text-caption text-subtle-foreground">
                {t("match.historicPrices.note", { when: formatDateTime(seen) })}
              </p>
            ) : (
              <span />
            )}
            <MoreButton onClick={() => ctx.goTo("markets")}>
              {t("match.prices.allMarkets")}
            </MoreButton>
          </div>
        </div>
      )}
    </Block>
  );
}

const UNPRICED = new Set(["PRICE_PENDING", "PRICE_UNAVAILABLE", "NOT_COVERED"]);

function statusTitle(p: MarketPriceStatus): string {
  return p.market_key === "OU"
    ? t("match.prices.ou25", { line: fmtLine(Number(p.line)) })
    : marketName(p.market_key);
}

/**
 * Before kick-off, for each core market without a price: why (not in yet, no bookmaker we
 * receive prices it, not covered) and, where nothing is priced at all, the model's own number
 * - its fair odds and the minimum odds that would carry the rule's margin. Never a price.
 */
export function PriceStatusNotes({ ctx }: { ctx: MatchCtx }) {
  const rows = ctx.priceStatus.filter((p) => UNPRICED.has(p.status));
  if (rows.length === 0) return null;
  const sides = { home: ctx.match.home.name, away: ctx.match.away.name };
  const evaluation = rows.some((p) => p.model_view?.evaluation_mode);
  return (
    <div className="space-y-2" data-testid="price-status">
      <h3 className="text-label text-subtle-foreground">{t("match.priceStatus.title")}</h3>
      {rows.map((p) => {
        const v = p.model_view;
        return (
          <div
            key={`${p.market_key}-${p.line}`}
            className="rounded-lg border border-border/70 bg-elevated/30 px-3 py-2"
            data-testid={`price-status-${p.market_key}`}
          >
            <div className="flex flex-wrap items-baseline justify-between gap-x-3 gap-y-0.5">
              <span className="text-xs font-medium">{statusTitle(p)}</span>
              <span className="text-caption text-subtle-foreground">
                {t(`match.priceStatus.${p.status}`)}
              </span>
            </div>
            {v ? (
              <p className="mt-1 text-caption text-muted-foreground">
                {t("match.priceStatus.model", {
                  selection: tileLabel(
                    p.market_key,
                    v.selection,
                    p.market_key === "OU" ? Number(p.line) : null,
                    sides,
                  ),
                  probability: fmtPct(v.probability, 0),
                  fair: formatOdds(v.fair_odds),
                })}{" "}
                {v.status === "MODEL_INTERESTING_NO_PRICE"
                  ? t("match.priceStatus.minOdds", { min: formatOdds(v.min_odds) })
                  : null}
              </p>
            ) : null}
          </div>
        );
      })}
      {evaluation ? (
        <p className="text-caption text-subtle-foreground">{t("match.priceStatus.notAPick")}</p>
      ) : null}
    </div>
  );
}

/** While the match is played: 1X2 and the main over/under line, in play. */
export function LiveOddsBlock({ ctx }: { ctx: MatchCtx }) {
  if (useNoPrices()) return null;
  const { match: m, center } = ctx;
  const sides = { home: m.home.name, away: m.away.name };
  const quotes = center.data?.live_odds.status === "ok" ? center.data.live_odds.data : [];
  const mk = liveMarkets(quotes);
  const at = mk.reduce<string | null>(
    (acc, x) => (x.at && (!acc || x.at > acc) ? x.at : acc),
    null,
  );

  return (
    <Block
      title={t("match.liveOdds.title")}
      icon={<Radio />}
      right={at ? <FreshnessLabel at={at} level={ageLevel(at, 3, 10)} /> : null}
    >
      <CenterSection center={center} pick={(c) => c.live_odds}>
        {() => {
          const one = mk.find((x) => x.market === "1X2")?.rows[0];
          const ouMarket = mk.find((x) => x.market === "OU");
          const ou = ouMarket ? ouMarket.rows[ouMarket.main] : undefined;
          if (!one && !ou) return <SectionNote>{t("match.liveOdds.none")}</SectionNote>;
          return (
            <div className="space-y-3.5">
              {one ? (
                <TileRow title={marketName("1X2")} cols={3}>
                  {one.cells.map((c, i) => (
                    <LiveTile
                      key={i}
                      label={tileLabel("1X2", ["Home", "Draw", "Away"][i] ?? "", null, sides)}
                      price={c}
                    />
                  ))}
                </TileRow>
              ) : null}
              {ou && ou.line !== null ? (
                <TileRow title={t("match.liveOdds.ouMain", { line: fmtLine(ou.line) })} cols={2}>
                  {ou.cells.map((c, i) => (
                    <LiveTile
                      key={i}
                      label={tileLabel("OU", i === 0 ? "Over" : "Under", ou.line, sides)}
                      price={c}
                    />
                  ))}
                </TileRow>
              ) : null}
              <div className="flex flex-wrap items-center justify-between gap-x-3 gap-y-1 border-t border-border/70 pt-2">
                <span className="text-caption text-subtle-foreground">
                  {t("match.liveOdds.note")}
                </span>
                <MoreButton onClick={() => ctx.goTo("markets")}>
                  {t("match.liveOdds.more")}
                </MoreButton>
              </div>
            </div>
          );
        }}
      </CenterSection>
    </Block>
  );
}

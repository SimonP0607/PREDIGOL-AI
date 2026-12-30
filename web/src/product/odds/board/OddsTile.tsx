/**
 * One price: the best one and the bookmaker that pays it. A tap takes it to «Mi parlay» or out of it, by the parlay's own rule
 * (oddsLeg, priceBlock); gold and with its tick, it is in, as everywhere else. A price that cannot go in is quieter, and its row says why in words.
 * No mark of value: what a price pays against the other bookmakers is told in one place, «Pagan más de lo justo» (UX-514).
 */
import { ArrowDown, ArrowUp, Check } from "lucide-react";
import { t } from "../oddsText";
import { formatOdds } from "@/lib/i18n/format";
import { cn } from "@/lib/utils";
import { oddsLeg, priceBlock } from "../data/legs";
import type { OddsSelectionPrice } from "../data/model";
import { MOTION } from "./motion";
import { priceKey, type Move } from "../data/rows";
import { priceDescription, selectionLabel, type Sides } from "../data/selections";
import { ParlayToggle } from "../ParlayPrice";
import { useParlayLeg } from "../useParlayLeg";
import type { Cell } from "./model";

/** What every price of the page shares: the bookmakers' names, the clock, and the prices that moved in the last update. */
export interface TileEnv {
  bookmakers: ReadonlyMap<number, string>;
  now: number;
  moves: ReadonlyMap<string, Move>;
  /** Grows with every update that moved something: it replays the one tint. */
  version: number;
}

export type TileLabel = "none" | "narrow" | "always";

export function OddsTile({
  cell,
  price,
  sides,
  env,
  label = "none",
  full = false,
  className,
}: {
  cell: Cell;
  price: OddsSelectionPrice | null;
  sides: Sides;
  env: TileEnv;
  /** Its selection over the price: always, only where the columns do not fit side by side, or never (the column says it). */
  label?: TileLabel;
  /** Its words with the teams' own names («Newcastle»), where there is room; «Local» otherwise. */
  full?: boolean;
  className?: string | undefined;
}) {
  const bookmaker = price ? (env.bookmakers.get(price.bookmaker_id) ?? "—") : null;
  // «Mi parlay» takes the best of all, from «Las mías» too: which of the reader's can hold the whole parlay is said there (UX-568)
  const taken = price?.of_all ?? price;
  const leg = taken
    ? oddsLeg(
        cell.info,
        cell.period,
        cell.row,
        taken,
        env.bookmakers.get(taken.bookmaker_id) ?? "—",
      )
    : null;
  const parlay = useParlayLeg(leg, null, { outlier: taken?.outlier });
  if (!price)
    return (
      <span
        className={cn(
          "flex min-h-12 items-center justify-center text-sm text-subtle-foreground",
          className,
        )}
        data-testid="odds-price"
        data-none
      >
        <span className="sr-only">{t("oddspage.noPrice")}</span>
        <span aria-hidden>—</span>
      </span>
    );
  const block = priceBlock(cell.info, cell.period, cell.row, taken ?? price, env.now);
  const mine = price.of_all !== undefined;
  const tappable = parlay !== null && (parlay.inSlip || (block === null && parlay.block === null));
  const inSlip = !!parlay?.inSlip;
  const move = env.moves.get(priceKey(cell.row, price));
  const Arrow = move === "up" ? ArrowUp : ArrowDown;
  const named = selectionLabel(cell.info, price, cell.row.line, sides, "full");
  const description = `${sides.home} – ${sides.away}. ${priceDescription(named, price, bookmaker ?? "—")}`;
  const tile = (
    <span
      className={cn(
        "relative flex min-h-12 w-full flex-col items-center justify-center rounded-control border py-1 text-center transition-colors",
        // with a phone's large letters a selection a line: its words, its price and its bookmaker side by side
        // under the narrow columns of a wide screen the longest bookmaker needs all of it
        label !== "none" && "px-0.5",
        label === "narrow" &&
          "max-[309px]:grid max-[309px]:grid-cols-[1fr_auto_1fr] max-[309px]:gap-2 max-[309px]:px-2.5",
        inSlip
          ? "border-gold bg-gold text-gold-foreground"
          : mine && tappable
            ? "border-primary/45 bg-primary-soft hover:border-primary"
            : tappable
              ? "border-border bg-elevated/50 hover:border-border-strong hover:bg-elevated"
              : "border-dashed border-border",
        // at 60 % the bookmaker's name read at 3.2:1 (UX-438)
        (cell.row.state === "stale" || price.outlier) && !inSlip && "opacity-80",
      )}
    >
      {move ? <span key={env.version} aria-hidden className={MOTION.tint} /> : null}
      {label === "none" ? null : (
        <span
          className={cn(
            "max-w-full break-words text-micro leading-[0.9375rem]",
            inSlip ? "" : "text-foreground-soft",
            label === "narrow" && "text-left min-[310px]:hidden",
          )}
        >
          {full ? named : selectionLabel(cell.info, price, cell.row.line, sides)}
        </span>
      )}
      <span className="numeric inline-flex items-center gap-0.5 text-base font-bold leading-tight">
        {formatOdds(price.best_odds)}
        {inSlip ? <Check className="h-3.5 w-3.5" strokeWidth={3} /> : null}
        {move ? (
          <Arrow
            className={cn("h-3 w-3", inSlip ? "" : "text-muted-foreground")}
            data-testid="odds-move"
            data-move={move}
          />
        ) : null}
      </span>
      <span
        className={cn(
          "max-w-full break-words text-micro leading-[0.875rem] tracking-tight [overflow-wrap:anywhere]",
          // «Marathonbet» fills a narrow column edge to edge
          label === "none" && (bookmaker?.length ?? 0) > 10 && "tracking-tighter",
          label === "narrow" && "max-[309px]:text-right",
          inSlip ? "" : mine ? "text-primary" : "text-muted-foreground",
        )}
      >
        {bookmaker}
      </span>
    </span>
  );
  return (
    <div
      className={cn("min-w-0", className)}
      data-testid="odds-price"
      data-selection={price.selection}
      data-in-slip={inSlip || undefined}
      data-block={tappable ? undefined : (block ?? "none")}
    >
      {tappable && parlay ? (
        <ParlayToggle
          state={parlay}
          srLabel={move ? `${description} ${t(`oddspage.price.moved.${move}`)}.` : description}
          className={cn("block w-full rounded-control", MOTION.press)}
        >
          <span aria-hidden>{tile}</span>
        </ParlayToggle>
      ) : (
        <>
          <span className="sr-only">{description}</span>
          <span aria-hidden>{tile}</span>
        </>
      )}
    </div>
  );
}

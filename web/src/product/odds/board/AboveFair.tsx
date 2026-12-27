/**
 * «Pagan más de lo justo» (UX-514): the prices above their fair one - what they would pay if the bookmakers kept nothing -, the furthest
 * first. One line on the page, with how many there are, and the list in a sheet with what it is and what it is not: a comparison between
 * bookmakers, never PrediGol's forecast nor a pick. It takes the place of the green edge, of «Solo con valor» and of the order by «Valor»,
 * which said «según PrediGol» of a figure that is the market's.
 */
import { useState } from "react";
import { ChevronRight, Scale } from "lucide-react";
import { t } from "../oddsText";
import { formatOdds, fmtPct } from "@/lib/i18n/format";
import { formatTime } from "@/lib/time";
import { cn } from "@/lib/utils";
import { Versus } from "@/components/football/TeamInline";
import { GlossaryLink } from "@/components/system/GlossaryTerm";
import {
  Sheet,
  SheetContent,
  SheetDescription,
  SheetHeader,
  SheetTitle,
} from "@/components/ui/sheet";
import { selectionLabel } from "@/product/shared/markets";
import { toNumber } from "@/lib/i18n/format";
import { classicMarket } from "../data/markets";
import { priceKey } from "../data/rows";
import type { AbovePrice, OddsLine } from "./model";
import { OddsTile, type TileEnv } from "./OddsTile";

/** «Gana Brighton», «Más de 2,5 goles», «Ambos marcan: Sí»: the words Mis picks keeps it with. */
function wordsOf({ line, cell, price }: AbovePrice): string {
  return selectionLabel({
    market_key: classicMarket(cell.info, cell.period) ?? cell.info.key,
    selection: price.selection,
    line: toNumber(price.line ?? cell.row.line),
    home: line.home.name,
    away: line.away.name,
  });
}

function AboveRow({
  item,
  env,
  onOpen,
}: {
  item: AbovePrice;
  env: TileEnv;
  onOpen: (line: OddsLine, market: string) => void;
}) {
  const { line, cell, price, above } = item;
  return (
    <li className="flex items-center gap-3 px-4 py-3" data-testid="odds-above-row">
      <button
        type="button"
        onClick={() => onOpen(line, cell.info.key)}
        className="group min-w-0 flex-1 space-y-0.5 rounded-md text-left focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
      >
        <span className="block text-sm font-semibold leading-snug transition-colors group-hover:text-primary">
          {wordsOf(item)}
        </span>
        <span className="block text-caption text-muted-foreground">
          <Versus home={line.home} away={line.away} />
          <span className="sr-only">, {formatTime(line.kickoff_at)}</span>
        </span>
        <span className="numeric block text-caption text-muted-foreground">
          {t("oddspage.above.figure", { fair: formatOdds(price.fair_odds), pct: fmtPct(above) })}
        </span>
        <span className="sr-only">{t("oddspage.openMatch")}</span>
      </button>
      <div className="w-24 shrink-0 space-y-1 text-center">
        <span aria-hidden className="numeric block text-caption text-muted-foreground">
          {formatTime(line.kickoff_at)}
        </span>
        <OddsTile
          cell={cell}
          price={price}
          sides={{ home: line.home.name, away: line.away.name }}
          env={env}
        />
      </div>
    </li>
  );
}

export function AboveFair({
  items,
  env,
  wide,
  onOpen,
  className,
}: {
  items: readonly AbovePrice[];
  env: TileEnv;
  wide: boolean;
  onOpen: (line: OddsLine, market: string) => void;
  className?: string;
}) {
  const [open, setOpen] = useState(false);
  if (items.length === 0) return null;
  return (
    <>
      <button
        type="button"
        onClick={() => setOpen(true)}
        aria-haspopup="dialog"
        data-testid="odds-above"
        className={cn(
          "card-surface flex min-h-12 w-full items-center gap-3 px-3 py-2 text-left text-sm font-semibold transition-colors hover:border-border-strong focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring sm:px-4",
          className,
        )}
      >
        <Scale aria-hidden className="h-4 w-4 shrink-0 text-muted-foreground" />
        <span className="min-w-0 flex-1">{t("oddspage.above.open", { count: items.length })}</span>
        <ChevronRight aria-hidden className="h-4 w-4 shrink-0 text-subtle-foreground" />
      </button>
      <Sheet open={open} onOpenChange={setOpen}>
        <SheetContent
          side={wide ? "right" : "bottom"}
          closeLabel={t("common.close")}
          data-testid="odds-above-sheet"
          className={cn(
            "flex flex-col gap-3 overflow-y-auto",
            wide
              ? "w-full px-5 py-5 sm:max-w-lg"
              : "max-h-[92dvh] px-4 pb-[calc(1.25rem+env(safe-area-inset-bottom))] pt-5",
          )}
        >
          <SheetHeader className="space-y-1 pr-10 text-left">
            <SheetTitle className="text-subheading">{t("oddspage.above.title")}</SheetTitle>
            <SheetDescription className="text-small text-muted-foreground">
              {t("oddspage.above.body")} <GlossaryLink term="fairOdds" />
            </SheetDescription>
          </SheetHeader>
          <ul className="card-surface divide-y divide-border/60 rounded-card">
            {items.map((item) => (
              <AboveRow
                key={`${item.cell.info.key}|${priceKey(item.cell.row, item.price)}`}
                item={item}
                env={env}
                onOpen={(line, market) => {
                  setOpen(false);
                  onOpen(line, market);
                }}
              />
            ))}
          </ul>
        </SheetContent>
      </Sheet>
    </>
  );
}

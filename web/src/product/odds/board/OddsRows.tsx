/**
 * A match and its prices (UX-514). The match - its two names, when it starts - is the way into all of its prices; each price goes to «Mi
 * parlay». On a phone the names take their line and the prices the next one; on a wide screen both share a row, under the names of the
 * columns. Nothing is said twice: the league is over its matches, and a price that cannot be used says why once, in words.
 */
import type { CSSProperties } from "react";
import { ChevronRight, Clock, Info } from "lucide-react";
import { t } from "../oddsText";
import { formatTime } from "@/lib/time";
import { cn } from "@/lib/utils";
import { CompetitionName, TeamName } from "@/components/football/Logos";
import { Versus } from "@/components/football/TeamInline";
import { priceKey } from "../data/rows";
import { LONG, shownPrices, type ColumnGroup } from "./columns";
import type { Cell, OddsLine } from "./model";
import { mineNote, notesOf } from "./notes";
import { OddsTile, type TileEnv } from "./OddsTile";

export interface RowsEnv extends TileEnv {
  columns: readonly ColumnGroup[];
  /** Beside each match: when it starts (by league) or its league (by hour). */
  aside: "time" | "league";
  onOpen: (line: OddsLine, market: string) => void;
  /** In «Las mías», what somebody has (`match|market`): a market that only the others price is not one without prices (UX-568). */
  elsewhere?: ReadonlySet<string>;
}

function cellsOf(line: OddsLine, columns: readonly ColumnGroup[]): Cell[] {
  return columns.flatMap((c) => line.cells[c.key] ?? []);
}

function Aside({ line, aside }: { line: OddsLine; aside: RowsEnv["aside"] }) {
  return aside === "time" ? (
    <span className="numeric whitespace-nowrap">{formatTime(line.kickoff_at)}</span>
  ) : (
    <CompetitionName competition={line.competition} />
  );
}

function Notes({ line, env }: { line: OddsLine; env: RowsEnv }) {
  const cells = cellsOf(line, env.columns);
  const own = mineNote(cells, env.bookmakers, { home: line.home.name, away: line.away.name });
  const notes = [...(own ? [own] : []), ...notesOf(cells, env.bookmakers, env.now)];
  if (notes.length === 0) return null;
  return (
    <ul className="space-y-0.5 text-caption" data-testid="odds-notes">
      {notes.map((n) => (
        <li
          key={n.text}
          data-kind={n.kind}
          className={cn(
            "flex items-start gap-1.5",
            n.kind === "late" ? "text-warning" : "text-muted-foreground",
          )}
        >
          {n.kind === "better" || n.kind === "best" ? null : n.kind === "late" ? (
            <Clock aria-hidden className="mt-[0.1875rem] h-3 w-3 shrink-0" />
          ) : (
            <Info aria-hidden className="mt-[0.1875rem] h-3 w-3 shrink-0" />
          )}
          {n.text}
        </li>
      ))}
    </ul>
  );
}

/** The prices of one market in a row: under their columns' names, or each with its own words. */
function Prices({
  line,
  group,
  env,
  wide,
}: {
  line: OddsLine;
  group: ColumnGroup;
  env: RowsEnv;
  wide: boolean;
}) {
  const cell = line.cells[group.key];
  const sides = { home: line.home.name, away: line.away.name };
  if (!cell)
    return (
      <p
        className="flex min-h-12 items-center justify-center rounded-control border border-dashed border-border px-2 text-center text-caption text-muted-foreground"
        data-testid="odds-no-market"
      >
        {t(
          env.elsewhere?.has(`${line.id}|${group.key}`)
            ? "oddspage.mine.notYours"
            : "oddspage.noMarket",
        )}
      </p>
    );
  const prices = shownPrices(cell);
  const headed = group.labels !== null;
  const style: CSSProperties = headed
    ? { gridTemplateColumns: `repeat(${group.size}, minmax(0, 1fr))` }
    : prices.length <= 4
      ? {
          gridTemplateColumns: `repeat(${prices.length === 4 ? 2 : prices.length}, minmax(0, 1fr))`,
        }
      : { gridTemplateColumns: "repeat(auto-fill, minmax(6rem, 1fr))" };
  return (
    <div
      className={cn("grid", wide ? "gap-1" : "gap-1.5 max-[309px]:!grid-cols-1")}
      style={style}
      data-testid="odds-prices"
      data-guide="odds-price"
      data-market={group.key}
    >
      {prices.map((p, i) => (
        <OddsTile
          key={p ? priceKey(cell.row, p) : i}
          cell={cell}
          price={p}
          sides={sides}
          env={env}
          label={headed ? (wide ? "none" : "narrow") : "always"}
        />
      ))}
    </div>
  );
}

function SeeAll({ line, group, env }: { line: OddsLine; group: ColumnGroup; env: RowsEnv }) {
  const total = line.cells[group.key]?.prices.length ?? 0;
  if (total <= LONG) return null;
  return (
    <button
      type="button"
      onClick={() => env.onOpen(line, group.key)}
      data-testid="odds-see-all"
      className="tap-y relative inline-flex min-h-9 items-center gap-1 text-sm font-semibold text-primary hover:underline focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
    >
      {t("oddspage.seeAll", { count: total })}
      <span className="sr-only">{`: ${line.home.name} – ${line.away.name}`}</span>
      <ChevronRight aria-hidden className="h-3.5 w-3.5" />
    </button>
  );
}

const OPEN =
  "transition-colors hover:text-primary focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-inset focus-visible:ring-ring";

/** On a phone, and wherever a market has more prices than fit in columns: the names over the prices. */
export function StackedRow({ line, env }: { line: OddsLine; env: RowsEnv }) {
  const group = env.columns[0];
  if (!group) return null;
  return (
    <li className="px-3 pb-3" data-testid="odds-row" data-fixture={line.id}>
      <button
        type="button"
        onClick={() => env.onOpen(line, group.key)}
        data-testid="odds-match"
        data-guide="odds-match"
        className={cn(
          "group flex min-h-11 w-full items-center gap-2 rounded-md py-1.5 text-left",
          OPEN,
        )}
      >
        <span className="min-w-0 flex-1 break-words text-sm font-semibold leading-snug">
          <Versus home={line.home} away={line.away} />
        </span>
        <span className="max-w-[40%] shrink-0 text-right text-caption text-muted-foreground">
          <Aside line={line} aside={env.aside} />
        </span>
        <span className="sr-only">{t("oddspage.openMatch")}</span>
        <ChevronRight
          aria-hidden
          className="h-4 w-4 shrink-0 text-subtle-foreground transition-colors group-hover:text-primary"
        />
      </button>
      <div className="space-y-1.5">
        <Prices line={line} group={group} env={env} wide={false} />
        <Notes line={line} env={env} />
        <SeeAll line={line} group={group} env={env} />
      </div>
    </li>
  );
}

/** The columns of a wide row - when it starts (by league), the match and each market's prices -; the row and its head read the same one. */
export function gridOf(columns: readonly ColumnGroup[], aside: RowsEnv["aside"]): CSSProperties {
  // one market has the room of three; three share it, each price as wide as the longest bookmaker («Marathonbet»)
  const tile = columns.length > 1 ? 4.3125 : 6;
  const markets = columns.map((c) => `${c.size * tile + (c.size - 1) * 0.25}rem`);
  return {
    gridTemplateColumns: [
      // as wide as the widest hour, «11:10 pm»: at 3 rem it ran into the names (UX-615)
      ...(aside === "time" ? ["3.375rem"] : []),
      "minmax(8rem, 1fr)",
      ...markets,
    ].join(" "),
  };
}

/** On a wide screen: the two names one over the other, with the hour before them or the league under them, and the prices in columns. */
export function WideRow({ line, env }: { line: OddsLine; env: RowsEnv }) {
  return (
    <li className="px-3 py-2" data-testid="odds-row" data-fixture={line.id}>
      <div className="grid items-center gap-x-2" style={gridOf(env.columns, env.aside)}>
        {env.aside === "time" ? (
          <span className="text-caption text-muted-foreground">
            <Aside line={line} aside="time" />
          </span>
        ) : null}
        <button
          type="button"
          onClick={() => env.onOpen(line, env.columns[0]?.key ?? "")}
          data-testid="odds-match"
          data-guide="odds-match"
          className={cn(
            "group flex min-h-11 w-full min-w-0 items-center gap-1.5 rounded-md text-left text-sm",
            OPEN,
          )}
        >
          <span className="grid min-w-0 flex-1 gap-1">
            <TeamName name={line.home.name} logo={line.home.logo_url} size={18} strong wrap />
            <TeamName name={line.away.name} logo={line.away.logo_url} size={18} strong wrap />
            {env.aside === "league" ? (
              <span className="text-caption text-muted-foreground">
                <Aside line={line} aside="league" />
              </span>
            ) : null}
          </span>
          <span className="sr-only">{t("oddspage.openMatch")}</span>
          <ChevronRight
            aria-hidden
            className="h-4 w-4 shrink-0 text-subtle-foreground transition-colors group-hover:text-primary"
          />
        </button>
        {env.columns.map((c) => (
          <Prices key={c.key} line={line} group={c} env={env} wide />
        ))}
      </div>
      <div className="mt-1 empty:hidden">
        <Notes line={line} env={env} />
      </div>
    </li>
  );
}

/**
 * Kalshi, Polymarket and Smarkets under the houses of «Comparar casas» (IA-603; UX-546), in Cuotas and in «Mercados» of a match. The same columns, a heading of
 * their own and a note: nobody keeps the book there, the fee is already off, none counts in the best price nor goes to Mi parlay, and in Colombia only a licensed
 * site should be used - said of every site, the houses above included, so that nothing here reads as if those had a licence.
 * Their names alone: no link, no mark on the one that pays more.
 */
import { useQuery } from "@tanstack/react-query";
import type { MatchExchanges } from "@/lib/api/v1/types_exchanges";
import { useUxFixSwitches } from "@/lib/auth/AuthProvider";
import { intlTag } from "@/lib/i18n";
import { formatOdds } from "@/lib/i18n/format";
import { formatDateTime, formatRelative } from "@/lib/time";
import { cn } from "@/lib/utils";
import { exchangesQuery, type ExchangeRow } from "./data/exchanges";
import { t } from "./exchangesText";

/**
 * What the exchanges pay in a match, asked by whoever draws a comparison: one answer for all its markets. Null while it is off, unknown or
 * loading, or nobody needs it (`wanted`).
 */
export function useExchanges(fixtureId: string, wanted = true): MatchExchanges | null {
  const { exchanges } = useUxFixSwitches();
  const on = exchanges && wanted;
  const q = useQuery({ ...exchangesQuery(fixtureId), enabled: on });
  return on ? (q.data?.data ?? null) : null;
}

/** The rows, as a second body of the houses' table: the same columns, so a price stands under theirs. */
export function ExchangeRows({
  rows,
  columns,
  head,
  cell,
  narrow = false,
}: {
  rows: readonly ExchangeRow[];
  /** How many columns the table has, the name's included. */
  columns: number;
  /** The classes of the name's cell and of a price's, those of the houses' rows. */
  head: string;
  cell: string;
  /** What each one is, in two lines on a phone: the name's column stays as wide as the houses'. */
  narrow?: boolean;
}) {
  if (rows.length === 0) return null;
  return (
    <tbody
      className="divide-y divide-border/50 border-t border-border-strong"
      data-testid="exchange-rows"
    >
      <tr>
        <th
          scope="rowgroup"
          colSpan={columns}
          className={cn(
            head,
            "max-w-none pb-1 pt-3 text-caption font-medium text-muted-foreground",
          )}
        >
          {t("exchanges.heading")}
        </th>
      </tr>
      {rows.map((r) => (
        <tr key={r.key} data-testid="exchange-row" data-exchange={r.key}>
          <th scope="row" className={head}>
            {r.name}
            <span
              className={cn(
                "block text-micro font-normal leading-tight text-subtle-foreground",
                narrow && "max-w-[5.5rem] whitespace-normal sm:max-w-none",
              )}
            >
              {t(`exchanges.kind.${r.kind}`)}
            </span>
          </th>
          {r.cells.map((odds, i) => (
            <td key={i} className={cn(cell, "numeric")}>
              {odds === null ? <span className="text-subtle-foreground">—</span> : formatOdds(odds)}
            </td>
          ))}
          {r.cells.length + 1 < columns ? <td colSpan={columns - r.cells.length - 1} /> : null}
        </tr>
      ))}
    </tbody>
  );
}

/** What a reader has to know of those rows, and how old the oldest of them is. */
export function ExchangeNote({ rows }: { rows: readonly ExchangeRow[] }) {
  const first = [...rows].sort((a, b) => a.readAt.localeCompare(b.readAt))[0];
  if (!first) return null;
  const sites = new Intl.ListFormat(intlTag(), { type: "conjunction" }).format(
    rows.map((r) => r.name),
  );
  return (
    <p className="text-caption text-muted-foreground" data-testid="exchange-note">
      {t("exchanges.note", { sites })} {t("exchanges.license")}{" "}
      <span title={formatDateTime(first.readAt)}>
        {t(rows.some((r) => r.stale) ? "exchanges.stale" : "exchanges.read", {
          ago: formatRelative(first.readAt),
        })}
      </span>
    </p>
  );
}

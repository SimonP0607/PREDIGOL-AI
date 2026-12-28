/**
 * What the same line pays where people bet with each other (IA-603; UX-546): Kalshi, Polymarket and Smarkets, under the houses of «Comparar casas» and apart from
 * them. Pure, but for the question to the API, asked from the chunk that draws it (UX-178). A market, its period and its line are named as in the book of prices,
 * so a row stands under the houses' of that same line; an exchange that has nothing of it is not there. Nothing here counts in a best price.
 */
import { getJson } from "@/lib/api/v1/client";
import type { Envelope } from "@/lib/api/v1/types";
import type { ExchangeKey, ExchangeSeen, MatchExchanges } from "@/lib/api/v1/types_exchanges";
import { sameLine } from "./rows";

const MINUTE = 60_000;

/** GET /matches/{id}/exchanges: a reading is of the whole match, so one answer serves every market of its page. */
export const exchangesQuery = (id: string) => ({
  queryKey: ["v1", "match-exchanges", id],
  queryFn: () => getJson<Envelope<MatchExchanges>>(`/matches/${id}/exchanges`),
  staleTime: MINUTE,
  retry: false,
});

export interface ExchangeRow {
  key: ExchangeKey;
  name: string;
  kind: ExchangeSeen["kind"];
  /** What each column pays there after the exchange's fee; null where it has none. */
  cells: (string | null)[];
  readAt: string;
  stale: boolean;
}

/** The exchanges that price this line, in the API's order, each with its prices under the houses' columns. */
export function exchangeRows(
  data: MatchExchanges | null | undefined,
  at: { market: string; period: string; line: string | number | null },
  columns: readonly { selection: string; player?: string | null }[],
): ExchangeRow[] {
  const line = data?.markets
    .find((m) => m.key === at.market && m.period === at.period)
    ?.lines.find((l) => sameLine(l.line, at.line));
  if (!data || !line) return [];
  const places = columns.map((c) =>
    line.selections.findIndex(
      (s) => s.selection === c.selection && (s.player ?? "") === (c.player ?? ""),
    ),
  );
  return line.exchanges.flatMap((e) => {
    const seen = data.exchanges.find((x) => x.key === e.exchange);
    const cells = places.map((i) => (i < 0 ? null : (e.odds[i] ?? null)));
    if (!seen || cells.every((c) => c === null)) return [];
    const { key, name, kind, read_at, state } = seen;
    return [{ key, name, kind, cells, readAt: read_at, stale: state === "stale" }];
  });
}

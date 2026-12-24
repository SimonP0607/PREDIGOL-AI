/**
 * «Todas las selecciones que cumplen la regla» as lámina K01 draws it: one compact table - the selection with its match and
 * hour, the price (a tap puts it in Mi parlay, as on every price) and the expected value in green. The day's picks above keep
 * their cards; here the reader scans the rest of the window. Nothing of a pick is lost: a row opens in place to its whole
 * card - its state, its why, «Explícame», the bookmark - and closes again.
 */
import { Fragment, useState, type ReactNode } from "react";
import { ChevronDown } from "lucide-react";
import { fmtSignedPct } from "@/lib/i18n/format";
import { formatTime } from "@/lib/time";
import { cn } from "@/lib/utils";
import { t } from "@/lib/i18n";
import type { PickCard as PickCardData } from "@/lib/api/v1/types_product";
import { SelectablePrice } from "@/product/odds/SelectablePrice";
import { pickableOfCard } from "@/product/records/pickable";
import { PickCard } from "@/product/shared/PickCard";
import { selectionLabel } from "@/product/shared/markets";
import { t as ts } from "./selectionsText";

export function SelectionsTable({
  picks,
  shadow = false,
  why,
}: {
  picks: readonly PickCardData[];
  shadow?: boolean;
  /** «Sigues a Nacional»: why the reader is shown it, under the match (and on its card). */
  why?: ((p: PickCardData) => ReactNode) | undefined;
}) {
  const [open, setOpen] = useState<ReadonlySet<number>>(() => new Set());
  const flip = (id: number) =>
    setOpen((now) => {
      const next = new Set(now);
      if (next.has(id)) next.delete(id);
      else next.add(id);
      return next;
    });
  return (
    <div className="card-surface overflow-hidden rounded-feature" data-testid="selections-table">
      {/* fixed columns: the price and the value keep their width and the selection takes the rest (390 px: nothing cut) */}
      <table className="w-full table-fixed text-sm">
        <colgroup>
          <col />
          <col className="w-[4.75rem]" />
          <col className="w-[4.5rem] sm:w-24" />
        </colgroup>
        <thead>
          <tr className="text-left text-label text-subtle-foreground">
            <th scope="col" className="py-2.5 pl-4 pr-2 font-medium">
              {ts("selections.selection")}
            </th>
            <th scope="col" className="px-2 py-2.5 text-right font-medium">
              {ts("selections.odds")}
            </th>
            <th scope="col" className="py-2.5 pl-2 pr-4 text-right font-medium">
              {ts("selections.ev")}
            </th>
          </tr>
        </thead>
        <tbody>
          {picks.map((p) => {
            const label = selectionLabel({
              market_key: p.market_key,
              selection: p.selection,
              line: p.line,
              home: p.home.name,
              away: p.away.name,
            });
            const expanded = open.has(p.pick_id);
            const reason = why?.(p) ?? null;
            // a price flagged as a data problem says nothing of its value (IA-279), as on every pick card
            const ev = p.plausibility === "anomalia_datos" ? null : p.ev;
            return (
              <Fragment key={p.pick_id}>
                <tr
                  className="border-t border-border/70"
                  data-testid="selections-row"
                  data-pick={p.pick_id}
                >
                  <th scope="row" className="py-2.5 pl-4 pr-2 text-left font-normal">
                    <button
                      type="button"
                      onClick={() => flip(p.pick_id)}
                      aria-expanded={expanded}
                      aria-controls={`selection-${p.pick_id}`}
                      aria-label={ts(expanded ? "selections.less" : "selections.more", {
                        selection: label,
                      })}
                      data-testid="selections-toggle"
                      className="tap-y group relative flex w-full min-w-0 items-start gap-2 text-left focus-visible:outline-none focus-visible:ring-1 focus-visible:ring-ring"
                    >
                      <span className="min-w-0 flex-1">
                        <span className="block font-semibold group-hover:text-primary">
                          {label}
                        </span>
                        <span className="block break-words text-caption text-muted-foreground">
                          {p.home.name} – {p.away.name} · {formatTime(p.kickoff_at)}
                        </span>
                      </span>
                      <ChevronDown
                        aria-hidden
                        className={cn(
                          "mt-0.5 h-4 w-4 shrink-0 text-subtle-foreground transition-transform",
                          expanded && "rotate-180",
                        )}
                      />
                    </button>
                    {reason ? <div className="mt-1 flex min-w-0">{reason}</div> : null}
                  </th>
                  <td className="px-2 py-2.5 text-right align-middle">
                    <span className="inline-flex justify-end">
                      <SelectablePrice sel={pickableOfCard(p)} best={false} size="sm" />
                    </span>
                  </td>
                  <td
                    className={cn(
                      "numeric py-2.5 pl-2 pr-4 text-right font-semibold",
                      ev !== null && Number(ev) > 0 ? "text-positive" : "text-muted-foreground",
                    )}
                  >
                    {ev !== null ? fmtSignedPct(ev) : "—"}
                  </td>
                </tr>
                {expanded ? (
                  <tr id={`selection-${p.pick_id}`} data-testid="selections-detail">
                    <td colSpan={3} className="px-3 pb-3">
                      <PickCard pick={p} compact shadow={shadow} choosable />
                    </td>
                  </tr>
                ) : null}
              </Fragment>
            );
          })}
        </tbody>
      </table>
      <p className="border-t border-border/70 px-4 py-2.5 text-caption text-muted-foreground">
        {t("odds.parlay.help")}
      </p>
    </div>
  );
}

/**
 * «Más picks con valor» as lámina K01 draws its list: one compact table - the pick with its match and when it is played, the price (a
 * tap puts it in Mi parlay, as on every price) and its value in green, with what «valor» is one tap away. The day's picks above keep
 * their cards; here the reader scans the rest. Nothing of a pick is lost: a row opens in place to what it does not say - its state, its
 * why, the bookmark (`PickDetails`) - and closes again.
 */
import { Fragment, useState, type ReactNode } from "react";
import { ChevronDown } from "lucide-react";
import { TeamLogo } from "@/components/football/Logos";
import { GlossaryTerm } from "@/components/system/GlossaryTerm";
import { fmtPct, fmtSignedPct } from "@/lib/i18n/format";
import { formatKickoff } from "@/lib/time";
import { cn } from "@/lib/utils";
import { t } from "@/lib/i18n";
import type { PickCard as PickCardData } from "@/lib/api/v1/types_product";
import { isIdeaPick } from "@/product/ideas/ideaId";
import { SelectablePrice } from "@/product/odds/SelectablePrice";
import { pickableOfCard } from "@/product/records/pickable";
import { selectionAlone } from "@/product/shared/markets";
import { PickDetails } from "./PickDetails";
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
  // a pick of its match's reading (UX-581) has one number, its probability: what it pays over its worth does not order them
  const reading = picks.length > 0 && picks.every((p) => isIdeaPick(p.pick_id));
  const flip = (id: number) =>
    setOpen((now) => {
      const next = new Set(now);
      if (next.has(id)) next.delete(id);
      else next.add(id);
      return next;
    });
  return (
    <div className="card-surface overflow-hidden rounded-feature" data-testid="selections-table">
      {/* fixed columns: the price and the value keep their width and the pick takes the rest (277 px: no name in two) */}
      <table className="w-full table-fixed text-sm">
        <colgroup>
          <col />
          <col className="w-[4.75rem] max-[339px]:w-[4.25rem]" />
          <col className="w-[4.5rem] max-[339px]:w-[3.875rem] sm:w-24" />
        </colgroup>
        <thead>
          <tr className="text-left text-label text-subtle-foreground">
            <th scope="col" className="h-11 pl-4 pr-2 font-medium max-[339px]:pl-3">
              {ts("selections.selection")}
            </th>
            <th scope="col" className="h-11 px-2 text-right font-medium">
              {ts("selections.odds")}
            </th>
            <th
              scope="col"
              className="h-11 pl-2 pr-4 text-right font-medium max-[339px]:pl-0 max-[339px]:pr-3"
            >
              {reading ? (
                ts("selections.probability")
              ) : (
                <GlossaryTerm term="expectedValue">{ts("selections.ev")}</GlossaryTerm>
              )}
            </th>
          </tr>
        </thead>
        <tbody>
          {picks.map((p) => {
            const label = selectionAlone({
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
                  <th
                    scope="row"
                    className="py-2.5 pl-4 pr-2 text-left font-normal max-[339px]:pl-3 max-[339px]:pr-1"
                  >
                    {/* its name is what it says; whether it is open, `aria-expanded` */}
                    <button
                      type="button"
                      onClick={() => flip(p.pick_id)}
                      aria-expanded={expanded}
                      aria-controls={`selection-${p.pick_id}`}
                      data-testid="selections-toggle"
                      className="tap-y group relative block w-full min-w-0 text-left focus-visible:outline-none focus-visible:ring-1 focus-visible:ring-ring"
                    >
                      <span className="flex items-start gap-2 max-[339px]:gap-1">
                        <span className="min-w-0 flex-1 font-semibold group-hover:text-primary">
                          {label}
                        </span>
                        <ChevronDown
                          aria-hidden
                          className={cn(
                            "mt-0.5 h-4 w-4 shrink-0 text-subtle-foreground transition-transform",
                            expanded && "rotate-180",
                          )}
                        />
                      </span>
                      {/* its day too: the list goes up to a week (UX-510) */}
                      <span className="mt-0.5 flex items-start gap-1.5 text-caption text-muted-foreground">
                        <span
                          aria-hidden
                          className="mt-px flex shrink-0 items-center gap-0.5 max-[359px]:hidden"
                        >
                          <TeamLogo src={p.home.logo_url} name={p.home.name} size={14} />
                          <TeamLogo src={p.away.logo_url} name={p.away.name} size={14} />
                        </span>
                        <span className="min-w-0 break-words">
                          {p.home.name} – {p.away.name}
                          <span className="block sm:inline">
                            <span className="hidden sm:inline"> · </span>
                            {formatKickoff(p.kickoff_at)}
                          </span>
                        </span>
                      </span>
                    </button>
                    {reason ? <div className="mt-1 flex min-w-0">{reason}</div> : null}
                  </th>
                  <td className="px-2 py-2.5 text-right align-middle max-[339px]:px-1">
                    <span className="inline-flex justify-end">
                      <SelectablePrice sel={pickableOfCard(p)} best={false} size="sm" />
                    </span>
                  </td>
                  <td
                    className={cn(
                      "numeric py-2.5 pl-2 pr-4 text-right font-semibold max-[339px]:pl-1 max-[339px]:pr-3",
                      reading
                        ? "text-foreground"
                        : ev !== null && Number(ev) > 0
                          ? "text-positive"
                          : "text-muted-foreground",
                    )}
                  >
                    {reading ? fmtPct(p.p_model, 0) : ev !== null ? fmtSignedPct(ev, 0) : "—"}
                  </td>
                </tr>
                {expanded ? (
                  <tr id={`selection-${p.pick_id}`} data-testid="selections-detail">
                    <td colSpan={3} className="px-3 pb-3">
                      <PickDetails pick={p} label={label} shadow={shadow} />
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

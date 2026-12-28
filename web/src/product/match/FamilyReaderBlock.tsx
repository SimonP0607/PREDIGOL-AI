/**
 * «Córners, tarjetas y tiempos» inside «Pronóstico PrediGol», under the three markets (IA-479, FBI_FAMILY_READERS; contract of
 * 16-dic, section 6; lámina P17, approved by the owner on 18-dic-2026; UX-334). Folded at every width - it holds some twenty-five
 * numbers and opening by itself would shift the page -, with how many lines it holds on its head. Inside, three groups; a market of
 * over and under as a table, one row per line («Más de» and «Menos de»), the likelier in bold; who takes more corners and the half
 * with more goals in one line. Each line says how it is calibrated («Corregida», «Comprobada»); the two sentences are told once, at
 * the foot. Drawn only when the API sends a reader the section: off while FBI_FAMILY_READERS is.
 */
import { ChevronDown } from "lucide-react";
import type { FamilyMarket, ForecastOutcome } from "@/lib/api/v1/types_forecast";
import { hasKey, intlTag } from "@/lib/i18n";
import { fmtLine, toNumber } from "@/lib/i18n/format";
import { marketText, pickText } from "@/live/familiesText";
import { cn } from "@/lib/utils";
import { familyPercent } from "./forecast";
import {
  basesIn,
  lineCount,
  sideOf,
  type ReaderGroup,
  type ReaderLine,
  type ReaderMarket,
} from "./familyReaderModel";
import { t } from "./familyReaderText";
import type { Sides } from "./intelligence";

function marketTitle(market: FamilyMarket, sides: Sides): string {
  const side = sideOf(market);
  const team = side === "home" ? sides.home : side === "away" ? sides.away : "";
  const key = `familyreader.market.${market.market}`;
  // a market the API adds later is named as the console names it, never by its key
  return hasKey(key) ? t(key, { team }) : marketText(market.market);
}

function BasisTag({ basis }: { basis: ReaderLine["basis"] }) {
  if (!basis) return null;
  return (
    <span
      className="rounded-full border border-border px-1.5 py-px text-caption font-normal text-muted-foreground"
      data-testid="family-basis"
      data-basis={basis}
    >
      {t(`familyreader.basis.${basis}`)}
    </span>
  );
}

function probability(o: ForecastOutcome | undefined): number {
  return toNumber(o?.probability) ?? 0;
}

function OverUnder({ m, title }: { m: ReaderMarket; title: string }) {
  return (
    <div className="space-y-1" data-testid="family-reader-market" data-market={m.market.market}>
      <p className="text-sm font-semibold">{title}</p>
      <table className="w-full text-xs">
        <caption className="sr-only">{title}</caption>
        <thead>
          <tr className="text-caption text-subtle-foreground">
            <th scope="col" className="pb-1 text-left font-medium">
              {t("familyreader.line")}
            </th>
            <th scope="col" className="w-20 pb-1 text-right font-medium">
              {t("familyreader.over")}
            </th>
            <th scope="col" className="w-20 pb-1 text-right font-medium">
              {t("familyreader.under")}
            </th>
          </tr>
        </thead>
        <tbody className="divide-y divide-border/40">
          {m.lines.map((l) => {
            const over = l.line.outcomes.find((o) => o.selection.trim().toLowerCase() === "over");
            const under = l.line.outcomes.find((o) => o.selection.trim().toLowerCase() === "under");
            const overLikely = probability(over) >= probability(under);
            return (
              <tr key={l.line.line} data-testid="family-reader-line" data-line={l.line.line}>
                <th scope="row" className="py-1.5 text-left font-normal">
                  <span className="inline-flex flex-wrap items-center gap-2">
                    <span className="numeric font-semibold">{fmtLine(l.value)}</span>
                    <BasisTag basis={l.basis} />
                  </span>
                </th>
                <td
                  className={cn(
                    "numeric py-1.5 text-right",
                    overLikely ? "font-semibold text-foreground" : "text-muted-foreground",
                  )}
                >
                  {familyPercent(over?.probability)}
                </td>
                <td
                  className={cn(
                    "numeric py-1.5 text-right",
                    !overLikely ? "font-semibold text-foreground" : "text-muted-foreground",
                  )}
                >
                  {familyPercent(under?.probability)}
                </td>
              </tr>
            );
          })}
        </tbody>
      </table>
    </div>
  );
}

function Outcomes({ m, title, sides }: { m: ReaderMarket; title: string; sides: Sides }) {
  return (
    <div
      className="space-y-1 border-t border-border/60 pt-2"
      data-testid="family-reader-market"
      data-market={m.market.market}
    >
      {m.lines.map((l) => {
        const best = Math.max(...l.line.outcomes.map(probability));
        return (
          <div key={l.line.line} className="space-y-1" data-testid="family-reader-line">
            <p className="flex flex-wrap items-center justify-between gap-2">
              <span className="text-sm font-semibold">{title}</span>
              <BasisTag basis={l.basis} />
            </p>
            <p className="text-sm">
              {l.line.outcomes.map((o, i) => (
                <span key={o.selection}>
                  {i > 0 ? <span className="text-subtle-foreground"> · </span> : null}
                  <span
                    className={cn(
                      "numeric",
                      probability(o) === best
                        ? "font-semibold text-foreground"
                        : "text-muted-foreground",
                    )}
                  >
                    {pickText(m.market.market, o.selection, l.value || null, sides)}{" "}
                    {familyPercent(o.probability)}
                  </span>
                </span>
              ))}
            </p>
          </div>
        );
      })}
    </div>
  );
}

/** «Córners, tarjetas y tiempos», or what there is of them: a league without match figures only has its halves (UX-557). */
function blockTitle(groups: readonly ReaderGroup[]): string {
  const [only] = groups;
  if (groups.length === 1 && only) return t(`familyreader.group.${only.key}`);
  const parts = groups.map((g) => t(`familyreader.part.${g.key}`));
  const said = new Intl.ListFormat(intlTag(), { type: "conjunction" }).format(parts);
  return said.charAt(0).toUpperCase() + said.slice(1);
}

/** The block, from the groups a reader may see (`readerGroups`); nothing when there are none. */
export function FamilyReaderBlock({ groups, sides }: { groups: ReaderGroup[]; sides: Sides }) {
  if (groups.length === 0) return null;
  const bases = basesIn(groups);
  return (
    <details
      className="group rounded-lg border border-border bg-elevated/40 px-3"
      data-testid="forecast-families-reader"
    >
      <summary className="flex min-h-12 cursor-pointer list-none items-center justify-between gap-3 py-2 focus-visible:outline-none focus-visible:ring-1 focus-visible:ring-ring [&::-webkit-details-marker]:hidden">
        <span className="min-w-0">
          <span className="block text-sm font-semibold">{blockTitle(groups)}</span>
          <span className="block text-caption text-muted-foreground">
            {t("familyreader.count", { count: lineCount(groups) })}
          </span>
        </span>
        <ChevronDown
          aria-hidden
          className="h-4 w-4 shrink-0 text-subtle-foreground transition-transform group-open:rotate-180"
        />
      </summary>
      <div className="space-y-4 pb-3">
        {groups.map((g) => (
          <section
            key={g.key}
            className="space-y-3"
            data-testid="family-reader-group"
            data-group={g.key}
          >
            <h3 className="text-caption font-semibold uppercase tracking-[0.08em] text-subtle-foreground">
              {t(`familyreader.group.${g.key}`)}
            </h3>
            {g.markets.map((m) =>
              m.kind === "ou" ? (
                <OverUnder key={m.market.market} m={m} title={marketTitle(m.market, sides)} />
              ) : (
                <Outcomes
                  key={m.market.market}
                  m={m}
                  title={marketTitle(m.market, sides)}
                  sides={sides}
                />
              ),
            )}
          </section>
        ))}
        <div className="space-y-1 border-t border-border/60 pt-2" data-testid="family-reader-foot">
          {bases.map((b) => (
            <p key={b} className="text-caption text-muted-foreground">
              {t(`familyreader.legend.${b}`)}
            </p>
          ))}
        </div>
      </div>
    </details>
  );
}

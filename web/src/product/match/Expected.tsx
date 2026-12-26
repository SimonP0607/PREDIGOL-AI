/**
 * What happened against what was expected (UX-505, the owner's review of 25-dic): one line for each of the three questions of the
 * forecast - who won, how many goals, whether both scored - with the chance PrediGol gave to what happened and the one the bookmakers
 * gave, side by side. It was two blocks, three screens of a phone, and one repeated the other.
 *
 * Nothing is rewritten after the match and nothing is computed: PrediGol's figure is the forecast's as it was published, the
 * bookmakers' is their closing one without their margin (plan F7). A market whose line the total fell on says no selection, so it is
 * left out; so is the bookmakers' column for who sees no prices.
 */
import { useQuery } from "@tanstack/react-query";
import { CircleCheck, Scale } from "lucide-react";
import { live } from "@/lib/api/v1/queries";
import { useNoPrices, usePreviewParam } from "@/lib/auth/AuthProvider";
import type { ForecastMarket } from "@/lib/api/v1/types_forecast";
import type { AfterMatch } from "@/lib/api/v1/types_knowledge";
import { t } from "@/lib/i18n";
import { fmtLine, fmtPct, toNumber } from "@/lib/i18n/format";
import { ErrorState, LoadingBlock } from "@/product/shared/States";
import { whole } from "@/product/shared/whole";
import type { MatchCtx } from "./context";
import { marketReads } from "./knowledge";
import { FORECAST_MARKETS, resultSelectionFor, type Goals, type Sides } from "./postmatch";
import { Block, SectionNote } from "./ui";

export interface ExpectedRow {
  market: string;
  /** What happened, in the past: «Ganó Arsenal», «Más de 2,5 goles», «Marcaron los dos». */
  did: string;
  /** What PrediGol gave it, and what the bookmakers gave it; null when one of them said nothing of it. */
  model: number | null;
  houses: number | null;
  /** PrediGol saw it as the likeliest; null without a forecast of the market. */
  hit: boolean | null;
  /** What PrediGol saw likelier instead, with its chance. */
  instead: string | null;
  /** PrediGol's figure of this market was not checked against results yet: «≈». */
  preliminary: boolean;
}

export function expectedRows(
  score: Goals,
  sides: Sides,
  markets: readonly ForecastMarket[],
  after: AfterMatch | null,
): ExpectedRow[] {
  const reads = after ? marketReads(after) : [];
  return FORECAST_MARKETS.flatMap(([market, line]) => {
    const actual = resultSelectionFor({ market, line }, score);
    if (actual === null) return [];
    const m = markets.find((x) => x.market === market && toNumber(x.line) === toNumber(line));
    const read = reads.find(
      (r) => r.market === market && (market !== "OU" || r.line === toNumber(line)),
    );
    const model = toNumber(m?.outcomes.find((o) => o.selection === actual)?.probability ?? null);
    const houses = read?.rows.find((r) => r.selection === actual)?.close ?? null;
    if (model === null && houses === null) return [];
    const likely = m?.outcomes.find((o) => o.likely) ?? null;
    const hit = likely ? likely.selection === actual : null;
    return [
      {
        market,
        did: t(`match.expected.did.${market}.${actual}`, { ...sides, line: fmtLine(line) }),
        model,
        houses,
        hit,
        preliminary: model !== null && m?.calibration === "UNCALIBRATED",
        instead:
          likely && hit === false
            ? t(`match.expected.instead.${market}.${likely.selection}`, {
                ...sides,
                line: fmtLine(line),
                pct: fmtPct(likely.probability, 0),
              })
            : null,
      },
    ];
  });
}

export function ExpectedTable({ rows, houses }: { rows: ExpectedRow[]; houses: boolean }) {
  const cell = (v: number | null) => (v === null ? "—" : fmtPct(v, 0));
  return (
    <div className="space-y-2">
      <table className="w-full table-fixed text-sm" data-testid="expected-table">
        <caption className="sr-only">{t("match.expected.title")}</caption>
        <thead>
          <tr className="text-caption text-subtle-foreground">
            <th scope="col" className="pb-1 text-left font-medium">
              {t("match.expected.happened")}
            </th>
            <th scope="col" className="w-20 pb-1 text-right font-medium max-[339px]:w-16">
              PrediGol
            </th>
            {houses ? (
              <th scope="col" className="w-20 pb-1 text-right font-medium max-[339px]:w-14">
                {t("match.expected.houses")}
              </th>
            ) : null}
          </tr>
        </thead>
        <tbody className="divide-y divide-border/60 border-t border-border/60">
          {rows.map((r) => (
            <tr
              key={r.market}
              data-testid="expected-row"
              data-market={r.market}
              data-hit={r.hit === null ? "none" : r.hit ? "true" : "false"}
            >
              <th scope="row" className="py-2.5 pr-2 text-left font-normal">
                <span className="flex items-start gap-1.5">
                  {r.hit ? (
                    <CircleCheck
                      aria-hidden
                      className="mt-0.5 h-4 w-4 shrink-0 text-positive max-[299px]:hidden"
                    />
                  ) : null}
                  <span className="min-w-0 break-words font-semibold leading-snug">
                    {r.did}
                    {r.hit ? <span className="sr-only"> · {t("match.expected.hit")}</span> : null}
                  </span>
                </span>
                {r.instead ? (
                  <span className="mt-0.5 block text-caption leading-snug text-muted-foreground">
                    {whole(r.instead)}
                  </span>
                ) : null}
              </th>
              <td className="numeric py-2.5 text-right align-top font-semibold">
                {r.preliminary ? "≈ " : ""}
                {cell(r.model)}
              </td>
              {houses ? (
                <td className="numeric py-2.5 text-right align-top text-muted-foreground">
                  {cell(r.houses)}
                </td>
              ) : null}
            </tr>
          ))}
        </tbody>
      </table>
      <p className="text-caption leading-snug text-subtle-foreground">
        {t(houses ? "match.expected.note" : "match.expected.noteFootball")}
        {rows.some((r) => r.preliminary) ? ` ${t("match.expected.preliminary")}` : ""}
      </p>
    </div>
  );
}

export function ExpectedBlock({ ctx }: { ctx: MatchCtx }) {
  const preview = usePreviewParam();
  const noPrices = useNoPrices();
  const q = useQuery(live.matchForecast(ctx.fixtureId, preview));
  const k = useQuery(live.matchKnowledge(ctx.fixtureId, preview));
  const sides: Sides = { home: ctx.match.home.name, away: ctx.match.away.name };
  // the owner has not let readers see the forecast (FBI_FORECAST_USERS=0): nothing to set against the result
  const forecast = q.data?.status === "ok" ? (q.data.data?.forecast ?? null) : null;
  if (q.isSuccess && !forecast) return null;
  const after = k.data?.status === "ok" ? (k.data.data?.knowledge ?? null) : null;
  const rows =
    ctx.score && forecast
      ? expectedRows(
          ctx.score,
          sides,
          forecast.status === "ok" ? forecast.data : [],
          !noPrices && after?.status === "ok" ? after.data : null,
        )
      : [];
  return (
    <Block title={t("match.expected.title")} icon={<Scale />}>
      {!ctx.score ? (
        <SectionNote>{t("match.postmatch.pending")}</SectionNote>
      ) : q.isPending ? (
        <LoadingBlock className="h-40" />
      ) : q.isError ? (
        <ErrorState error={q.error} onRetry={() => void q.refetch()} className="py-4" />
      ) : rows.length ? (
        <ExpectedTable rows={rows} houses={rows.some((r) => r.houses !== null)} />
      ) : (
        <SectionNote>{t("match.postmatch.none")}</SectionNote>
      )}
    </Block>
  );
}

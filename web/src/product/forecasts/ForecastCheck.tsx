/**
 * «¿Se cumplen?» beside the forecasts of the day (UX-617): for each range of what PrediGol said, a bar to it and a mark where it landed, both
 * in figures, and the way to the whole record. The ranges are the ones a likeliest outcome can be in: of three, one is always a third or
 * more. «Cómo le va a PrediGol» has them all, with their cases.
 */
import { useId } from "react";
import { t } from "@/lib/i18n";
import type { Transparency } from "@/lib/api/v1/types_transparency";
import { SaidBar } from "@/product/transparency/Said";
import { TransparencyLink } from "@/product/transparency/TransparencyLink";
import { intText, pctText } from "@/product/transparency/model";
import { winnerBins } from "./model";

export function ForecastCheck({ data }: { data: Transparency }) {
  const id = useId();
  const bins = winnerBins(data).filter((b) => Number(b.low) >= 0.3);
  const said = data.forecasts.find((f) => f.market === "1X2");
  if (!said || bins.length === 0) return null;
  const cell = "numeric whitespace-nowrap py-1 text-sm font-semibold";
  const head = "pb-1 text-caption font-normal text-muted-foreground";
  return (
    <section
      data-testid="forecast-check"
      aria-labelledby={id}
      className="card-surface min-w-0 p-4 sm:p-5"
    >
      <div className="flex items-baseline justify-between gap-3">
        <h2 id={id} className="text-title">
          {t("picks.forecasts.check.title")}
        </h2>
        <span className="text-caption text-muted-foreground">
          {t("picks.forecasts.check.days", { count: data.calibration_days })}
        </span>
      </div>
      <table className="mt-3 w-full">
        <thead>
          <tr>
            <th scope="col" className={`${head} pr-3 text-left`}>
              {t("transparency.said.said")}
            </th>
            <td aria-hidden className="w-full" />
            <th scope="col" className={`${head} pl-3 text-right`}>
              {t("transparency.said.happened")}
            </th>
          </tr>
        </thead>
        <tbody>
          {bins.map((b) => (
            <tr key={b.low}>
              <th scope="row" className={`${cell} pr-3 text-left`}>
                {pctText(b.predicted)}
              </th>
              <td aria-hidden className="w-full">
                <SaidBar bin={b} />
              </td>
              <td className={`${cell} pl-3 text-right`}>{pctText(b.observed)}</td>
            </tr>
          ))}
        </tbody>
      </table>
      <p className="mt-2 text-caption text-muted-foreground">
        {t("picks.forecasts.check.note", { n: intText(said.calibrated) })}
      </p>
      <TransparencyLink />
    </section>
  );
}

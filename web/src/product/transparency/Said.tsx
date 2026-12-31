/**
 * «¿Se cumplen nuestros porcentajes?» (UX-516): the page's one answer that never waits for a pick. For each range of what PrediGol
 * said before kick-off, a bar to what it said, a mark where it landed, both figures in words and the cases behind them; and, above
 * the table, one of its rows as a sentence. On a phone one forecast at a time; `columns` puts them side by side from a tablet on.
 * Every figure is the server's (it only gives a range with enough cases): nothing is computed here.
 */
import { useState } from "react";
import { Gauge } from "lucide-react";
import { ChipChoice } from "@/components/ui/ChipChoice";
import { t } from "@/lib/i18n";
import { toNumber } from "@/lib/i18n/format";
import { cn } from "@/lib/utils";
import type { CalibrationBin, Transparency } from "@/lib/api/v1/types_transparency";
import { checkedOf, intText, leadBin, pctText, percentOf, type Checked } from "./model";
import { Block, Note } from "./parts";

function share(v: string | number): string {
  return `${Math.max(0, Math.min(1, toNumber(v) ?? 0)) * 100}%`;
}

/** The bar of a range: to what PrediGol said, with a mark at what happened. The figures beside it say the same in words. */
export function SaidBar({ bin }: { bin: CalibrationBin }) {
  return (
    <div className="relative h-1.5 rounded-full bg-elevated">
      <span
        className="absolute inset-y-0 left-0 rounded-full bg-primary/45"
        style={{ width: share(bin.predicted) }}
      />
      <span
        className="absolute -top-1 h-3.5 w-[3px] -translate-x-1/2 rounded-full bg-foreground ring-2 ring-card"
        style={{ left: share(bin.observed) }}
      />
    </div>
  );
}

function SaidTable({ checked }: { checked: Checked }) {
  const figure = "numeric whitespace-nowrap py-1.5";
  const head = "pb-1 text-caption font-medium text-subtle-foreground";
  return (
    <table className="w-full text-sm" data-testid={`said-bins-${checked.key}`}>
      <caption className="sr-only">{t(`transparency.said.names.${checked.key}`)}</caption>
      <thead>
        <tr>
          <th scope="col" className={cn(head, "pr-3 text-left")}>
            {t("transparency.said.said")}
          </th>
          <td aria-hidden className="w-full" />
          <th scope="col" className={cn(head, "pl-3 text-right")}>
            {t("transparency.said.happened")}
          </th>
          <th scope="col" className={cn(head, "pl-3 text-right")}>
            {t("transparency.said.cases")}
          </th>
        </tr>
      </thead>
      <tbody>
        {checked.bins.map((b) => (
          <tr key={b.low}>
            <th scope="row" className={cn(figure, "pr-3 text-left font-semibold")}>
              {pctText(b.predicted)}
            </th>
            <td aria-hidden className="w-full">
              <SaidBar bin={b} />
            </td>
            <td className={cn(figure, "pl-3 text-right font-semibold")}>{pctText(b.observed)}</td>
            <td className={cn(figure, "pl-3 text-right text-caption text-muted-foreground")}>
              {intText(b.n)}
            </td>
          </tr>
        ))}
      </tbody>
    </table>
  );
}

function CheckedForecast({
  checked,
  data,
  className,
}: {
  checked: Checked;
  data: Transparency;
  className?: string | undefined;
}) {
  const lead = leadBin(checked.bins);
  return (
    <section
      aria-label={t(`transparency.said.names.${checked.key}`)}
      data-testid={`said-${checked.key}`}
      data-state={checked.state}
      className={cn("min-w-0 space-y-3", className)}
    >
      {checked.state !== "ok" ? (
        <p className="text-sm">
          {checked.state === "off"
            ? t("transparency.said.off")
            : t("transparency.said.small", { count: data.min_calibration })}
        </p>
      ) : (
        <>
          {lead ? (
            <p className="text-sm font-semibold" data-testid={`said-lead-${checked.key}`}>
              {t(`transparency.said.lead.${checked.key}`, {
                said: percentOf(lead.predicted),
                happened: percentOf(lead.observed),
              })}
            </p>
          ) : null}
          <SaidTable checked={checked} />
          <Note>
            {[
              checked.key === "picks"
                ? null
                : t("transparency.said.matches", {
                    count: checked.count,
                    n: intText(checked.count),
                  }),
              checked.key === "1X2" ? t("transparency.said.three") : null,
              checked.omitted > 0 ? t("transparency.said.omitted", { min: data.min_bin }) : null,
            ]
              .filter(Boolean)
              .join(" ")}
          </Note>
        </>
      )}
    </section>
  );
}

export function SaidBlock({
  data,
  columns = false,
  className,
}: {
  data: Transparency;
  /** The forecasts side by side from a tablet on, each with its name; below, and without it, one at a time. */
  columns?: boolean;
  className?: string | undefined;
}) {
  const all = checkedOf(data);
  const [key, setKey] = useState<Checked["key"] | null>(null);
  const chosen = all.find((c) => c.key === key) ?? all[0];
  if (!chosen) return null;
  const name = (c: Checked) => t(`transparency.said.names.${c.key}`);
  return (
    <Block
      id="said"
      title={t("transparency.said.title")}
      subtitle={t("transparency.said.intro", { days: data.calibration_days })}
      icon={<Gauge className="h-4 w-4" />}
      className={className}
    >
      {all.length > 1 ? (
        <ChipChoice
          value={chosen.key}
          onChange={setKey}
          label={t("transparency.said.which")}
          className={cn("-mt-1", columns && "md:hidden")}
          testId="said-which"
          options={all.map((c) => ({
            value: c.key,
            label: t(`transparency.said.tabs.${c.key}`),
          }))}
        />
      ) : (
        <h3 className="text-sm font-semibold">{name(chosen)}</h3>
      )}
      {columns ? (
        <div className="md:grid md:grid-cols-[repeat(auto-fit,minmax(13rem,1fr))] md:gap-6">
          {all.map((c) => (
            <div key={c.key} className={cn("min-w-0", c.key !== chosen.key && "max-md:hidden")}>
              {all.length > 1 ? <h3 className="mb-3 text-title max-md:hidden">{name(c)}</h3> : null}
              <CheckedForecast checked={c} data={data} />
            </div>
          ))}
        </div>
      ) : (
        <CheckedForecast checked={chosen} data={data} />
      )}
      {all.some((c) => c.state === "ok") ? <Note>{t("transparency.said.legend")}</Note> : null}
    </Block>
  );
}

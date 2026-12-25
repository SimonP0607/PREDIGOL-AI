/**
 * «Tabla esperada» on a competition's page, tab Tablas (plan PM, PM-09-06; BE-124; lámina I07 «Tablas», approved by the owner on
 * 18-dic-2026; UX-333): the points each team would have from the xG of its matches already played, with its 95 % margin, next to
 * the points it got, from most to fewest expected points. A difference outside the margin goes in bold. The label of what the
 * points come from (never who supplies the xG, UX-401), the contract's note (never a forecast nor a signal of value) and its
 * formula are always there, in the reader's language (UX-426).
 *
 * On a phone the team stays put and the figures slide inside their box. Drawn only while FBI_EXPECTED_TABLE is on (`/auth/me` →
 * `expected_table`) and only for a league whose xG the matrix grades B or better: otherwise there is no block.
 */
import { Hint } from "@/components/system/Hint";
import type { ExpectedTableOut } from "@/lib/api/v1/types_expected";
import { cn } from "@/lib/utils";
import { ApiText } from "@/product/shared/ApiText";
import { oneDecimal, outsideMargin, signedDecimal } from "./expectedModel";
import { t } from "./text";

const COLUMNS = [
  ["xpts", "xptsLong"],
  ["margin", "marginLong"],
  ["points", "pointsLong"],
  ["diff", "diffLong"],
  ["xg", "xgLong"],
  ["xga", "xgaLong"],
  ["played", "playedLong"],
] as const;

export function ExpectedTableView({ data }: { data: ExpectedTableOut }) {
  return (
    <div className="space-y-3" data-testid="expected-table">
      <div className="flex flex-wrap items-center gap-2">
        <span
          className="rounded-full bg-info/15 px-2 py-0.5 text-caption font-semibold text-info"
          data-testid="expected-label"
        >
          <ApiText said={data.label} />
        </span>
      </div>
      <p className="text-sm text-muted-foreground">{t("competitions.expected.intro")}</p>
      {/* the room above the column names is a finger's: the box cut it at 30 px (UX-438) */}
      <div className="-mx-4 -mt-2.5 overflow-x-auto px-4 pt-3.5 [scrollbar-width:thin] sm:mx-0 sm:px-0">
        <table className="w-max min-w-full text-xs">
          <caption className="sr-only">{t("competitions.expected.caption")}</caption>
          <thead>
            <tr className="text-caption text-subtle-foreground">
              <th
                scope="col"
                className="sticky left-0 z-[1] bg-card pb-1.5 pr-3 text-left font-medium"
              >
                {t("competitions.expected.team")}
              </th>
              {COLUMNS.map(([short, long]) => (
                <th key={short} scope="col" className="pb-1.5 pl-3 text-right font-medium">
                  <Hint text={t(`competitions.expected.${long}`)}>
                    {t(`competitions.expected.${short}`)}
                  </Hint>
                </th>
              ))}
            </tr>
          </thead>
          <tbody className="divide-y divide-border/40">
            {data.rows.map((r, i) => {
              const out = outsideMargin(r);
              return (
                <tr key={r.team.id} data-testid="expected-row">
                  <th
                    scope="row"
                    className="sticky left-0 z-[1] max-w-[11rem] bg-card py-1.5 pr-3 text-left font-normal"
                  >
                    <span className="numeric mr-1 inline-block w-5 text-muted-foreground">
                      {i + 1}
                    </span>{" "}
                    <span className="inline-block max-w-[8.5rem] truncate align-bottom font-semibold">
                      {r.team.name ?? "—"}
                    </span>
                  </th>
                  <td className="numeric py-1.5 pl-3 text-right font-semibold">
                    {oneDecimal(r.xpts)}
                  </td>
                  <td className="numeric py-1.5 pl-3 text-right text-muted-foreground">
                    {oneDecimal(r.margin95)}
                  </td>
                  <td className="numeric py-1.5 pl-3 text-right">{r.points}</td>
                  <td
                    className={cn("numeric py-1.5 pl-3 text-right", out && "font-extrabold")}
                    data-outside={out || undefined}
                  >
                    {signedDecimal(r.points - r.xpts)}
                    {out ? (
                      <span className="sr-only"> ({t("competitions.expected.outside")})</span>
                    ) : null}
                  </td>
                  <td className="numeric py-1.5 pl-3 text-right">{oneDecimal(r.xg_for)}</td>
                  <td className="numeric py-1.5 pl-3 text-right">{oneDecimal(r.xg_against)}</td>
                  <td className="numeric py-1.5 pl-3 text-right text-muted-foreground">
                    {r.matches}
                  </td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
      <p className="text-caption text-muted-foreground" data-testid="expected-matches">
        {t("competitions.expected.matches", { count: data.matches })}
        {data.without_xg > 0 ? t("competitions.expected.without", { count: data.without_xg }) : ""}
      </p>
      <p className="text-caption text-subtle-foreground">
        {t("competitions.expected.hint")}{" "}
        <span className="sm:hidden">{t("competitions.expected.swipe")}</span>
      </p>
      <p
        className="rounded-xl border border-border bg-elevated p-3 text-sm"
        data-testid="expected-note"
      >
        <ApiText said={data.note} />
      </p>
      <details className="text-sm" data-testid="expected-formula">
        <summary className="inline-flex min-h-11 cursor-pointer items-center font-semibold text-primary">
          {t("competitions.expected.how")}
        </summary>
        <p className="mt-1 text-caption text-muted-foreground">
          <ApiText said={data.formula} />
        </p>
      </details>
    </div>
  );
}

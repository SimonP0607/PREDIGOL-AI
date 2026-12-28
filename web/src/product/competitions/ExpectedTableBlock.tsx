/**
 * «La tabla según las ocasiones» on a competition's page, under its table (plan PM, PM-09-06; BE-124; lámina I07; UX-333, UX-511): who has
 * more points than the chances he made and allowed would normally give, and who has fewer. Only the teams outside the 95 % margin are
 * named - inside it, chance alone explains the difference - and the whole table, with its margin and its goals, is one tap away. The
 * contract's note is said from the start in the page's words (never a forecast), and whole with its formula under the table.
 *
 * Drawn only while FBI_EXPECTED_TABLE is on (`/auth/me` → `expected_table`) and only for a league whose expected goals the matrix grades
 * B or better: otherwise there is no block.
 */
import { useState } from "react";
import { ChevronDown } from "lucide-react";
import { Hint } from "@/components/system/Hint";
import type { ExpectedRow, ExpectedTableOut } from "@/lib/api/v1/types_expected";
import { cn } from "@/lib/utils";
import { ApiText } from "@/product/shared/ApiText";
import { oneDecimal, outsideMargin, signedDecimal, standOut } from "./expectedModel";
import { t } from "./text";

const COLUMNS = [
  ["points", "pointsLong"],
  ["xpts", "xptsLong"],
  ["diff", "diffLong"],
  ["margin", "marginLong"],
  ["xg", "xgLong"],
  ["xga", "xgaLong"],
  ["played", "playedLong"],
] as const;

/** The points taken from a club, by its id: what it won is not what the table says. */
type DockedPoints = ReadonlyMap<number, number>;

function Side({
  title,
  rows,
  docked,
}: {
  title: string;
  rows: readonly ExpectedRow[];
  docked: DockedPoints;
}) {
  if (rows.length === 0) return null;
  return (
    <section aria-label={title} className="space-y-0.5">
      <h3 className="text-label text-muted-foreground">{title}</h3>
      <ul className="divide-y divide-border/60">
        {rows.map((r) => (
          <li key={r.team.id} className="flex items-center justify-between gap-3 py-2">
            <span className="min-w-0">
              <span className="block break-words text-sm font-semibold leading-snug">
                {r.team.name ?? "—"}
              </span>
              <span className="block text-caption text-muted-foreground">
                {t(
                  docked.has(r.team.id) ? "competitions.expected.won" : "competitions.expected.has",
                  {
                    points: r.points,
                    docked: docked.get(r.team.id) ?? 0,
                    normal: oneDecimal(r.xpts),
                  },
                )}
              </span>
            </span>
            <span className="numeric shrink-0 text-base font-bold">
              {signedDecimal(r.points - r.xpts)}
            </span>
          </li>
        ))}
      </ul>
    </section>
  );
}

function WholeTable({ data }: { data: ExpectedTableOut }) {
  return (
    <div className="space-y-3" data-testid="expected-whole">
      {/* the room above the column names is a finger's: the box cut it at 30 px (UX-438) */}
      <div className="relative -mx-4 -mt-2.5 overflow-x-auto px-4 pt-3.5 [scrollbar-width:thin] sm:mx-0 sm:px-0">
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
                  <td className="numeric py-1.5 pl-3 text-right">{r.points}</td>
                  <td className="numeric py-1.5 pl-3 text-right font-semibold">
                    {oneDecimal(r.xpts)}
                  </td>
                  <td
                    className={cn("numeric py-1.5 pl-3 text-right", out && "font-extrabold")}
                    data-outside={out || undefined}
                  >
                    {signedDecimal(r.points - r.xpts)}
                    {out ? (
                      <span className="sr-only"> ({t("competitions.expected.outside")})</span>
                    ) : null}
                  </td>
                  <td className="numeric py-1.5 pl-3 text-right text-muted-foreground">
                    {oneDecimal(r.margin95)}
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
        {t("competitions.expected.hint")}{" "}
        {t("competitions.expected.matches", { count: data.matches })}
        {data.without_xg > 0 ? t("competitions.expected.without", { count: data.without_xg }) : ""}
      </p>
      <p className="text-caption text-muted-foreground" data-testid="expected-note">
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

const NOBODY: DockedPoints = new Map();

export function ExpectedTableView({
  data,
  docked = NOBODY,
  initialOpen = false,
}: {
  data: ExpectedTableOut;
  docked?: DockedPoints;
  /** The whole table open from the start (the tests draw it). */
  initialOpen?: boolean;
}) {
  const [open, setOpen] = useState(initialOpen);
  const { above, below } = standOut(data.rows);
  return (
    <div className="space-y-3" data-testid="expected-table">
      <p className="text-sm text-muted-foreground">{t("competitions.expected.intro")}</p>
      {above.length + below.length === 0 ? (
        <p className="text-sm" data-testid="expected-nobody">
          {t("competitions.expected.nobody")}
        </p>
      ) : (
        <>
          <Side title={t("competitions.expected.above")} rows={above} docked={docked} />
          <Side title={t("competitions.expected.below")} rows={below} docked={docked} />
        </>
      )}
      <button
        type="button"
        aria-expanded={open}
        onClick={() => setOpen((v) => !v)}
        data-testid="expected-open"
        className="inline-flex min-h-11 items-center gap-1 text-sm font-semibold text-primary hover:underline focus-visible:outline-none focus-visible:ring-1 focus-visible:ring-ring"
      >
        {t(open ? "competitions.expected.close" : "competitions.expected.open")}
        <ChevronDown
          aria-hidden
          className={cn("h-4 w-4 transition-transform", open && "rotate-180")}
        />
      </button>
      {open ? <WholeTable data={data} /> : null}
    </div>
  );
}

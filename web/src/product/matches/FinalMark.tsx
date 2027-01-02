/**
 * That a match is over, in the first column of a row: «Final» and, under it, the shoot-out («pen. 5-4») or that it took extra time. One
 * piece for Partidos and for the lists of Inicio, which said «Final (pen.)» and, right under it, «pen. 5-4» (UX-642).
 */
import { t } from "@/lib/i18n";

export function FinalMark({
  status,
  pens,
  className,
}: {
  /** The short status of the match: «FT», «AET», «PEN», «AWD»… */
  status: string | null;
  pens: { home: number; away: number } | null;
  /** The first line's look: each list has its own size. */
  className?: string | undefined;
}) {
  const under = pens ? t("matches.row.pens", pens) : status === "AET" ? t("matches.row.aet") : null;
  return (
    <span className="flex flex-col leading-tight">
      {/* a shoot-out whose score is not known is still said: «Final (pen.)» */}
      <span className={className}>
        {t(`matches.clock.${!pens && status === "PEN" ? "PEN" : "FT"}`)}
      </span>
      {under ? <span className="numeric text-micro text-subtle-foreground">{under}</span> : null}
    </span>
  );
}

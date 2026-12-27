/**
 * «Qué le sirve» in the pages of others (UX-532): whole in a club's summary, and in a match, before it starts, the two clubs with where each
 * result leaves them. Nothing when there is nothing to tell - a cup, the first matches of a season -, and nothing if it could not be read:
 * it is an extra, never a gap.
 */
import { useQuery } from "@tanstack/react-query";
import { Link } from "@tanstack/react-router";
import { ListOrdered } from "lucide-react";
import { TeamLogo } from "@/components/football/Logos";
import { live } from "@/lib/api/v1/queries";
import type { MatchNeedsOut, TeamNeeds } from "@/lib/api/v1/types_team_needs";
import type { MatchCtx } from "@/product/match/context";
import { Block } from "@/product/match/ui";
import { useReading } from "@/product/reading/useReading";
import { Card } from "@/product/shared/States";
import { RESULTS, rangeOf } from "./model";
import { Serves } from "./Serves";
import { t } from "./text";

/** A club's: what its next league match does to its place. */
export function TeamServes({ data }: { data: TeamNeeds }) {
  return (
    <Card className="space-y-3 p-4 sm:p-5">
      <Serves data={data} />
      <p className="text-caption text-muted-foreground">{t("serves.foot")}</p>
    </Card>
  );
}

/** A match's: its two clubs, a line each, and the way to the whole of it on the page of each. */
export function MatchServesView({ data }: { data: MatchNeedsOut }) {
  const sides = [data.home, data.away].filter((x) => x !== null);
  if (sides.length === 0) return null;
  return (
    <div data-testid="match-serves">
      <Block title={t("serves.block")} icon={<ListOrdered />}>
        <table className="w-full table-fixed text-sm">
          <thead>
            <tr className="text-caption text-muted-foreground">
              <th scope="col" className="w-10 pb-1 text-left font-normal">
                <span className="sr-only">{t("serves.side")}</span>
              </th>
              {RESULTS.map((r) => (
                <th key={r} scope="col" className="pb-1 text-center font-normal">
                  {t(`serves.result.${r}`)}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {sides.map((s) => (
              <tr key={s.team.id} className="border-t border-border">
                <th scope="row" className="py-1.5 text-left font-normal">
                  <Link
                    to="/teams/$teamId"
                    params={{ teamId: String(s.team.id) }}
                    aria-label={t("serves.of", { team: s.team.name })}
                    className="flex h-11 w-10 items-center rounded-md focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
                  >
                    <TeamLogo src={s.team.logo_url} name={s.team.name} size={28} />
                  </Link>
                </th>
                {RESULTS.map((r) => (
                  <td key={r} className="numeric py-1.5 text-center font-display font-bold">
                    {rangeOf(s[r])}
                  </td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
        <p className="mt-2 text-caption text-muted-foreground">{t("serves.foot")}</p>
      </Block>
    </div>
  );
}

/** On the last day of a table the match says what each side needs of the others, objective by objective (UX-409): this one gives way. */
export function MatchServesBlock({ ctx }: { ctx: MatchCtx }) {
  const reading = useReading(ctx);
  const told = reading.status === "success" ? reading.envelope.data?.combinations : null;
  const query = useQuery(live.matchNeeds(ctx.fixtureId));
  return query.data && !(told?.home ?? told?.away) ? (
    <MatchServesView data={query.data.data} />
  ) : null;
}

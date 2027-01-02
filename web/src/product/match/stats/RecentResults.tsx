/**
 * «Resultados · últimos 5» of the Estadísticas before kick-off (sheet P05): for each side its newest finished matches, one line
 * each - the day, the rival, home or away and the score - under the side's crest, name and the five results as chips. Read from
 * the form section the Match Center already loads (`center.form`): a side without matches is left out, and with neither side
 * nothing is drawn - the block never shows a result the provider did not send.
 */
import { useState } from "react";
import { History } from "lucide-react";
import { cn } from "@/lib/utils";
import { t } from "@/lib/i18n";
import { formatDate } from "@/lib/time";
import type { Side } from "@/lib/api/v1/types_center";
import { TeamName } from "@/components/football/Logos";
import { OwnScore } from "@/components/football/OwnScore";
import type { MatchCtx } from "../context";
import { lastFive } from "../model";
import { Block, FormChips, MoreButton } from "../ui";

const SIDES: readonly Side[] = ["home", "away"];
const FIRST = 3;

const SCORE_TONE = { W: "text-positive", D: "text-muted-foreground", L: "text-negative" } as const;

function SideResults({ ctx, side }: { ctx: MatchCtx; side: Side }) {
  const [all, setAll] = useState(false);
  const c = ctx.center.data;
  const forms = c?.form.status === "ok" ? c.form.data : [];
  const table = c?.standings.status === "ok" ? c.standings.data : [];
  // newest first, so the first lines are the latest results
  const chips = lastFive(
    forms.find((f) => f.side === side),
    table.find((s) => s.side === side),
  );
  const rows = chips.filter((x) => x.opponent && x.goalsFor !== null && x.goalsAgainst !== null);
  if (chips.length === 0) return null;
  const team = side === "home" ? ctx.match.home : ctx.match.away;
  const newest = [...rows].reverse();
  const shown = all ? newest : newest.slice(0, FIRST);
  return (
    <div
      data-testid={`recent-${side}`}
      className="rounded-lg border border-border/70 bg-elevated/40 px-3 py-2.5"
    >
      <div className="flex items-center justify-between gap-3">
        <TeamName
          name={team.name}
          logo={team.logo_url}
          size={24}
          strong
          wrap
          yields
          className="text-sm"
        />
        <FormChips chips={chips} className="shrink-0" />
      </div>
      {shown.length > 0 ? (
        <ul className="mt-2 divide-y divide-border/60">
          {shown.map((m, i) => (
            <li
              key={`${m.fixtureId ?? "f"}-${i}`}
              className="flex items-baseline justify-between gap-3 py-1.5 text-sm"
            >
              <span className="min-w-0 break-words text-muted-foreground">
                <span className="numeric mr-0.5 text-caption text-subtle-foreground">
                  {m.at ? formatDate(m.at) : ""}
                </span>{" "}
                {t("match.stats.recent.vs", {
                  opponent: m.opponent ?? "",
                  venue:
                    m.venue === "A" ? t("match.stats.recent.away") : t("match.stats.recent.home"),
                })}
              </span>
              <span className={cn("numeric shrink-0 font-semibold", SCORE_TONE[m.result])}>
                <OwnScore
                  away={m.venue === "A"}
                  own={m.goalsFor ?? 0}
                  rival={m.goalsAgainst ?? 0}
                />
              </span>
            </li>
          ))}
        </ul>
      ) : null}
      {newest.length > FIRST ? (
        <MoreButton expanded={all} onClick={() => setAll((v) => !v)} className="mt-1">
          {all
            ? t("match.stats.recent.less")
            : t("match.stats.recent.more", { count: newest.length })}
        </MoreButton>
      ) : null}
    </div>
  );
}

export function RecentResults({ ctx }: { ctx: MatchCtx }) {
  const c = ctx.center.data;
  const has = c?.form.status === "ok" && c.form.data.some((f) => f.matches.length > 0);
  const hasTable = c?.standings.status === "ok" && c.standings.data.some((s) => !!s.form);
  if (!has && !hasTable) return null;
  return (
    <Block title={t("match.stats.recent.title")} icon={<History />}>
      <div className="space-y-3" data-testid="stats-recent">
        {SIDES.map((side) => (
          <SideResults key={side} ctx={ctx} side={side} />
        ))}
        <p className="text-right text-caption text-subtle-foreground">
          {t("match.form.newestRight")}
        </p>
      </div>
    </Block>
  );
}

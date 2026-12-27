/**
 * The chance of each starter (IA-600; UX-540), said with the two official line-ups before the kick-off. The reader chooses what of - scoring first, then an
 * assist, a shot on target, a foul, a card - and both the pitch and the two lists show it beside each name; a tap on a name opens his card with all of them.
 * PrediGol's own percentages: no price is beside them, and no word calls any of them a pick. Once the match starts the pitch and the lists go back to what
 * happens in it, and the card keeps what had been said.
 */
import { Fragment } from "react";
import type { StarterChances as OneMan, StarterStat } from "@/lib/api/v1/types_starters";
import type { TeamRef } from "@/lib/api/v1/types";
import type { TeamLineup } from "@/lib/api/v1/types_center";
import { ChipGroup } from "@/product/picks/Controls";
import { probText } from "./marketMarks";
import { Pitch, type CardOf } from "./Pitch";
import { litOf, pctOf, rowsOf, type Chances } from "./starters";
import { t } from "./stats/matchvizText";
import { Block } from "./ui";

export function StarterChancesBlock({
  home,
  away,
  teams,
  chances,
  stats,
  stat,
  onStat,
  cardOf,
}: {
  /** Without them there is no pitch to draw (a formation nobody gave): the choice stays, for the two lists. */
  home?: TeamLineup | undefined;
  away?: TeamLineup | undefined;
  teams: { home: TeamRef; away: TeamRef };
  chances: Chances;
  stats: readonly StarterStat[];
  stat: StarterStat;
  onStat: (stat: StarterStat) => void;
  cardOf?: CardOf | undefined;
}) {
  const lit = {
    home: litOf(home?.players ?? [], chances, stat),
    away: litOf(away?.players ?? [], chances, stat),
  };
  return (
    <Block title={t("matchviz.starters.title")}>
      <div className="space-y-3" data-testid="starter-chances" data-stat={stat}>
        <p className="-mt-1.5 text-sm text-muted-foreground">{t("matchviz.starters.subtitle")}</p>
        <ChipGroup<StarterStat>
          value={stat}
          options={stats.map((s) => ({ value: s, label: t(`matchviz.starters.chip.${s}`) }))}
          onChange={onStat}
          label={t("matchviz.starters.choose")}
          testId="starter-chance-choice"
        />
        {home && away ? (
          <Pitch
            home={home}
            away={away}
            teams={teams}
            ratings={new Map()}
            badgeOf={(p, side) => {
              const pct = pctOf(chances.get(p.provider_player_id), stat);
              return pct === null
                ? null
                : {
                    text: probText(pct),
                    tone: lit[side].has(p.provider_player_id) ? undefined : "soft",
                  };
            }}
            cardOf={cardOf}
          />
        ) : null}
        <p className="text-caption text-muted-foreground">{t("matchviz.starters.lit")}</p>
        <p className="text-caption text-muted-foreground" data-testid="starter-chances-how">
          {t("matchviz.starters.how")}
        </p>
      </div>
    </Block>
  );
}

/** All of one man's, in his card: before the match, what he may do in it; once it starts, what had been said. */
export function HisChances({ man, started }: { man: OneMan; started: boolean }) {
  const rows = rowsOf(man);
  if (rows.length === 0) return null;
  return (
    <section data-testid="his-chances">
      <h3 className="mb-1.5 text-label text-muted-foreground">
        {t(`matchviz.starters.card.${started ? "after" : "before"}`)}
      </h3>
      <ul className="space-y-2">
        {rows.map((r) => (
          <li
            key={r.stat}
            data-stat={r.stat}
            className="grid grid-cols-[minmax(0,8.5rem)_minmax(0,1fr)_2.75rem] items-center gap-x-3"
          >
            <span className="text-sm">{t(`matchviz.starters.line.${r.stat}`)}</span>
            <span aria-hidden className="h-1.5 overflow-hidden rounded-full bg-elevated">
              <span
                className="block h-full rounded-full bg-primary"
                style={{ width: `${Math.max(r.pct, 1)}%` }}
              />
            </span>
            <span className="numeric text-right text-sm font-semibold">{probText(r.pct)}</span>
            {r.more.length > 0 ? (
              <span className="numeric col-span-3 text-caption text-muted-foreground">
                {r.more.map((m, i) => (
                  <Fragment key={m.atLeast}>
                    {i > 0 ? " · " : null}
                    {/* its words and its figure on the same line */}
                    <span className="whitespace-nowrap">
                      {`${t(`matchviz.starters.more.${m.atLeast}`)}, ${probText(m.pct)}`}
                    </span>
                  </Fragment>
                ))}
              </span>
            ) : null}
          </li>
        ))}
      </ul>
    </section>
  );
}

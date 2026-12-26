/**
 * The line-up pitch with the figures of the match (plan PM, PM-10-04, OP-23, lámina I02 «M02»; UX-176): a choice of four - rating,
 * minutes, cards, goals and assists - puts one figure of each starter's match on his marker. Drawn instead of the plain pitch only
 * with `FBI_LINEUP_LAYERS` on, player statistics of level B or better (C-16, when it answers) and a statistics line for every starter
 * (`LineupsTab` decides); otherwise the pitch is the line-up alone, as always.
 *
 * An `EvidenceChart` (PM-10-06): E1 (one match), its sentence for a screen reader. The same figures are in the two lists under it, a
 * line for each player, so it carries no table of its own (UX-505). It says that the pitch is the line-up's, not where each one played.
 */
import { useState } from "react";
import { EvidenceChart } from "@/components/analytics/EvidenceChart";
import type { MatchEvent, PlayerLine, TeamLineup } from "@/lib/api/v1/types_center";
import type { TeamRef } from "@/lib/api/v1/types";
import { ChipGroup } from "@/product/picks/Controls";
import {
  LAYERS,
  LINEUP_LAYERS_REVIEW,
  bestRatings,
  layerBadge,
  layerFigures,
  type Layer,
} from "./layers";
import { Pitch, type CardOf } from "./Pitch";
import { t } from "./stats/matchvizText";

export function LineupLayers({
  home,
  away,
  teams,
  players,
  events,
  ratings,
  cardOf,
}: {
  home: TeamLineup;
  away: TeamLineup;
  teams: { home: TeamRef; away: TeamRef };
  players: readonly PlayerLine[];
  events: readonly MatchEvent[] | null;
  ratings: Map<number, number>;
  /** Each marker opens his card (UX-345). */
  cardOf?: CardOf | undefined;
}) {
  const [layer, setLayer] = useState<Layer>("rating");
  const lineups = [home, away];
  const figures = layerFigures(lineups, players, events);
  const best = bestRatings(lineups, figures);
  const words = {
    yellowShort: t("matchviz.layers.yellowShort"),
    redShort: t("matchviz.layers.redShort"),
  };
  return (
    <EvidenceChart
      testId="lineup-layers"
      title={t("matchviz.layers.title")}
      subtitle={t("matchviz.layers.subtitle")}
      evidence="E1"
      reading={{
        kind: "match",
        subject: t("matchviz.layers.subject", { home: teams.home.name, away: teams.away.name }),
        n: 1,
        minSample: 1,
      }}
      review={LINEUP_LAYERS_REVIEW}
    >
      <div className="space-y-3">
        <ChipGroup<Layer>
          value={layer}
          options={LAYERS.map((l) => ({ value: l, label: t(`matchviz.layers.${l}`) }))}
          onChange={setLayer}
          label={t("matchviz.layers.choose")}
          testId="lineup-layer-choice"
          className="relative max-sm:-mx-4 max-sm:flex-nowrap max-sm:overflow-x-auto max-sm:px-4 max-sm:py-1 max-sm:[scrollbar-width:none] max-sm:[&>button]:shrink-0"
        />
        <div data-layer={layer}>
          <Pitch
            home={home}
            away={away}
            teams={teams}
            ratings={ratings}
            badgeOf={(p, s) => layerBadge(layer, figures.get(p.provider_player_id), best[s], words)}
            cardOf={cardOf}
          />
        </div>
        {layer === "rating" ? (
          <p className="text-caption text-muted-foreground">{t("matchviz.layers.bestNote")}</p>
        ) : null}
        {layer === "cards" ? (
          <p className="text-caption text-muted-foreground">{t("matchviz.layers.cardsLegend")}</p>
        ) : null}
        <p className="text-caption text-muted-foreground" data-testid="lineup-layers-nominal">
          {t("matchviz.layers.nominal")}
        </p>
      </div>
    </EvidenceChart>
  );
}

/**
 * The table around the two of a match (UX-623): each with the places beside it, and the rest a tap away. A table of twenty-four was a screen and
 * a half of the phone to find two rows. When each side is in its own group, or there is nothing left out, it is the whole one, as always.
 */
import { useState } from "react";
import { Trophy } from "lucide-react";
import { t } from "@/lib/i18n";
import { FullTable } from "@/product/shared/StandingsTable";
import type { MatchCtx } from "../context";
import {
  CompetitionTableLink,
  StandingsBlock,
  TableCaption,
  TableFreshness,
} from "../ContextBlocks";
import { Block } from "../ui";
import { nearRows, sharedTable } from "./glanceModel";

/** So few left out are not worth a tap. */
const FEW = 2;

export function NearTable({ ctx }: { ctx: MatchCtx }) {
  const [whole, setWhole] = useState(false);
  const { home, away, competition } = ctx.match;
  const center = ctx.center.data;
  const lines = center?.standings.status === "ok" ? center.standings.data : [];
  const shared = sharedTable(lines, center?.standings_tables, { home: home.id, away: away.id });
  const near = shared ? nearRows(shared) : [];
  if (!shared || shared.rows.length - near.length <= FEW) return <StandingsBlock ctx={ctx} full />;
  return (
    <Block title={t("match.glance.near")} icon={<Trophy />}>
      <TableCaption rows={lines} competition={competition.name} />
      <FullTable
        rows={whole ? shared.rows : near}
        whole={shared.rows}
        mine={new Set([home.id, away.id])}
        label={t("match.standings.title")}
        marks
        reviewed={shared.table.zones_reviewed === true}
      />
      <button
        type="button"
        aria-expanded={whole}
        onClick={() => setWhole((v) => !v)}
        className="tap relative mt-2 inline-flex min-h-8 items-center text-sm font-semibold text-primary underline-offset-4 hover:underline focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
        data-testid="near-table-toggle"
      >
        {t(whole ? "match.glance.nearLess" : "match.glance.nearAll")}
      </button>
      <TableFreshness rows={lines} />
      <CompetitionTableLink ctx={ctx} />
    </Block>
  );
}

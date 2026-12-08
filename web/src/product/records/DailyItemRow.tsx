/**
 * One of the day's picks after the first, on Inicio (lámina I01, auditoría correctiva 6-dic-2026): a compact card - the
 * competition and the hour (or the match's state while it is played) with its seal, the match and the selection with the
 * price that puts it in Mi parlay (gold when PrediGol recommends it; the card itself stays plain), and what PrediGol and the market give it with its expected value. The whole card opens the
 * match on that pick; the full card with its why, «Explícame» and the bar is the first one's and the page Picks'.
 */
import { Link } from "@tanstack/react-router";
import { cn } from "@/lib/utils";
import { t } from "@/lib/i18n";
import { fmtSignedPct, fmtPct } from "@/lib/i18n/format";
import { formatKickoff } from "@/lib/time";
import type { DailyItem } from "@/lib/api/v1/types_records";
import { isLivePhase, matchPhaseOf } from "@/product/matches/status";
import { selectionLabel } from "@/product/shared/markets";
import { OddsPill } from "@/product/shared/Bits";
import { UserStatusBadge } from "@/product/shared/UserStatusBadge";
import { SelectablePrice } from "@/product/odds/SelectablePrice";
import { track } from "@/lib/track";
import { MatchStateBadge, ResultBadge } from "./Badges";
import { hasStarted } from "./model";
import { pickableOfItem } from "./pickable";

export function DailyItemRow({
  item,
  evaluation = false,
}: {
  item: DailyItem;
  evaluation?: boolean;
}) {
  const m = item.match;
  const label = selectionLabel({
    market_key: item.market_key,
    selection: item.selection,
    line: item.line,
    home: m.home.name,
    away: m.away.name,
  });
  const settled = item.status !== "PENDING";
  const started = hasStarted(m);
  const phase = matchPhaseOf(m.status_short, m.kickoff_at, Date.now(), m.phase);
  const live = isLivePhase(phase);
  const score =
    live && m.live_home != null && m.live_away != null
      ? { home: m.live_home, away: m.live_away }
      : m.score_home !== null && m.score_away !== null
        ? { home: m.score_home, away: m.score_away }
        : null;
  const gold = !evaluation && item.user_status === "RECOMMENDED" && !settled;
  const ev = Number(item.ev);
  return (
    <article
      data-testid="daily-item"
      data-compact="true"
      data-status={item.status}
      className={cn(
        // the canvas keeps the compact cards plain: the seal and the price carry the gold
        "card-surface relative flex flex-col gap-2.5 rounded-[1.25rem] p-4 transition-colors hover:border-border-strong",
      )}
    >
      <Link
        to="/matches/$fixtureId"
        params={{ fixtureId: String(m.fixture_id) }}
        search={{ s: "resumen", pick: item.pick_id }}
        onClick={() => track("pick_opened", { pick_id: item.pick_id })}
        aria-label={`${m.home.name} – ${m.away.name}: ${label}`}
        data-testid="pick-card-link"
        className="absolute inset-0 z-0 rounded-[1.25rem] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
      />
      <div className="pointer-events-none relative flex flex-wrap items-center justify-between gap-2">
        {live ? (
          <MatchStateBadge match={m} />
        ) : (
          <span className="min-w-0 truncate text-caption text-muted-foreground">
            {m.competition.name} · {formatKickoff(m.kickoff_at)}
          </span>
        )}
        {settled ? (
          <ResultBadge status={item.status} />
        ) : (
          <UserStatusBadge state={item} pendingNote={false} />
        )}
      </div>
      <div className="relative flex items-center gap-3">
        <div className="pointer-events-none min-w-0 flex-1">
          <p className="truncate text-[0.8125rem] text-foreground/80" data-testid="daily-row-match">
            {score
              ? `${m.home.name} ${score.home} – ${score.away} ${m.away.name}`
              : `${m.home.name} – ${m.away.name}`}
          </p>
          <p
            className="mt-0.5 break-words font-display text-[1.0625rem] font-bold leading-tight"
            data-testid="pick-selection"
          >
            {label}
          </p>
        </div>
        <span className="relative z-10 shrink-0">
          {!started ? (
            <SelectablePrice sel={pickableOfItem(item)} best={gold} size="md" />
          ) : (
            <OddsPill odds={item.odds} best={gold} size="md" />
          )}
        </span>
      </div>
      <p className="pointer-events-none relative flex flex-wrap gap-x-2 text-caption text-muted-foreground">
        <span className="numeric">
          {t("records.row.model", { pct: fmtPct(item.p_model, 0) })} ·{" "}
          {t("records.row.market", { pct: fmtPct(item.p_market, 0) })}
        </span>
        {Number.isFinite(ev) ? (
          <span className="numeric font-semibold text-positive">
            {t("records.row.ev", { ev: fmtSignedPct(ev) })}
          </span>
        ) : null}
      </p>
    </article>
  );
}

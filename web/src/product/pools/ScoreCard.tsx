/**
 * A match of «La polla» (UX-563) in its round: the score the reader says until it starts, and after, how it is going or how it went and
 * what theirs was worth. A score is kept by itself, a moment after the last touch, and at once if the page is left; the card says where it is.
 */
import { useCallback, useEffect, useRef, useState } from "react";
import { useQueryClient } from "@tanstack/react-query";
import { Link } from "@tanstack/react-router";
import { Check, ChevronRight, RefreshCw } from "lucide-react";
import { TeamName } from "@/components/football/Logos";
import { v1 } from "@/lib/api/v1/client";
import { live } from "@/lib/api/v1/queries";
import type { Envelope } from "@/lib/api/v1/types";
import type { PoolMatch, PoolScore, PoolSheet } from "@/lib/api/v1/types_pools";
import { formatKickoff } from "@/lib/time";
import { cn } from "@/lib/utils";
import { Card } from "@/product/shared/States";
import { cornerOf, isCode, MOST_GOALS, scoreText, stepped, withScore } from "./model";
import { NOTE, Stepper } from "./pieces";
import { t } from "./text";

const WAIT_MS = 600;

type Kept = "kept" | "keeping" | "failed";

/** Keeps the last score said: a moment after the last touch, or at once when the page is left. */
function useKeeper(fixtureId: number, onKept: (said: PoolScore) => void, onLate: () => void) {
  const [state, setState] = useState<Kept>("kept");
  const wanted = useRef<PoolScore | null>(null);
  const timer = useRef<ReturnType<typeof setTimeout> | null>(null);
  const sending = useRef(false);
  const done = useRef({ onKept, onLate });
  useEffect(() => {
    done.current = { onKept, onLate };
  });

  const send = useCallback(async () => {
    if (timer.current) clearTimeout(timer.current);
    timer.current = null;
    if (sending.current) return;
    sending.current = true;
    while (wanted.current) {
      const said: PoolScore = wanted.current;
      setState("keeping");
      try {
        await v1.poolScore(fixtureId, said);
        if (wanted.current === said) wanted.current = null; // else it changed while this one was on its way
        done.current.onKept(said);
        setState("kept");
      } catch (e) {
        if (isCode(e, "match_started")) {
          wanted.current = null;
          setState("kept");
          done.current.onLate();
        } else setState("failed");
        break;
      }
    }
    sending.current = false;
  }, [fixtureId]);

  const keep = useCallback(
    (said: PoolScore) => {
      wanted.current = said;
      setState("keeping");
      if (timer.current) clearTimeout(timer.current);
      timer.current = setTimeout(() => void send(), WAIT_MS);
    },
    [send],
  );

  useEffect(() => {
    const leaving = () => {
      if (document.visibilityState === "hidden" && timer.current) void send();
    };
    document.addEventListener("visibilitychange", leaving);
    return () => {
      document.removeEventListener("visibilitychange", leaving);
      if (timer.current) void send();
    };
  }, [send]);

  return { state, keep, again: () => void send() };
}

const TONE = {
  ok: "text-primary",
  asks: "font-semibold text-warning",
  quiet: "text-muted-foreground",
} as const;

function Ahead({ m, onLate }: { m: PoolMatch; onLate: () => void }) {
  const client = useQueryClient();
  const [draft, setDraft] = useState<PoolScore | null>(null);
  const said = draft ?? m.said;
  const { state, keep, again } = useKeeper(
    m.fixture_id,
    (score) => {
      // the same score counts in all their groups: every round on screen or kept says it at once, and the list is read again
      client.setQueriesData<Envelope<PoolSheet>>({ queryKey: ["v1", "pools"] }, (held) =>
        held?.data && "matches" in held.data
          ? { ...held, data: withScore(held.data, m.fixture_id, score) }
          : held,
      );
      void client.invalidateQueries({ queryKey: live.pools.queryKey, exact: true });
    },
    onLate,
  );
  const step = (side: "home" | "away", by: 1 | -1) => {
    const next = stepped(said, side, by);
    setDraft(next);
    keep(next);
  };
  const corner = cornerOf(m);
  return (
    <Card as="div" className="p-3.5" data-testid="pool-match" data-state={said ? "said" : "asks"}>
      <div className="flex min-h-6 items-center justify-between gap-3 text-caption">
        <span className="text-muted-foreground">{formatKickoff(m.kickoff_at)}</span>
        {state === "failed" ? (
          <button
            type="button"
            onClick={again}
            className="tap-y relative inline-flex items-center gap-1.5 rounded-sm font-semibold text-warning underline-offset-4 hover:underline"
            data-testid="pool-again"
          >
            {t("pools.score.failed")} · {t("pools.score.retry")}
            <RefreshCw aria-hidden className="h-3.5 w-3.5" />
          </button>
        ) : (
          <span role="status" className={cn("flex items-center gap-1", TONE[corner.tone])}>
            {state === "keeping" ? (
              <span className="text-muted-foreground">{t("pools.score.saving")}</span>
            ) : (
              <>
                {corner.tone === "ok" ? <Check aria-hidden className="h-3.5 w-3.5" /> : null}
                {t(corner.key)}
              </>
            )}
          </span>
        )}
      </div>
      <div className="mt-1.5 space-y-2">
        {(["home", "away"] as const).map((side) => (
          <div key={side} className="flex items-center justify-between gap-3">
            <TeamName name={m[side].name} logo={m[side].logo_url} size={24} strong wrap />
            <Stepper
              value={said ? said[side] : null}
              team={m[side].name}
              most={MOST_GOALS}
              onStep={(by) => step(side, by)}
            />
          </div>
        ))}
      </div>
    </Card>
  );
}

/** One that takes no more scores: how it is going, how it ended, or why it does not count; and the reader's. */
function Closed({ m, poolId }: { m: PoolMatch; poolId: number }) {
  const corner = cornerOf(m);
  const told = m.state === "live" || m.state === "finished";
  const body = (
    <>
      <div className="flex min-h-6 items-center justify-between gap-3 text-caption">
        <span className="text-muted-foreground">{formatKickoff(m.kickoff_at)}</span>
        <span className={TONE[corner.tone]}>{t(corner.key)}</span>
      </div>
      <div className="mt-1 space-y-1">
        {(["home", "away"] as const).map((side) => (
          <div key={side} className="flex min-h-8 items-center justify-between gap-3">
            <TeamName name={m[side].name} logo={m[side].logo_url} size={24} strong wrap />
            <span className="numeric font-display text-xl font-bold">
              {m.score ? m.score[side] : ""}
            </span>
          </div>
        ))}
      </div>
      <div className="mt-2 flex items-center justify-between gap-3 border-t border-border pt-2.5 text-sm">
        <span className={m.said ? undefined : "text-muted-foreground"}>
          {m.said ? t("pools.score.yours", { score: scoreText(m.said) }) : t("pools.score.none")}
        </span>
        {m.points === null ? null : (
          <span
            className={cn(
              "numeric font-display text-base font-bold",
              m.points > 1 ? "text-primary" : m.points === 0 && "text-muted-foreground",
            )}
            data-testid="pool-points"
          >
            {m.points > 0 ? t("pools.score.points", { count: m.points }) : "0"}
          </span>
        )}
      </div>
      {m.state === "postponed" && m.said ? (
        <p className={cn(NOTE, "mt-1")}>{t("pools.score.kept")}</p>
      ) : null}
      {told ? (
        <p className="mt-1.5 flex items-center gap-0.5 text-sm font-semibold text-primary">
          {t(m.state === "finished" ? "pools.score.each" : "pools.score.eachNow")}
          <ChevronRight aria-hidden className="h-4 w-4" />
        </p>
      ) : null}
    </>
  );
  return (
    <Card as="div" className="overflow-hidden" data-testid="pool-match" data-state={m.state}>
      {told ? (
        <Link
          to="/polla/$id/$fixtureId"
          params={{ id: String(poolId), fixtureId: String(m.fixture_id) }}
          className="block p-3.5 transition-colors hover:bg-elevated/40 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-inset focus-visible:ring-ring"
        >
          {body}
        </Link>
      ) : (
        <div className="p-3.5">{body}</div>
      )}
    </Card>
  );
}

export function ScoreCard({
  m,
  poolId,
  onLate,
}: {
  m: PoolMatch;
  poolId: number;
  /** It started while the reader was at it: the page as it is now. */
  onLate: () => void;
}) {
  return m.state === "ahead" ? <Ahead m={m} onLate={onLate} /> : <Closed m={m} poolId={poolId} />;
}

/**
 * Inicio's line of «La polla» (UX-563): only while a score is missing in the next days, and until when the first is taken. Nothing in the
 * pause a reader asked for, and nothing if it could not be read: it is an extra, never a gap.
 */
import { useQuery } from "@tanstack/react-query";
import { Link } from "@tanstack/react-router";
import { ChevronRight, Medal } from "lucide-react";
import { live } from "@/lib/api/v1/queries";
import type { PoolMissing } from "@/lib/api/v1/types_pools";
import { useAuth } from "@/lib/auth/AuthProvider";
import { Card } from "@/product/shared/States";
import { whenCloses } from "./model";
import { t } from "./text";

export function HomePoolView({ m }: { m: PoolMissing }) {
  return (
    <Card as="div" className="overflow-hidden" data-testid="home-pool">
      <Link
        to="/polla/$id"
        params={{ id: String(m.pool_id) }}
        className="flex items-center gap-3 px-4 py-3 transition-colors hover:bg-elevated/50 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-inset focus-visible:ring-ring"
      >
        <span
          aria-hidden
          className="grid h-10 w-10 shrink-0 place-items-center rounded-full bg-elevated text-primary"
        >
          <Medal className="h-5 w-5" />
        </span>
        <span className="min-w-0 flex-1">
          <span className="block text-sm font-semibold leading-snug">
            {t("pools.home.title", { count: m.count })}
          </span>
          <span className="block text-caption text-muted-foreground">
            {t(m.count === 1 ? "pools.home.only" : "pools.home.first", {
              when: whenCloses(m.first_at),
            })}
          </span>
        </span>
        <ChevronRight aria-hidden className="h-4 w-4 shrink-0 text-primary" />
      </Link>
    </Card>
  );
}

export function HomePool() {
  const until = useAuth().user?.wellbeing?.paused_until;
  const paused = until ? Date.parse(until) > Date.now() : false;
  const query = useQuery({ ...live.pools, enabled: !paused, retry: false });
  const m = paused ? null : query.data?.data?.missing;
  return m ? <HomePoolView m={m} /> : null;
}

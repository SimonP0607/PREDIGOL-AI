/**
 * Inicio's line of «La polla» (UX-563): only while a score is missing in the next days, and until when the first is taken. Nothing in the
 * pause a reader asked for, and nothing if it could not be read: it is an extra, never a gap.
 */
import { useQuery } from "@tanstack/react-query";
import { Medal } from "lucide-react";
import { live } from "@/lib/api/v1/queries";
import type { PoolMissing } from "@/lib/api/v1/types_pools";
import { useAuth } from "@/lib/auth/AuthProvider";
import { HomeLine } from "@/product/home/HomeLine";
import { whenCloses } from "./model";
import { t } from "./text";

export function HomePoolView({ m }: { m: PoolMissing }) {
  return (
    <HomeLine
      to="/polla/$id"
      params={{ id: String(m.pool_id) }}
      testId="home-pool"
      lead={
        <span
          aria-hidden
          className="grid h-10 w-10 place-items-center rounded-full bg-elevated text-primary"
        >
          <Medal className="h-5 w-5" />
        </span>
      }
      title={t("pools.home.title", { count: m.count })}
      sub={t(m.count === 1 ? "pools.home.only" : "pools.home.first", {
        when: whenCloses(m.first_at),
      })}
    />
  );
}

export function HomePool() {
  const until = useAuth().user?.wellbeing?.paused_until;
  const paused = until ? Date.parse(until) > Date.now() : false;
  const query = useQuery({ ...live.pools, enabled: !paused, retry: false });
  const m = paused ? null : query.data?.data?.missing;
  return m ? <HomePoolView m={m} /> : null;
}

/** The structured reading of a match, loaded for the signed-in view (a reader's, or the Admin Console's preview). */
import { useMemo } from "react";
import { useQuery } from "@tanstack/react-query";
import { live } from "@/lib/api/v1/queries";
import { usePreviewParam } from "@/lib/auth/AuthProvider";
import type { Envelope } from "@/lib/api/v1/types";
import type { MatchReading } from "@/lib/api/v1/types_reading";
import type { MatchCtx } from "@/product/match/context";
import { inItsCountry } from "./text";

export type ReadingLoad =
  | { status: "pending" }
  | { status: "error"; error: unknown; retry?: () => void }
  | { status: "success"; envelope: Envelope<MatchReading | null> };

/**
 * The reading of the page's match. Its opening fact names the competition as the provider does; the page knows the competition's
 * country, and with it the fact is written with the name the header shows (UX-399: «Copa del Emir», not «Emir Cup»).
 */
export function useReading(
  ctx: Pick<MatchCtx, "fixtureId"> & { match?: Pick<MatchCtx["match"], "competition"> },
): ReadingLoad {
  const preview = usePreviewParam();
  const q = useQuery(live.matchReading(ctx.fixtureId, preview));
  const country = ctx.match?.competition.country ?? null;
  const envelope = useMemo(() => {
    const got = q.data;
    if (!got || !got.data) return got;
    const data = inItsCountry(got.data, country);
    return data === got.data ? got : { ...got, data };
  }, [q.data, country]);
  if (q.isPending) return { status: "pending" };
  if (q.isError) return { status: "error", error: q.error, retry: () => void q.refetch() };
  return { status: "success", envelope: envelope ?? q.data };
}

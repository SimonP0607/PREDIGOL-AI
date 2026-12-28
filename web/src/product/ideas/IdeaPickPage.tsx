/**
 * A pick of a match's reading, by its number (UX-581): the owner's alone until he decides that readers see them. The list brings the next
 * two days and the last 36 hours; the match's own answer, the names of the other picks this one is tied to.
 */
import { useQuery } from "@tanstack/react-query";
import { Loading } from "@/components/system/Loading";
import { LiveApiError } from "@/lib/api/v1/client";
import { live } from "@/lib/api/v1/queries";
import { useAuth } from "@/lib/auth/AuthProvider";
import { t } from "@/lib/i18n";
import { EmptyState, ErrorState, SkeletonBlock } from "@/product/shared/States";
import { IdeaView } from "./IdeaView";
import { ideaPick } from "./model";

export function IdeaPickPage({ id }: { id: number }) {
  const owner = useAuth().showAdmin;
  const q = useQuery({ ...live.ideaPicks, enabled: owner });
  const pick = ideaPick(q.data?.data, id);
  const match = useQuery({
    ...live.matchIdeaPicks(pick?.match.fixture_id ?? 0),
    enabled: owner && pick !== null && pick.related.items.length > 0,
  });
  if (owner && q.isPending)
    return (
      <Loading className="space-y-5">
        <SkeletonBlock className="h-72" />
        <SkeletonBlock className="h-64" />
      </Loading>
    );
  if (owner && q.isError && !(q.error instanceof LiveApiError && q.error.status === 404))
    return <ErrorState page error={q.error} onRetry={() => void q.refetch()} />;
  if (!owner || !pick)
    return (
      <EmptyState page title={t("picks.detail.missing")} body={t("picks.detail.missingBody")} />
    );
  const studied = q.data?.data.studied?.items.some((p) => p.id === id) ?? false;
  return <IdeaView pick={pick} match={match.data?.data ?? null} studied={studied} />;
}

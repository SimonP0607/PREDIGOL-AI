/**
 * A pick of a match's reading, by its number (UX-581): the owner's alone until he decides that readers see them. The answer is its match's,
 * so it names the other picks this one is tied to.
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
  const q = useQuery({ ...live.ideaPick(id), enabled: owner });
  const match = q.data?.data ?? null;
  const pick = ideaPick(match, id);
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
  const studied = match?.studied?.items.some((p) => p.id === id) ?? false;
  return <IdeaView pick={pick} match={match} studied={studied} />;
}

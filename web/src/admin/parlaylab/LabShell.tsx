/**
 * What every view of the laboratory shares: the section that asks for its own data and says plainly when it is loading, when the
 * owner may not see it (403), when it failed (with «Reintentar») and when the laboratory has nothing yet - never a made-up figure.
 */
import type { ReactNode } from "react";
import type { UseQueryResult } from "@tanstack/react-query";
import { FlaskConical } from "lucide-react";
import { Panel, EmptyState } from "@/components/primitives/Panel";
import { ApiErrorNotice } from "@/components/system/LiveState";
import { LiveApiError } from "@/lib/api/v1/client";
import type { Envelope } from "@/lib/api/v1/types";
import { SkeletonBlock } from "@/product/shared/States";
import { t } from "./labText";
import { isEmpty, noDataReason } from "./labFormat";
import type { LabNoData } from "@/lib/api/v1/types_parlaylab";

interface Base {
  available: boolean;
  no_data?: LabNoData | string | null;
  reason?: string | null;
}

export function LabEmpty({ reason }: { reason: string | null }) {
  return (
    <div data-testid="lab-empty">
      <EmptyState
        icon={<FlaskConical aria-hidden className="h-5 w-5" />}
        title={t("parlaylab.empty.title")}
        description={
          reason
            ? `${t("parlaylab.empty.body")} ${t("parlaylab.empty.reason", { reason })}`
            : t("parlaylab.empty.body")
        }
      />
    </div>
  );
}

/** The query's four states around `children`, which gets the data only when there is some. */
export function LabQuery<T extends Base>({
  query,
  children,
  skeleton = "h-40",
  emptyWhen = isEmpty,
}: {
  query: UseQueryResult<Envelope<T>, Error>;
  children: (d: T) => ReactNode;
  skeleton?: string;
  emptyWhen?: (d: T | undefined) => boolean;
}) {
  if (query.isPending) return <SkeletonBlock className={`${skeleton} rounded-md`} />;
  if (query.isError) {
    if (query.error instanceof LiveApiError && query.error.status === 403)
      return (
        <div data-testid="lab-forbidden" role="alert" className="text-sm text-muted-foreground">
          {t("parlaylab.forbidden")}
        </div>
      );
    return (
      <ApiErrorNotice
        error={query.error}
        onRetry={() => void query.refetch()}
        retrying={query.isFetching}
      />
    );
  }
  const d = query.data.data;
  if (emptyWhen(d)) return <LabEmpty reason={noDataReason(d?.no_data, d?.reason)} />;
  return <>{children(d)}</>;
}

export function LabPanel({
  title,
  subtitle,
  children,
  testId,
}: {
  title: string;
  subtitle?: string | undefined;
  children: ReactNode;
  testId?: string | undefined;
}) {
  return (
    <div data-testid={testId}>
      <Panel title={title} {...(subtitle ? { subtitle } : {})} bodyClassName="p-4">
        {children}
      </Panel>
    </div>
  );
}

/**
 * «En vivo ahora» (UX-506): what is in play, once and in one list - the matches with a reason to look at them now first, each with its sentence
 * (they were a block of their own, «Partidos relevantes»), then the others; both in the order GET /home gives them. A match of the
 * reader's is in «Tus partidos» already and is left out. With nothing in play the block stays out; it is the one that tells when
 * GET /home cannot be read.
 */
import type { UseQueryResult } from "@tanstack/react-query";
import { Radio } from "lucide-react";
import { Loading } from "@/components/system/Loading";
import { cn } from "@/lib/utils";
import { t } from "@/lib/i18n";
import type { Envelope } from "@/lib/api/v1/types";
import type { Home, HomeRelevant } from "@/lib/api/v1/types_product";
import { Card, ErrorState, SectionHeader, SkeletonBlock } from "@/product/shared/States";
import { useFold } from "./fold";
import { LiveRow } from "./HomeStakes";
import { lineOf } from "./line";
import { Rows } from "./TodayBlocks";

export type HomeQuery = UseQueryResult<Envelope<Home>>;

/** The list, whole, and what a phone keeps of it before «Ver N más» (plan de Inicio, 4.1). */
const SHOWN = 6;
const PHONE = 3;

type InPlay = Pick<HomeRelevant, "match" | "reasons" | "analysis" | "analysis_en">;

/** The matches in play the block shows: with a reason first, none that `hide` has. */
export function inPlayNow(home: Home, hide: ReadonlySet<number>): InPlay[] {
  const flagged: InPlay[] = home.relevant?.data ?? [];
  const others: InPlay[] = home.live.data.map((match) => ({ match, reasons: [] }));
  return [...flagged, ...others].filter((x) => !hide.has(x.match.fixture_id)).slice(0, SHOWN);
}

function Heading() {
  return (
    <SectionHeader
      title={t("home.live.title")}
      icon={<Radio aria-hidden className="h-4 w-4 shrink-0 text-primary" />}
      action={{ label: t("common.seeAll"), to: "/live" }}
    />
  );
}

export function LiveBlock({
  query,
  hide,
}: {
  query: HomeQuery;
  /** The matches «Tus partidos» already shows, live too. */
  hide: ReadonlySet<number>;
}) {
  const home = query.data?.data;
  const rows = home ? inPlayNow(home, hide) : [];
  const fold = useFold(rows.length, PHONE);
  if (!home) {
    return (
      <section data-testid="home-live">
        <Heading />
        {query.isError ? (
          <Card className="mt-3">
            <ErrorState error={query.error} onRetry={() => void query.refetch()} />
          </Card>
        ) : (
          <Loading className="mt-3">
            <SkeletonBlock className="h-24 rounded-xl" />
          </Loading>
        )}
      </section>
    );
  }
  if (rows.length === 0) return null;
  return (
    <section data-testid="home-live">
      <Heading />
      <Rows count={rows.length} testId="live-list" className="mt-3">
        {rows.map((x, i) => (
          <li key={x.match.fixture_id} className={cn("bg-card", fold.row(i))}>
            <LiveRow m={x.match} reasons={x.reasons} analysis={lineOf(x.analysis, x.analysis_en)} />
          </li>
        ))}
      </Rows>
      {fold.more}
    </section>
  );
}

/**
 * Cuotas (plan Cuotas, UX-069): the explorer by families for every reader. The page of always (`OddsPage`, fed by `/odds/best`)
 * was retired with that endpoint (PM-13-07, UX-232), and `odds_explorer` (FBI_ODDS_EXPLORER, in GET /auth/me) no longer decides
 * anything here. The explorer is its own chunk, loaded when the route opens.
 */
import { lazy, Suspense } from "react";
import { useNavigate, useSearch } from "@tanstack/react-router";
import { Segmented } from "@/components/ui/segmented";
import { t } from "@/lib/i18n";
import { useAuth } from "@/lib/auth/AuthProvider";
import { OddsStatusChip } from "./OddsStatusChip";
import { SkeletonCards } from "@/product/shared/States";
import type { DayKey } from "./explorer/model";

const ExplorerScreen = lazy(() =>
  import("./ExplorerScreen").then((m) => ({ default: m.ExplorerScreen })),
);

const ByMatchScreen = lazy(() =>
  import("./byMatch/ByMatchScreen").then((m) => ({ default: m.ByMatchScreen })),
);

export function OddsScreen() {
  const user = useAuth().user;
  // The chip draws nothing unless the API says the status page is open (FBI_ODDS_STATUS) and has a reading to report.
  const statusChip = <OddsStatusChip />;
  if (user?.odds_by_match !== true)
    return (
      <Suspense fallback={<SkeletonCards count={4} />}>
        <ExplorerScreen statusChip={statusChip} />
      </Suspense>
    );
  return <TwoViews statusChip={statusChip} />;
}

type View = "partido" | "mercado";

/**
 * Cuotas with its two views (plan maestro unificado, UX-141): «Por partido» (sheets C01, C06), the default, and «Por mercado»,
 * the explorer by families as it was. The view lives in the URL (`v=mercado`), so a link and the back button keep it.
 */
function TwoViews({ statusChip }: { statusChip: React.ReactNode }) {
  const search = useSearch({ strict: false }) as Record<string, unknown>;
  const navigate = useNavigate();
  const view: View = search["v"] === "mercado" ? "mercado" : "partido";
  // «Hoy · Mañana · Pasado mañana» lives in the URL too (`h`, AP-C01): the same key as the explorer's, so the day survives the
  // switch between the two views.
  const day: DayKey =
    search["h"] === "tomorrow" || search["h"] === "day_after" ? search["h"] : "today";
  const modeSwitch = (
    <Segmented
      label={t("odds.byMatch.mode.label")}
      value={view}
      testId="odds-view"
      guide="odds-view"
      onChange={(next: View) =>
        void navigate({
          to: "/odds",
          search: {
            ...(next === "mercado" ? { v: "mercado" } : {}),
            ...(day !== "today" ? { h: day } : {}),
          },
          resetScroll: false,
        })
      }
      options={[
        { value: "partido", label: t("odds.byMatch.mode.byMatch") },
        { value: "mercado", label: t("odds.byMatch.mode.byMarket") },
      ]}
    />
  );
  return (
    <>
      <Suspense fallback={<SkeletonCards count={4} />}>
        {view === "mercado" ? (
          <ExplorerScreen modeSwitch={modeSwitch} statusChip={statusChip} />
        ) : (
          <ByMatchScreen
            modeSwitch={modeSwitch}
            statusChip={statusChip}
            day={day}
            onDay={(next) =>
              void navigate({
                to: "/odds",
                search: next === "today" ? {} : { h: next },
                resetScroll: false,
              })
            }
          />
        )}
      </Suspense>
    </>
  );
}

/**
 * The state of the prices, one glance from Cuotas' title (sheets C01 and C06): «Precios al día · hace 3 min · 12 de 14
 * partidos», a link to «Estado de los precios». It reads the same GET /odds/status the page reads and exists only while the
 * API says the page does (FBI_ODDS_STATUS in /auth/me): with no answer, an error or no reading yet it draws nothing and
 * never a made-up freshness.
 */
import { useQuery } from "@tanstack/react-query";
import { Link } from "@tanstack/react-router";
import { ChevronRight, CircleCheck, TriangleAlert } from "lucide-react";
import { live } from "@/lib/api/v1/queries";
import type { OddsStatus } from "@/lib/api/v1/types_odds_explorer";
import { useAuth } from "@/lib/auth/AuthProvider";
import { t } from "@/lib/i18n";
import { formatRelative } from "@/lib/time";
import { useHold } from "@/lib/useHold";
import { cn } from "@/lib/utils";
import { totals } from "./OddsStatusPage";

/** What the chip says, or null when there is nothing true to say yet (no reading, no priced match). */
export function chipView(
  data: OddsStatus | undefined,
): { late: boolean; when: string; priced: number; fixtures: number } | null {
  if (!data?.last_read_at) return null;
  const sum = totals(data);
  if (sum.priced === 0) return null;
  return {
    late: sum.late > 0,
    when: formatRelative(data.last_read_at),
    priced: sum.priced,
    fixtures: sum.fixtures,
  };
}

type ChipView = NonNullable<ReturnType<typeof chipView>>;

const CHIP =
  "relative inline-flex min-h-9 max-w-full items-center gap-2 rounded-full border px-3 py-1.5 text-[0.8125rem] font-semibold";

function Words({ view }: { view: ChipView }) {
  return (
    // one line high: with no room for the age beside the state (a folded phone) the age goes whole, never «hace …» (UX-492)
    <span className="flex h-5 min-w-0 flex-wrap overflow-hidden leading-5">
      <span className="max-w-full truncate">
        {t(view.late ? "odds.status.someLate" : "odds.status.upToDate")}
      </span>
      <span className="numeric whitespace-pre font-medium text-muted-foreground">
        {" · "}
        {view.when}
        {/* on a phone it does not fit: one tap away, in the page this opens (lámina C01) */}
        <span className="hidden sm:inline">
          {" · "}
          {t("odds.status.chipOf", { n: view.priced, total: view.fixtures })}
        </span>
      </span>
    </span>
  );
}

/** Its outline while the status is asked for, as wide as a usual day's words: the title beside it breaks its lines by that width. */
function Outline() {
  const usual: ChipView = {
    late: false,
    when: formatRelative(new Date(Date.now() - 20 * 60_000).toISOString()),
    priced: 100,
    fixtures: 100,
  };
  return (
    <span
      aria-hidden
      className={cn(CHIP, "animate-pulse border-transparent bg-elevated [&>*]:invisible")}
    >
      <CircleCheck className="h-4 w-4 shrink-0" />
      <Words view={usual} />
      <ChevronRight className="h-4 w-4 shrink-0" />
    </span>
  );
}

export function OddsStatusChip() {
  const open = useAuth().user?.odds_status === true;
  const q = useQuery({ ...live.oddsStatus, enabled: open, refetchInterval: 60_000 });
  const view = open && q.data?.data ? chipView(q.data.data) : null;
  // on a phone it has a line of its own over the markets: its place is there from the start (UX-488)
  const asking = useHold(open && q.isPending);
  if (asking) return <Outline />;
  if (!view) return null;
  const Icon = view.late ? TriangleAlert : CircleCheck;
  return (
    <Link
      to="/odds/status"
      data-testid="odds-status-chip"
      data-state={view.late ? "late" : "ok"}
      className={cn(
        "tap-y transition-colors",
        CHIP,
        view.late
          ? "border-warning/40 bg-warning-soft text-warning hover:bg-warning-soft/70"
          : "border-positive/40 bg-positive-soft text-foreground hover:bg-positive-soft/70",
      )}
    >
      <Icon aria-hidden className={cn("h-4 w-4 shrink-0", !view.late && "text-positive")} />
      <Words view={view} />
      <ChevronRight aria-hidden className="h-4 w-4 shrink-0 text-muted-foreground" />
    </Link>
  );
}

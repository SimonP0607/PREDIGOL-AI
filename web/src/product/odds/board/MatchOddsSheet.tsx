/** Every price of a match over the list (UX-514): from the bottom on a phone, at the side on a wide screen, with the way to the match. */
import { useState } from "react";
import { Link } from "@tanstack/react-router";
import { ChevronRight } from "lucide-react";
import { t } from "../oddsText";
import { formatKickoff } from "@/lib/time";
import { cn } from "@/lib/utils";
import { CompetitionName } from "@/components/football/Logos";
import { Versus } from "@/components/football/TeamInline";
import { Sheet, SheetContent, SheetDescription, SheetTitle } from "@/components/ui/sheet";
import type { Places } from "@/product/houses/places";
import { MatchOdds, type MatchTab } from "./MatchOdds";
import type { OddsLine } from "./model";

export function MatchOddsSheet({
  line,
  market,
  period,
  wide,
  mine,
  onClose,
}: {
  line: OddsLine;
  /** The market of the list it was opened from. */
  market: string;
  period: string;
  wide: boolean;
  /** «Las mías» was on in the list: the match goes on with it (UX-568). */
  mine: Places | null;
  onClose: () => void;
}) {
  const [tab, setTab] = useState<MatchTab>("odds");
  const [on, setOn] = useState(market);
  return (
    <Sheet open onOpenChange={(open) => (open ? undefined : onClose())}>
      <SheetContent
        side={wide ? "right" : "bottom"}
        closeLabel={t("common.close")}
        data-testid="odds-match-sheet"
        className={cn(
          "flex flex-col gap-4 overflow-y-auto",
          wide
            ? "w-full px-5 py-5 sm:max-w-lg"
            : "max-h-[92dvh] px-4 pb-[calc(1.25rem+env(safe-area-inset-bottom))] pt-5",
        )}
      >
        <div className="space-y-1 pr-10">
          <SheetTitle className="text-subheading">
            <Versus home={line.home} away={line.away} size={18} />
          </SheetTitle>
          <div className="flex flex-wrap items-center gap-x-3">
            <SheetDescription className="text-caption text-muted-foreground">
              <CompetitionName competition={line.competition} />
              <span className="whitespace-nowrap"> · {formatKickoff(line.kickoff_at)}</span>
            </SheetDescription>
            <Link
              to="/matches/$fixtureId"
              params={{ fixtureId: String(line.id) }}
              data-testid="odds-match-page"
              className="tap-y relative inline-flex min-h-8 items-center gap-0.5 text-sm font-semibold text-primary hover:underline focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
            >
              {t("oddspage.seeMatch")}
              <ChevronRight aria-hidden className="h-4 w-4" />
            </Link>
          </div>
        </div>
        <MatchOdds
          match={line}
          market={on}
          period={period}
          tab={tab}
          onTab={setTab}
          onMarket={setOn}
          mine={mine}
        />
      </SheetContent>
    </Sheet>
  );
}

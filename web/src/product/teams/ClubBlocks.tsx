/**
 * The blocks of lámina 11 that contract C-09 brings to a club's profile (UX-350): «Bajas y sancionados» for the next match and the
 * leagues it has won. Nothing is guessed: without a report there is no block, and what the provider does not say is not said.
 */
import { Link } from "@tanstack/react-router";
import { ChevronRight } from "lucide-react";
import { t as translate } from "@/lib/i18n";
import { formatRelative } from "@/lib/time";
import { StatePill, type AbsenceState } from "@/product/players/SquadTable";
import { Card } from "@/product/shared/States";
import { isMissing } from "@/lib/api/v1/types_intelligence";
import type { ClubExtras } from "./clubProfile";
import { positionKey } from "./playerTabs";
import { t as tp } from "./profileText";
import { t } from "./teamTableText";
import { useOfWomen } from "@/product/shared/Women";

type Absence = NonNullable<ClubExtras["report"]>["absences"][number];

/** His position and who says it, when it is not the provider's report (that one is named once, under the list). */
function about(a: Absence, her: (text: string) => string): string {
  const position = positionKey(a.position);
  return [
    position ? her(tp(`playerprofile.position.${position}`)) : null,
    ...(a.basis === "proveedor"
      ? []
      : [t(`teamtable.basis.${a.basis}`), a.source, formatRelative(a.known_at)]),
  ]
    .filter(Boolean)
    .join(" · ");
}

function Row({ a }: { a: Absence }) {
  const by = about(a, useOfWomen());
  const body = (
    <>
      <span className="min-w-0 flex-1">
        <span className="block break-words text-sm font-semibold">{a.name}</span>
        {by ? <span className="block text-caption text-muted-foreground">{by}</span> : null}
      </span>
      <StatePill state={a.status as AbsenceState} />
    </>
  );
  return (
    <li data-testid="club-absence">
      {isMissing(a.player_id) ? (
        <span className="flex min-h-11 items-center gap-3 py-2">{body}</span>
      ) : (
        <Link
          to="/players/$playerId"
          params={{ playerId: String(a.player_id) }}
          className="flex min-h-11 items-center gap-3 py-2 hover:text-primary"
        >
          {body}
          <ChevronRight aria-hidden className="h-4 w-4 shrink-0 text-subtle-foreground" />
        </Link>
      )}
    </li>
  );
}

export function ClubAbsences({ report }: { report: NonNullable<ClubExtras["report"]> }) {
  const { absences, checkedAt } = report;
  const her = useOfWomen();
  return (
    <>
      <Card className="px-4 py-1 sm:px-5">
        {absences.length === 0 ? (
          // an empty report is not a whole squad: the page of the match says it so, and many leagues have no report at all (UX-558)
          <p className="py-3 text-sm text-muted-foreground">
            {translate("common.sectionCode.no_absences_report")}
          </p>
        ) : (
          <ul className="divide-y divide-border">
            {absences.map((a) => (
              <Row key={a.name} a={a} />
            ))}
          </ul>
        )}
      </Card>
      {checkedAt || absences.length > 0 ? (
        <p className="px-1 text-caption text-muted-foreground">
          {[
            checkedAt ? t("teamtable.absences.source", { when: formatRelative(checkedAt) }) : null,
            // his page says why when the provider does; a press report has no reason to show
            absences.some((a) => a.basis === "proveedor")
              ? her(t("teamtable.absences.hint"))
              : null,
          ]
            .filter(Boolean)
            .join(" ")}
        </p>
      ) : null}
    </>
  );
}

export function LeaguesWon({ leagues }: { leagues: ClubExtras["leagues"] }) {
  return (
    <>
      <Card className="divide-y divide-border px-4 py-1 sm:px-5">
        {leagues.map((l) => (
          <div key={l.id} className="flex items-center gap-3 py-3" data-testid="club-league">
            <span className="min-w-0 flex-1">
              <span className="block text-sm font-semibold">{l.name}</span>
              <span className="numeric block text-caption text-muted-foreground">
                {l.seasons.join(", ")}
              </span>
            </span>
            <span className="numeric shrink-0 font-display text-xl font-bold">
              {l.seasons.length}
            </span>
          </div>
        ))}
      </Card>
      <p className="px-1 text-caption text-muted-foreground">{t("teamtable.honours.note")}</p>
    </>
  );
}

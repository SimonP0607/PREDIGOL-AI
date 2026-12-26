/**
 * DESCANSO Y PRÓXIMOS PARTIDOS (plan F4; UX-505, the owner's review of 25-dic) - how much each team rested before this match and what it
 * plays after it, in EVERY competition it plays and not only the one of this match: a cup tie or a continental night three days ago
 * weighs on the legs as much as a league match does, and PrediGol follows only some of those competitions.
 *
 * Each team in a card of four lines. What it played before is in «Resultados», so here are only the matches of a competition PrediGol
 * does not follow. When the list of a team is not whole its rest is «como máximo», its matches «al menos», and a sentence says why;
 * when it is whole there is nothing to say of the list.
 *
 * It is context: days and matches, no price, no probability and no pick. Whether users see the block at all is the owner's decision
 * (the API answers `not_available` until then, and the block renders nothing for them); the Admin Console's preview sees it either way.
 */
import { useId, type ReactNode } from "react";
import { useQuery } from "@tanstack/react-query";
import { CalendarDays } from "lucide-react";
import { cn } from "@/lib/utils";
import { t } from "@/lib/i18n";
import { formatDate } from "@/lib/time";
import { live } from "@/lib/api/v1/queries";
import { usePreviewParam } from "@/lib/auth/AuthProvider";
import type { CalendarMatch, TeamCalendar } from "@/lib/api/v1/types_calendar";
import { TeamLogo } from "@/components/football/Logos";
import { ShadowBadge } from "@/product/shared/Bits";
import { ErrorState, LoadingBlock } from "@/product/shared/States";
import type { MatchCtx } from "./context";
import {
  CALENDAR_ID,
  calendarScreen,
  distanceText,
  fortnightText,
  incompleteNote,
  matchTitle,
  opponentText,
  outsideText,
  restText,
  type CalendarLoad,
} from "./calendar";

/**
 * A match of a team, in a line: the rival and where, its competition when it is not the one of the page's match and, for one played, the
 * score; how far from the page's match.
 */
function MatchRow({
  match,
  ahead,
  competition,
}: {
  match: CalendarMatch;
  ahead: boolean;
  competition: string | null;
}) {
  const rival = opponentText(match);
  return (
    <li
      data-testid={ahead ? "calendar-upcoming" : "calendar-recent"}
      data-followed={match.followed ? "true" : "false"}
      className="flex items-baseline justify-between gap-3 py-1 text-sm"
      title={formatDate(match.kickoff_at)}
    >
      <span className="min-w-0 break-words">
        {rival || matchTitle(match)}{" "}
        {match.result ? (
          <span data-testid="calendar-result" className="numeric font-semibold">
            {match.result}{" "}
          </span>
        ) : null}
        {rival && match.competition !== competition ? (
          <span className="text-caption text-subtle-foreground">{match.competition}</span>
        ) : null}
      </span>
      <span className="numeric shrink-0 text-caption text-muted-foreground">
        {distanceText(match, ahead)}
      </span>
    </li>
  );
}

function SideView({
  side,
  which,
  logo,
  competition,
}: {
  side: TeamCalendar;
  which: "home" | "away";
  logo: string | null | undefined;
  competition: string | null;
}) {
  const outside = outsideText(side);
  const note = incompleteNote(side);
  // the ones PrediGol follows are in «Resultados», a line each (UX-505); here, only a match played where it does not look
  const elsewhere = side.recent.filter((m) => !m.followed);
  return (
    <section
      data-testid="calendar-side"
      data-side={which}
      data-complete={side.complete ? "true" : "false"}
      className="min-w-0 space-y-1.5 rounded-lg border border-border/70 bg-elevated/40 px-3 py-2.5"
    >
      <header className="flex flex-wrap items-center justify-between gap-x-3 gap-y-0.5">
        <h3 className="flex min-w-0 items-center gap-2 text-sm font-semibold">
          <TeamLogo src={logo} name={side.team} size={24} />
          <span className="min-w-0 break-words">{side.team}</span>
        </h3>
        <span data-testid="calendar-rest" className="text-sm font-semibold">
          {restText(side)}
        </span>
      </header>
      <p data-testid="calendar-fortnight" className="text-caption text-muted-foreground">
        {fortnightText(side)}
        {outside ? ` · ${outside}` : null}
      </p>
      {elsewhere.length > 0 ? (
        <Group title={t("match.calendar.playedTitle")}>
          {elsewhere.map((m) => (
            <MatchRow
              key={m.provider_fixture_id}
              match={m}
              ahead={false}
              competition={competition}
            />
          ))}
        </Group>
      ) : null}
      {side.upcoming.length === 0 ? (
        <p className="text-caption text-subtle-foreground" data-testid="calendar-next-none">
          {side.complete ? t("match.calendar.nextNone") : t("match.calendar.nextNoneUnknown")}
        </p>
      ) : (
        <Group title={t("match.calendar.nextTitle")}>
          {side.upcoming.map((m) => (
            <MatchRow key={m.provider_fixture_id} match={m} ahead competition={competition} />
          ))}
        </Group>
      )}
      {note ? (
        <p data-testid="calendar-note" className="text-caption leading-snug text-subtle-foreground">
          {note}
        </p>
      ) : null}
    </section>
  );
}

function Group({ title, children }: { title: string; children: ReactNode }) {
  return (
    <div>
      <h4 className="text-caption font-semibold text-muted-foreground">{title}</h4>
      <ul className="divide-y divide-border/60">{children}</ul>
    </div>
  );
}

// ── the block ───────────────────────────────────────────────────────────────

/**
 * The block from an answer of the API. Apart from the query so that it can be rendered from a fixture: `preview` is
 * the Admin Console's shadow preview, the only view that sees the states a user is spared (loading, error, nothing yet).
 */
export function CalendarView({
  load,
  preview,
  crests,
  competition = null,
}: {
  load: CalendarLoad;
  preview: boolean;
  /** The competition of the page's match: a match of another one says which. */
  competition?: string | null | undefined;
  crests?: { home: string | null | undefined; away: string | null | undefined } | undefined;
}) {
  const titleId = useId();
  const screen = calendarScreen(load, preview);
  if (screen.kind === "nothing") return null;
  return (
    <section
      id={CALENDAR_ID}
      aria-labelledby={titleId}
      data-testid="calendar-block"
      data-screen={screen.kind}
      data-preview={preview ? "true" : "false"}
      className={cn(
        "min-w-0 scroll-mt-20 rounded-xl border border-border bg-card",
        preview && "border-info/40",
      )}
    >
      <header className="flex min-h-11 items-center justify-between gap-3 px-4 pt-3">
        <h2
          id={titleId}
          className="flex min-w-0 items-center gap-2 font-display text-[0.95rem] font-semibold tracking-tight"
        >
          <CalendarDays aria-hidden className="h-4 w-4 shrink-0 text-muted-foreground" />
          <span className="min-w-0 break-words leading-tight">{t("match.calendar.title")}</span>
        </h2>
        {preview ? <ShadowBadge compact /> : null}
      </header>
      <div className="space-y-3 px-4 pb-4 pt-2">
        {screen.kind === "loading" ? <LoadingBlock className="h-40" /> : null}
        {screen.kind === "error" ? (
          <ErrorState error={screen.error} onRetry={screen.retry} className="py-5" />
        ) : null}
        {screen.kind === "none" ? (
          <p className="text-sm text-muted-foreground" data-empty-state data-testid="calendar-none">
            {t("match.note.notAvailable")}
          </p>
        ) : null}
        {screen.kind === "calendar" ? (
          <div className="grid items-start gap-3 md:grid-cols-2" data-testid="calendar-sides">
            <SideView
              side={screen.data.home}
              which="home"
              logo={crests?.home}
              competition={competition}
            />
            <SideView
              side={screen.data.away}
              which="away"
              logo={crests?.away}
              competition={competition}
            />
          </div>
        ) : null}
      </div>
    </section>
  );
}

/** The Resumen's block: loads the calendar for the signed-in view (a user's, or the Admin Console's preview). */
export function CalendarBlock({ ctx }: { ctx: MatchCtx }) {
  const shadow = usePreviewParam();
  const q = useQuery(live.matchCalendar(ctx.fixtureId, shadow));
  const load: CalendarLoad = q.isPending
    ? { status: "pending" }
    : q.isError
      ? { status: "error", error: q.error, retry: () => void q.refetch() }
      : { status: "success", envelope: q.data };
  return (
    <CalendarView
      load={load}
      preview={shadow === "shadow"}
      crests={{ home: ctx.match.home.logo_url, away: ctx.match.away.logo_url }}
      competition={ctx.match.competition.name}
    />
  );
}

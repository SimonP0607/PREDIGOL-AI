/**
 * «Antes del partido» in the Resumen (UX-505, the owner's review of 25-dic, module 3): what a reader wants to know of a match before it
 * starts, a line each - who is missing, how the two did against each other, how long they rested, the referee and the line-ups -, and
 * a tap on a line opens the whole of it where it lives (Alineaciones, Estadísticas). Those five blocks took five screens of a phone in
 * the tab that is called Resumen, and two of them were also in their own tab.
 *
 * Nothing is computed here: the figures are the ones each block shows. A line with nothing to say is not there, and with none the card
 * is not drawn.
 */
import type { ReactNode } from "react";
import { useQuery } from "@tanstack/react-query";
import { CalendarDays, ChevronRight, Shirt, Swords, UserRound, UserX } from "lucide-react";
import { Loading } from "@/components/system/Loading";
import type { Absence, Side } from "@/lib/api/v1/types_center";
import type { TeamCalendar } from "@/lib/api/v1/types_calendar";
import { live } from "@/lib/api/v1/queries";
import { usePmReaderSwitches, usePreviewParam } from "@/lib/auth/AuthProvider";
import { t } from "@/lib/i18n";
import { formatDateYear, formatDay } from "@/lib/time";
import { ErrorState, SkeletonBlock } from "@/product/shared/States";
import { HOLIDAY } from "@/product/reading/figuresModel";
import { whole } from "@/product/shared/whole";
import { daysText } from "./calendar";
import { hasTab, type MatchCtx, type TabKey } from "./context";
import { beforeThisMatch } from "./ContextBlocks";
import { absenceKind, h2hSummary, keyAbsences } from "./model";
import { figureNumber, refereeToShow } from "./refereeFigures";
import { Block } from "./ui";

/** The absent named in a line; the rest are counted. */
const NAMED = 2;

interface Fact {
  key: "absences" | "h2h" | "rest" | "referee" | "lineups";
  icon: ReactNode;
  lines: readonly string[];
  /** Where the whole of it is, and the block of that tab. */
  tab: TabKey;
}

/** «Joao Gomes, L. Goretzka y 2 más»: the ones that weigh most first, as in their block. */
export function namesOf(rows: readonly Absence[], key: ReadonlyMap<Absence, unknown>): string {
  const names = [...rows]
    .sort(
      (a, b) =>
        Number(key.has(b)) - Number(key.has(a)) ||
        Number(absenceKind(b) === "missing") - Number(absenceKind(a) === "missing"),
    )
    .map((a) => a.player)
    .filter((n): n is string => !!n);
  const said = names.slice(0, NAMED);
  const more = rows.length - said.length;
  if (said.length === 0) return t("match.brief.absences.count", { count: rows.length });
  return more > 0
    ? t("match.brief.absences.more", { names: said.join(", "), count: more })
    : said.join(` ${t("match.brief.and")} `);
}

function absences(ctx: MatchCtx): string[] {
  const section = ctx.center.data?.absences;
  if (section?.status !== "ok" || section.data.length === 0) return [];
  const key = keyAbsences(section.data);
  return (["home", "away"] as const).map((side: Side) => {
    const rows = section.data.filter((a) => a.side === side);
    const team = ctx.match[side].name;
    return rows.length === 0
      ? t("match.brief.absences.none", { team })
      : t("match.brief.absences.line", { team, names: namesOf(rows, key) });
  });
}

function h2h(ctx: MatchCtx): string[] {
  const section = ctx.center.data?.h2h;
  const rows = beforeThisMatch(ctx, section?.status === "ok" ? section.data : []);
  const { home, away } = ctx.match;
  const sum = h2hSummary(rows, home.name, away.name);
  if (sum.counted === 0) return [];
  const last = [...rows].sort((a, b) => Date.parse(b.kickoff_at) - Date.parse(a.kickoff_at))[0];
  return [
    t("match.brief.h2h.line", {
      home: home.name,
      homeWins: sum.homeWins,
      draws: t("match.brief.h2h.draws", { count: sum.draws }),
      away: away.name,
      awayWins: sum.awayWins,
    }),
    ...(last
      ? [
          t("match.brief.h2h.last", {
            home: last.home,
            score: `${last.goals_home}–${last.goals_away}`,
            away: last.away,
            day:
              last.kickoff_at.slice(0, 4) === ctx.match.kickoff_at.slice(0, 4)
                ? formatDay(last.kickoff_at)
                : formatDateYear(last.kickoff_at),
          }),
        ]
      : []),
  ];
}

function rested(side: TeamCalendar): string | null {
  if (side.rest_days === null || side.rest_days > HOLIDAY) return null;
  const days = daysText(Math.round(side.rest_days));
  return t(side.complete ? "match.brief.rest.side" : "match.brief.rest.atMost", {
    team: side.team,
    days,
  });
}

function Row({ fact, onOpen }: { fact: Fact; onOpen: (() => void) | null }) {
  const body = (
    <>
      <span aria-hidden className="mt-0.5 shrink-0 text-muted-foreground [&>svg]:h-4 [&>svg]:w-4">
        {fact.icon}
      </span>
      <span className="min-w-0 flex-1">
        <span className="block text-caption font-semibold text-muted-foreground">
          {t(`match.brief.${fact.key}.title`)}
        </span>
        {fact.lines.map((line) => (
          <span key={line} className="block break-words text-sm leading-snug">
            {whole(line)}
          </span>
        ))}
      </span>
      {onOpen ? (
        <ChevronRight aria-hidden className="mt-1.5 h-4 w-4 shrink-0 text-subtle-foreground" />
      ) : null}
    </>
  );
  const shape = "flex w-full items-start gap-3 px-4 py-2.5 text-left";
  return onOpen ? (
    <button
      type="button"
      onClick={onOpen}
      data-testid={`fact-${fact.key}`}
      className={`${shape} transition-colors hover:bg-elevated/50 focus-visible:outline-none focus-visible:ring-1 focus-visible:ring-inset focus-visible:ring-ring`}
    >
      {body}
    </button>
  ) : (
    <div data-testid={`fact-${fact.key}`} className={shape}>
      {body}
    </div>
  );
}

export function MatchFacts({ ctx }: { ctx: MatchCtx }) {
  const { refereeBlock } = usePmReaderSwitches();
  const calendar = useQuery(live.matchCalendar(ctx.fixtureId, usePreviewParam()));
  const referee = useQuery({ ...live.matchReferee(ctx.fixtureId), enabled: refereeBlock });
  const named = refereeBlock ? refereeToShow(referee.data) : null;
  const cards = named?.figures.find((f) => f.figure.kind === "rate");
  const days = calendar.data?.status === "ok" ? calendar.data.data : null;
  const lineups = ctx.center.data?.lineups;
  const confirmed = lineups?.status === "ok" && lineups.data.length > 0;
  const facts: Fact[] = (
    [
      { key: "absences", icon: <UserX />, lines: absences(ctx), tab: "lineups" },
      { key: "h2h", icon: <Swords />, lines: h2h(ctx), tab: "stats" },
      {
        key: "rest",
        icon: <CalendarDays />,
        lines: days
          ? [rested(days.home), rested(days.away)].filter((x): x is string => x !== null)
          : [],
        tab: "stats",
      },
      {
        key: "referee",
        icon: <UserRound />,
        lines: named
          ? [
              [
                named.block.referee?.name,
                cards
                  ? t("match.brief.referee.cards", {
                      n: figureNumber(cards.figure.kind, cards.value),
                    })
                  : null,
              ]
                .filter(Boolean)
                .join(" · "),
            ]
          : [],
        tab: "stats",
      },
      {
        key: "lineups",
        icon: <Shirt />,
        lines: ctx.center.data
          ? [t(confirmed ? "match.lineups.confirmed" : "match.brief.lineups.pending")]
          : [],
        tab: "lineups",
      },
    ] satisfies Fact[]
  ).filter((f) => f.lines.length > 0 && (f.key !== "lineups" || hasTab(ctx, "lineups")));
  if (ctx.center.loading)
    return (
      <Loading>
        <SkeletonBlock className="h-72 rounded-xl" />
      </Loading>
    );
  // who is missing, head to head and the line-ups come together: when they could not be read it is said, with the way to ask again, and
  // what did come is still there (UX-443: a question that fails is never a silent gap)
  const failed = ctx.center.error;
  if (facts.length === 0 && !failed) return null;
  return (
    <Block title={t("match.brief.title")} bodyClassName="px-0 pb-1.5 pt-1">
      {failed ? (
        <ErrorState error={failed} onRetry={ctx.center.retry} className="px-4 py-3" />
      ) : null}
      <ul className="divide-y divide-border/60" data-testid="match-facts">
        {facts.map((f) => (
          <li key={f.key}>
            <Row fact={f} onOpen={hasTab(ctx, f.tab) ? () => ctx.goTo(f.tab, f.key) : null} />
          </li>
        ))}
      </ul>
    </Block>
  );
}

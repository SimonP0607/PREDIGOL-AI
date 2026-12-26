/**
 * «Rachas» (UX-522): the teams that play today, tomorrow or this week and have been repeating something for several matches. The leagues
 * most people follow go first, whole; the others wait behind their number. A day without any says so and where there are some. Then the
 * ones that ended, and how it is counted. With «Solo tus equipos» on, the numbers of the days are gone: they count everyone's. It tells
 * what already happened - no price, no forecast - so it is open in «Solo fútbol» too.
 */
import { useMemo, useState, type ReactNode } from "react";
import { useQuery } from "@tanstack/react-query";
import { Link } from "@tanstack/react-router";
import { Flame, Star } from "lucide-react";
import { TeamName } from "@/components/football/Logos";
import { buttonVariants } from "@/components/ui/button";
import { ChipChoice } from "@/components/ui/ChipChoice";
import { Segmented } from "@/components/ui/segmented";
import { live } from "@/lib/api/v1/queries";
import type { StreakBoard, StreakEnded, StreakWindow } from "@/lib/api/v1/types_streaks";
import { useAuth } from "@/lib/auth/AuthProvider";
import { cn } from "@/lib/utils";
import { Fold } from "@/product/match/ui";
import { SECTION_TITLE } from "@/product/shared/pageTitle";
import { Card, EmptyState, ErrorState, PageTitle, SkeletonCards } from "@/product/shared/States";
import { SHOWN, familiesOf, split, type Entry, type FamilyChoice } from "./model";
import { COLUMNS } from "./row";
import { StreakRow } from "./StreakRow";
import { t } from "./text";

const WINDOWS: readonly StreakWindow[] = ["today", "tomorrow", "week"];
const RULES = ["matches", "score", "from", "which", "when", "data"] as const;
const NOBODY: ReadonlySet<number> = new Set();

function Action({ children, onClick }: { children: ReactNode; onClick: () => void }) {
  return (
    <button
      type="button"
      onClick={onClick}
      className={buttonVariants({ variant: "secondary", size: "sm" })}
    >
      {children}
    </button>
  );
}

function List({ entries, window }: { entries: readonly Entry[]; window: StreakWindow }) {
  const [shown, setShown] = useState(SHOWN);
  return (
    <>
      <Card as="div" className="overflow-hidden">
        <div
          aria-hidden
          className={cn(
            "hidden border-b border-border px-4 py-2.5 text-caption text-muted-foreground",
            COLUMNS,
          )}
        >
          {(["team", "run", "last", "rate", "next"] as const).map((c) => (
            <span key={c}>{t(`streaks.columns.${c}`)}</span>
          ))}
          <span />
        </div>
        <ul data-testid="streak-list">
          {entries.slice(0, shown).map((e) => (
            <StreakRow key={`${e.row.team.id}-${e.row.main.key}`} entry={e} window={window} />
          ))}
        </ul>
      </Card>
      {entries.length > shown ? (
        <div className="flex justify-center">
          <Action onClick={() => setShown((n) => n + SHOWN)}>{t("streaks.more")}</Action>
        </div>
      ) : null}
    </>
  );
}

export function EndedList({ ended }: { ended: readonly StreakEnded[] }) {
  if (ended.length === 0) return null;
  return (
    <section aria-labelledby="streaks-ended" className="space-y-2" data-testid="streaks-ended">
      <h2 id="streaks-ended" className={SECTION_TITLE}>
        {t("streaks.ended.title")}
      </h2>
      <Card as="div" className="grid sm:grid-cols-2">
        {ended.map((e) => (
          <Link
            key={`${e.team.id}-${e.fixture_id}`}
            to="/matches/$fixtureId"
            params={{ fixtureId: String(e.fixture_id) }}
            className="block px-4 py-3 text-sm transition-colors hover:bg-elevated/50 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-inset focus-visible:ring-ring"
          >
            <TeamName name={e.team.name} logo={e.team.logo_url} size={20} strong wrap />
            <span className="mt-1 block text-caption text-muted-foreground">
              {t("streaks.ended.line", {
                count: e.count,
                kind: t(`streaks.kind.${e.key}`),
                score: `${e.scored}-${e.conceded}`,
                rival: e.rival.name,
              })}
            </span>
          </Link>
        ))}
      </Card>
    </section>
  );
}

/** Nothing to show: what happens, and where there is something. */
function Nothing({
  board,
  window,
  family,
  mine,
  follows,
  onWindow,
  onFamily,
  onMine,
}: {
  board: StreakBoard;
  window: StreakWindow;
  family: FamilyChoice;
  mine: boolean;
  follows: boolean;
  onWindow: (w: StreakWindow) => void;
  onFamily: (f: FamilyChoice) => void;
  onMine: (on: boolean) => void;
}) {
  const icon = <Flame aria-hidden className="h-5 w-5" />;
  if (mine && !follows) {
    return (
      <EmptyState
        icon={<Star aria-hidden className="h-5 w-5" />}
        title={t("streaks.empty.noTeams")}
        body={t("streaks.empty.noTeamsBody")}
        action={
          <Link
            to="/profile/$section"
            params={{ section: "football" }}
            className={buttonVariants({ variant: "secondary", size: "sm" })}
          >
            {t("streaks.empty.choose")}
          </Link>
        }
      />
    );
  }
  if (mine && board.teams.length > 0) {
    return (
      <EmptyState
        icon={icon}
        title={t("streaks.empty.mine")}
        action={<Action onClick={() => onMine(false)}>{t("streaks.empty.seeEveryone")}</Action>}
      />
    );
  }
  if (family !== "all" && board.teams.length > 0) {
    return (
      <EmptyState
        icon={icon}
        title={t("streaks.empty.family")}
        action={<Action onClick={() => onFamily("all")}>{t("streaks.empty.seeAll")}</Action>}
      />
    );
  }
  const to =
    window === "today" && board.tomorrow > 0
      ? ("tomorrow" as const)
      : window !== "week" && board.week > 0
        ? ("week" as const)
        : null;
  return (
    <EmptyState
      icon={icon}
      title={t(`streaks.empty.${window}`)}
      body={to ? t(`streaks.empty.${to}Count`, { count: board[to] }) : undefined}
      action={
        to ? (
          <Action onClick={() => onWindow(to)}>
            {t(to === "tomorrow" ? "streaks.empty.seeTomorrow" : "streaks.empty.seeWeek")}
          </Action>
        ) : undefined
      }
    />
  );
}

export function StreaksPage() {
  const auth = useAuth();
  const [window, setWindow] = useState<StreakWindow>("today");
  const [family, setFamily] = useState<FamilyChoice>("all");
  const [mine, setMine] = useState(false);
  const [rest, setRest] = useState(false);
  const query = useQuery(live.streaks(window));
  const favorites = useQuery({ ...live.favorites, enabled: auth.status === "signed-in" });
  const followed = useMemo<ReadonlySet<number>>(
    () => (favorites.data ? new Set(favorites.data.teams.map((x) => x.id)) : NOBODY),
    [favorites.data],
  );
  const board = query.data?.data;
  const seen = useMemo(
    () => (board ? split(board, { family, mine, followed }) : null),
    [board, family, mine, followed],
  );
  const families = board ? familiesOf(board) : [];

  return (
    // the switch is the last of the controls; at a desk it sits beside the title, so that every kind fits in the row
    <div className="relative space-y-4">
      <PageTitle title={t("streaks.title")} subtitle={t("streaks.subtitle")} />
      <div className="space-y-3 lg:flex lg:flex-wrap lg:items-center lg:gap-4 lg:space-y-0">
        <Segmented
          full
          className="lg:w-[26rem] lg:shrink-0"
          label={t("streaks.window.label")}
          value={window}
          onChange={(w) => {
            setWindow(w);
            setFamily("all");
            setRest(false);
          }}
          testId="streaks-window"
          options={WINDOWS.map((w) => ({
            value: w,
            label: (
              <>
                {t(`streaks.window.${w}`)}
                {board && !mine ? (
                  <span className="numeric ml-1.5 font-medium">{board[w]}</span>
                ) : null}
              </>
            ),
          }))}
        />
        {families.length > 1 ? (
          <ChipChoice
            className="-mx-4 px-4 lg:mx-0 lg:min-w-0 lg:flex-1 lg:px-0"
            label={t("streaks.family.label")}
            value={family}
            onChange={setFamily}
            testId="streaks-family"
            options={(["all", ...families] as FamilyChoice[]).map((f) => ({
              value: f,
              label: t(`streaks.family.${f}`),
            }))}
          />
        ) : null}
        <button
          type="button"
          role="switch"
          aria-checked={mine}
          onClick={() => setMine((v) => !v)}
          data-testid="streaks-mine"
          className="tap-y relative flex w-full items-center justify-between gap-3 rounded-md text-sm text-foreground-soft focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring lg:absolute lg:right-0 lg:top-3 lg:w-auto"
        >
          <span className="flex items-center gap-2">
            <Star aria-hidden className="h-4 w-4 text-muted-foreground" />
            {t("streaks.mine")}
          </span>
          <span
            aria-hidden
            className={cn(
              "relative h-6 w-11 shrink-0 rounded-full transition-colors",
              mine ? "bg-primary" : "bg-foreground/20",
            )}
          >
            <span
              className={cn(
                "absolute left-0.5 top-0.5 h-5 w-5 rounded-full bg-background transition-transform",
                mine && "translate-x-5",
              )}
            />
          </span>
        </button>
      </div>

      {query.isPending ? (
        <SkeletonCards count={4} />
      ) : !board || !seen ? (
        <Card>
          <ErrorState error={query.error} onRetry={() => void query.refetch()} />
        </Card>
      ) : seen.first.length === 0 ? (
        <Card>
          <Nothing
            board={board}
            window={window}
            family={family}
            mine={mine}
            follows={followed.size > 0}
            onWindow={setWindow}
            onFamily={setFamily}
            onMine={setMine}
          />
        </Card>
      ) : (
        <div className="space-y-3">
          <List key={`${window}-${family}-${mine}`} entries={seen.first} window={window} />
          {seen.rest.length === 0 ? null : rest ? (
            <List key={`${window}-${family}-rest`} entries={seen.rest} window={window} />
          ) : (
            <div className="flex justify-center">
              <Action onClick={() => setRest(true)}>
                {t("streaks.others", { count: seen.rest.length })}
              </Action>
            </div>
          )}
        </div>
      )}

      {board ? (
        <EndedList
          ended={mine ? board.ended.filter((e) => followed.has(e.team.id)) : board.ended}
        />
      ) : null}
      {board ? (
        <Fold title={t("streaks.rules.title")} testId="streaks-rules">
          <Card>
            <dl className="grid gap-x-6 gap-y-3 p-4 text-sm sm:grid-cols-[13rem_minmax(0,1fr)] sm:gap-y-2.5">
              {RULES.map((r) => (
                <div key={r} className="sm:contents">
                  <dt className="font-semibold sm:font-normal sm:text-muted-foreground">
                    {t(`streaks.rules.${r}.t`)}
                  </dt>
                  <dd>{t(`streaks.rules.${r}.b`)}</dd>
                </div>
              ))}
            </dl>
          </Card>
        </Fold>
      ) : null}
      {board ? <p className="text-caption text-muted-foreground">{t("streaks.foot")}</p> : null}
    </div>
  );
}

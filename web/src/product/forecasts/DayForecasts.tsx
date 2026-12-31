/**
 * The forecasts of a day (UX-617): what Picks shows every day, with or without picks, under a title of its own - they are not picks. It opens
 * with the ones that say most: the matches with a clear favourite and the ones anybody can win, of what is still to be played. The whole day by the hour, the main leagues and
 * the reader's own are one tap away. A short day needs no lists: it is read whole. Of what is over, in how many the likeliest outcome was
 * the one. The matches are the list of Partidos, which the reader has already brought or will.
 */
import { useMemo, useState, type ComponentProps, type ReactNode } from "react";
import { useQuery, type UseQueryResult } from "@tanstack/react-query";
import { CalendarDays, ChevronDown } from "lucide-react";
import { ChipChoice } from "@/components/ui/ChipChoice";
import { live } from "@/lib/api/v1/queries";
import type { CalibrationBin } from "@/lib/api/v1/types_transparency";
import { useAuth } from "@/lib/auth/AuthProvider";
import { t } from "@/lib/i18n";
import { followSet, reasonOf } from "@/product/favorites/follow";
import { competitionLabel } from "@/product/matches/country";
import { toItems, wantsLiveBoard } from "@/product/matches/model";
import { dayMatchesQuery, type DayMatches } from "@/product/matches/query";
import { Card, EmptyState, ErrorState, LoadingBlock, SectionHeader } from "@/product/shared/States";
import { ForecastRow } from "./ForecastRow";
import {
  CLEAR_FIRST,
  clearOnes,
  dayForecasts,
  dayHits,
  EVEN_FIRST,
  evenOnes,
  firstOf,
  halves,
  mainOnes,
  MORE,
  TOLD,
  WHOLE,
  type DayForecast,
} from "./model";

type View = "best" | "all" | "main" | "mine";

/** A card of forecasts: it opens with `first` - or with as many as fit at a time - and the rest of `rows` comes with its button. */
function List({
  title,
  note,
  rows,
  first,
  testId,
}: {
  title: string;
  note?: ReactNode;
  rows: readonly DayForecast[];
  first?: readonly DayForecast[] | undefined;
  testId: string;
}) {
  const [count, setCount] = useState(first ? 0 : MORE);
  const shown = first && count === 0 ? first : rows.slice(0, count);
  const next = Math.min(rows.length, count + MORE);
  return (
    <section
      data-testid={testId}
      aria-label={title}
      className="card-surface min-w-0 overflow-hidden"
    >
      <div className="flex flex-wrap items-baseline justify-between gap-x-3 gap-y-0.5 px-4 pb-1 pt-4 sm:px-5">
        <h3 className="text-title">{title}</h3>
        {note ? <span className="text-caption text-muted-foreground">{note}</span> : null}
      </div>
      <ul className="divide-y divide-border">
        {shown.map((f) => (
          <li key={f.item.match.id}>
            <ForecastRow forecast={f} league={competitionLabel(f.item.match.competition)} />
          </li>
        ))}
      </ul>
      {shown.length < rows.length ? (
        <button
          type="button"
          onClick={() => setCount(next)}
          data-testid={`${testId}-more`}
          className="flex min-h-12 w-full items-center justify-center gap-1 border-t border-border text-sm font-semibold text-primary transition-colors hover:bg-elevated/60 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-inset focus-visible:ring-ring"
        >
          {next === rows.length
            ? t("picks.forecasts.seeAll", { count: rows.length })
            : t("picks.forecasts.seeMore", { count: next - shown.length })}
          <ChevronDown aria-hidden className="h-4 w-4" />
        </button>
      ) : null}
    </section>
  );
}

function hitsText(rows: readonly DayForecast[], key: "hits" | "hitsShort"): string | null {
  const { hits, count, expected } = dayHits(rows);
  return count >= TOLD ? t(`picks.forecasts.${key}`, { hits, count, expected }) : null;
}

/** Matches by the hour: what is left first and, apart, what is over and what it came to. `few`: of what is over, only the last ones at first. */
function ByHour({
  rows,
  testId,
  few = false,
}: {
  rows: readonly DayForecast[];
  testId: string;
  few?: boolean;
}) {
  const { left, over } = halves(rows);
  if (left.length === 0 || over.length === 0) {
    return (
      <List
        testId={testId}
        title={t("picks.forecasts.byHour")}
        note={hitsText(over, "hitsShort")}
        rows={rows}
      />
    );
  }
  return (
    <>
      <List testId={testId} title={t("picks.forecasts.left")} rows={left} />
      <List
        testId={`${testId}-over`}
        title={t("picks.forecasts.over")}
        note={hitsText(over, "hitsShort")}
        rows={over}
        first={few ? over.slice(0, CLEAR_FIRST) : undefined}
      />
    </>
  );
}

/** What says most of a day: its clearest and its most even matches, of what is left of it; at the end of the day, the few left and the last ones over. */
function Best({ all }: { all: readonly DayForecast[] }) {
  const { left, over } = halves(all);
  if (over.length > 0 && left.length > 0 && left.length <= WHOLE) {
    return <ByHour testId="forecasts-left" rows={all} few />;
  }
  const from = left.length > 0 ? left : all;
  const hits = hitsText(over, "hits");
  return (
    <>
      {hits ? (
        <p className="text-sm text-foreground-soft" data-testid="forecasts-hits">
          {hits}
        </p>
      ) : null}
      {(["clear", "even"] as const).map((kind) => {
        const rows = kind === "clear" ? clearOnes(from) : evenOnes(from);
        if (rows.length === 0) return null;
        const first = firstOf(rows, kind === "clear" ? CLEAR_FIRST : EVEN_FIRST);
        return (
          <List
            key={kind}
            testId={`forecasts-${kind}`}
            title={t(`picks.forecasts.${kind}.title`)}
            note={first.main ? t("picks.forecasts.mainNote") : t(`picks.forecasts.${kind}.note`)}
            rows={rows}
            first={first.rows}
          />
        );
      })}
    </>
  );
}

/** What is said of a day, under its title: a list, or why there is none. */
function Told({
  query,
  waiting = false,
  all,
  mine,
  day,
  today,
}: {
  query: Pick<UseQueryResult<DayMatches>, "isPending" | "isError" | "error" | "refetch">;
  /** What the rows say is still on its way: they come whole, each of the height it keeps. */
  waiting?: boolean | undefined;
  all: readonly DayForecast[];
  /** The reader's own of them; null while they follow nobody. */
  mine: readonly DayForecast[] | null;
  day: string;
  today: string;
}) {
  const [view, setView] = useState<View>("best");
  if (query.isPending || waiting) return <LoadingBlock className="h-96 rounded-card" />;
  if (query.isError && all.length === 0) {
    return (
      <Card>
        <ErrorState error={query.error} onRetry={() => void query.refetch()} />
      </Card>
    );
  }
  if (all.length === 0) {
    return (
      <Card>
        <EmptyState
          icon={<CalendarDays aria-hidden className="h-6 w-6" />}
          title={t(day === today ? "picks.forecasts.noneToday" : "picks.forecasts.none")}
          body={t(
            day > today
              ? "picks.forecasts.noneAhead"
              : day === today
                ? "picks.forecasts.noneTodayBody"
                : "picks.forecasts.noneBody",
          )}
        />
      </Card>
    );
  }
  const main = mainOnes(all);
  const short = all.length <= WHOLE;
  const options: Array<{ value: View; label: string }> = [
    { value: "best", label: t("picks.forecasts.best") },
    {
      value: "all",
      label: t(day === today ? "picks.forecasts.allToday" : "picks.forecasts.all", {
        count: all.length,
      }),
    },
  ];
  if (mine && mine.length > 0) options.push({ value: "mine", label: t("picks.forecasts.mine") });
  if (main.length > 0 && main.length < all.length)
    options.push({ value: "main", label: t("picks.forecasts.main") });
  // what is chosen in a day may not be there in the next reading of it
  const shown = short ? "all" : options.some((o) => o.value === view) ? view : "best";
  return (
    <div
      className="space-y-4"
      data-testid="day-forecasts"
      data-guide="picks-forecasts"
      data-view={shown}
    >
      {short ? null : (
        <ChipChoice
          value={shown}
          onChange={setView}
          options={options}
          label={t("picks.forecasts.which")}
          testId="forecasts-view"
        />
      )}
      {shown === "best" ? (
        <Best all={all} />
      ) : (
        <ByHour
          key={shown}
          testId={`forecasts-${shown}`}
          rows={shown === "main" ? main : shown === "mine" ? (mine ?? []) : all}
        />
      )}
      <p className="text-caption text-muted-foreground">{t("home.forecastNote")}</p>
    </div>
  );
}

/** The title is there from the start: what comes under it moves nothing. */
export function DayForecastsBody(props: ComponentProps<typeof Told>) {
  return (
    <section className="space-y-4" aria-label={t("picks.forecasts.title")}>
      <SectionHeader title={t("picks.forecasts.title")} />
      <Told {...props} />
    </section>
  );
}

const NO_LIVE: [] = [];

export function DayForecasts({
  day,
  today,
  bins,
}: {
  day: string;
  today: string;
  /** What «quién gana» has come to, by ranges: none while it is not open, and null while it is on its way. */
  bins: readonly CalibrationBin[] | null;
}) {
  const { user } = useAuth();
  const matches = useQuery(dayMatchesQuery(day));
  const rows = matches.data?.rows;
  const favorites = useQuery({ ...live.favorites, enabled: user?.role === "USER" });
  // the score and the minute of what is being played, as in Partidos: asked for only while something is
  const playing = rows ? wantsLiveBoard(rows, Date.now()) : false;
  const board = useQuery({ ...live.liveBoard, enabled: playing });
  const follow = useMemo(() => followSet(favorites.data), [favorites.data]);
  const all = useMemo(
    () =>
      dayForecasts(
        toItems(rows ?? [], (playing ? board.data?.data.matches : null) ?? NO_LIVE),
        bins ?? [],
      ),
    [rows, playing, board.data, bins],
  );
  const mine = useMemo(
    () =>
      follow && !follow.suggested
        ? all.filter((f) => reasonOf(f.item.match, follow) !== null)
        : null,
    [all, follow],
  );
  // another day starts by what says most again
  return (
    <DayForecastsBody
      key={day}
      query={matches}
      waiting={bins === null}
      all={all}
      mine={mine}
      day={day}
      today={today}
    />
  );
}

/**
 * What each result of its next match does to a club's place, and what it needs of the others (UX-532): the three results side by side with
 * where each one leaves it, and the chosen one told whole - its places on the table's strip, what it changes of its zone, and the matches
 * that take it to the best of them. Counted, never estimated: with the points of now, whatever the goals are.
 */
import { useState } from "react";
import { Link } from "@tanstack/react-router";
import { ChevronRight } from "lucide-react";
import { TeamLogo } from "@/components/football/Logos";
import { Segmented } from "@/components/ui/segmented";
import type { NeedsReach, NeedsResult, TeamNeeds } from "@/lib/api/v1/types_team_needs";
import { cn } from "@/lib/utils";
import { MARK_CLASS, markOf } from "@/product/shared/zoneMarkModel";
import {
  RESULTS,
  landsOf,
  levelWith,
  placeOf,
  rangeOf,
  samePlace,
  whenOf,
  wishesOf,
  zoneLine,
  type Wished,
} from "./model";
import { t } from "./text";

/** The matches told before «Ver más». */
const SHOWN = 4;

/** The whole table as a strip, the first place on the left: the places the result can give, today's, and the zones underneath. */
export function Strip({ data, reach }: { data: TeamNeeds; reach: NeedsReach }) {
  return (
    <div aria-hidden className="space-y-1" data-testid="serves-strip">
      <div className="flex gap-[3px]">
        {data.rows.map((row, i) => {
          const place = i + 1;
          const mark = markOf(row, data.zones_reviewed)?.mark;
          const inside = place >= reach.best && place <= reach.worst;
          return (
            <span key={row.team_id} className="flex min-w-0 flex-1 flex-col items-center gap-1">
              <span
                className={cn(
                  "h-1.5 w-1.5 rounded-full",
                  place === data.rank ? "bg-foreground" : "bg-transparent",
                )}
              />
              <span
                data-in={inside ? "true" : undefined}
                className={cn(
                  "h-3 w-full rounded-[3px]",
                  inside ? "bg-primary" : "bg-foreground/10",
                )}
              />
              <span
                className={cn(
                  "h-0.5 w-full rounded-full",
                  mark ? MARK_CLASS[mark] : "bg-transparent",
                )}
              />
            </span>
          );
        })}
      </div>
      <div className="numeric flex items-center justify-between text-caption text-muted-foreground">
        <span>{placeOf(1)}</span>
        <span className="flex items-center gap-1.5">
          <span className="h-1.5 w-1.5 rounded-full bg-foreground" />
          {t("serves.today", { place: placeOf(data.rank) })}
        </span>
        <span>{placeOf(data.rows.length)}</span>
      </div>
    </div>
  );
}

function WishRow({ wish }: { wish: Wished }) {
  const { match } = wish;
  return (
    <li>
      <Link
        to="/matches/$fixtureId"
        params={{ fixtureId: String(match.fixture_id) }}
        className="-mx-2 flex min-h-11 items-center gap-3 rounded-field px-2 py-1.5 transition-colors hover:bg-elevated/60 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-inset focus-visible:ring-ring"
      >
        <span className="flex w-8 shrink-0 justify-center -space-x-2">
          {wish.teams.map((x) => (
            <TeamLogo
              key={x.id}
              src={x.logo_url}
              name={x.name}
              size={wish.teams.length > 1 ? 20 : 26}
            />
          ))}
        </span>
        <span className="min-w-0 flex-1">
          <span className="block text-sm font-semibold leading-snug">{wish.text}</span>
          <span className="block text-caption text-muted-foreground">
            {match.home.name} – {match.away.name} · {whenOf(match)}
          </span>
        </span>
        <ChevronRight aria-hidden className="h-4 w-4 shrink-0 text-subtle-foreground" />
      </Link>
    </li>
  );
}

export function Serves({ data }: { data: TeamNeeds }) {
  const [result, setResult] = useState<NeedsResult>("win");
  const [whole, setWhole] = useState(false);
  const same = samePlace(data);
  const reach = data[result];
  if (same !== null) {
    return (
      <div className="space-y-3.5" data-testid="serves" data-result="same">
        <Strip data={data} reach={reach} />
        <p className="text-sm font-semibold">{t("serves.lands.same", { a: placeOf(same) })}</p>
      </div>
    );
  }
  const wishes = wishesOf(data, reach);
  const level = levelWith(data, reach);
  const zone = zoneLine(data, reach);
  const shown = whole ? wishes : wishes.slice(0, SHOWN);
  return (
    <div className="space-y-3.5" data-testid="serves" data-result={result}>
      <Segmented
        full
        size="two"
        value={result}
        onChange={setResult}
        label={t("serves.result.label", { team: data.team.name })}
        testId="serves-result"
        options={RESULTS.map((r) => ({
          value: r,
          label: (
            <span className="flex flex-col items-center leading-tight">
              <span className="text-caption font-normal">{t(`serves.result.${r}`)}</span>{" "}
              <span className="numeric text-[0.95rem]">{rangeOf(data[r])}</span>
            </span>
          ),
        }))}
      />
      <div className="space-y-3.5" aria-live="polite">
        <Strip data={data} reach={reach} />
        <div className="space-y-0.5 text-sm">
          <p className="font-semibold">{landsOf(reach)}</p>
          {zone ? <p data-testid="serves-zone">{zone}</p> : null}
          {wishes.length === 0 && level ? <p>{t("serves.levelOnly", { teams: level })}</p> : null}
        </div>
        {wishes.length > 0 ? (
          <div>
            <p className="text-caption text-muted-foreground">
              {t("serves.wishes", { count: wishes.length, place: placeOf(reach.best) })}
            </p>
            <ul data-testid="serves-wishes">
              {shown.map((w) => (
                <WishRow key={w.match.fixture_id} wish={w} />
              ))}
            </ul>
            {wishes.length > shown.length ? (
              <button
                type="button"
                onClick={() => setWhole(true)}
                className="tap-y relative text-sm font-semibold text-primary underline-offset-4 hover:underline focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
              >
                {t("serves.more", { count: wishes.length - shown.length })}
              </button>
            ) : null}
            {level ? (
              <p className="mt-1 text-caption text-muted-foreground" data-testid="serves-level">
                {t("serves.level", { teams: level })}
              </p>
            ) : null}
          </div>
        ) : null}
      </div>
    </div>
  );
}

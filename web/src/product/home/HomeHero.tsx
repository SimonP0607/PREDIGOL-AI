/**
 * «El día en PrediGol» (plan maestro UX/UI 2026, sheets I01, I03 and I06; UX-506): what PrediGol recommends today, said once - how many
 * picks, or why there are none in one sentence, with the way to the rest. A day is one of four: it has picks; its matches are still
 * being looked at (nothing is said to be missing yet); it has no matches; or none of them met what a pick needs - and then it says
 * how many there were. When why there are none cannot be read, it says that and guesses nothing. The whole reason of an empty day is
 * told on Picks. The numbers are the API's (GET /daily and the day's own count in GET /today): no figure of its own. The owner's
 * preview of the evaluation records says so and never calls them recommended.
 */
import { Link } from "@tanstack/react-router";
import { ArrowRight } from "lucide-react";
import { useNoPrices } from "@/lib/auth/AuthProvider";
import { t } from "@/lib/i18n";
import { cn } from "@/lib/utils";
import { buttonVariants } from "@/components/ui/button";
import type { DailyBoard } from "@/lib/api/v1/types_records";
import type { NoPick } from "@/lib/api/v1/types_today";
import { ShadowBadge } from "@/product/shared/Bits";

export type DayState = "picks" | "reviewing" | "noMatches" | "none" | "unknown";

export interface HeroFacts {
  state: DayState;
  /** The picks of today's set. */
  picks: number;
  /** The owner's preview: evaluation records, never a recommendation. */
  evaluation: boolean;
  /** PrediGol built today's parlay. */
  parlay: boolean;
  /** How many matches the day has in the competitions PrediGol follows, whatever their state; null while not known. */
  matches: number | null;
}

export function heroFacts(
  board: DailyBoard | undefined,
  noPick: NoPick | null | undefined,
): HeroFacts | null {
  if (!board) return null;
  const picks = board.set?.items.length ?? 0;
  const state: DayState =
    picks > 0
      ? "picks"
      : board.evaluation_mode
        ? "none"
        : !noPick
          ? "unknown"
          : // «picks» without any on the board: the set was chosen since the board was read, and the next reading brings it
            noPick.state === "reviewing" || noPick.state === "picks"
            ? "reviewing"
            : noPick.reason === "no_matches"
              ? "noMatches"
              : "none";
  return {
    state,
    picks,
    evaluation: board.evaluation_mode,
    parlay: (board.daily_parlay?.legs.length ?? 0) > 0,
    matches: noPick && noPick.matches > 0 ? noPick.matches : null,
  };
}

/** The sentence under the title. A day with picks only adds the parlay, when there is one. */
export function heroBody(f: HeroFacts): string | null {
  switch (f.state) {
    case "picks":
      return f.parlay ? t("home.hero.parlay") : null;
    case "reviewing":
      return t("home.hero.reviewingBody");
    case "noMatches":
      return t("home.hero.noMatchesBody");
    case "none":
      return f.matches === null ? null : t("home.hero.noneBody", { count: f.matches });
    case "unknown":
      return t("records.noPick.reasonError");
  }
}

export function HomeHero({ facts }: { facts: HeroFacts }) {
  // «solo fútbol» or a pause (PM-14-07): it counts the day's picks - also the ones read before the reader chose the mode
  const noPrices = useNoPrices();
  if (noPrices) return null;
  const { state } = facts;
  const body = heroBody(facts);
  const toMatches = state === "reviewing" || state === "noMatches";
  return (
    <section
      data-testid="home-hero"
      data-state={state}
      data-picks={facts.picks}
      aria-label={t("home.hero.overline")}
      className="surface-pitch relative flex flex-wrap items-center gap-x-5 gap-y-4 overflow-hidden rounded-feature px-5 py-5 sm:px-6"
    >
      {state === "picks" ? (
        <span
          className="numeric font-display text-[3.5rem] font-bold leading-none text-primary sm:text-[4rem]"
          aria-hidden
        >
          {facts.picks}
        </span>
      ) : null}
      {/* the guide points at what the day says, not at the whole card: on a phone held sideways its card would not fit beside it */}
      <div className="min-w-0 flex-1 basis-56" data-guide="home-day">
        <p className="flex flex-wrap items-center gap-2 text-overline text-primary">
          {t("home.hero.overline")}
          {facts.evaluation ? <ShadowBadge compact /> : null}
        </p>
        <p
          className="mt-1 font-display text-2xl font-bold leading-tight tracking-tight sm:text-[1.75rem]"
          data-testid="home-hero-title"
        >
          {state === "picks" ? (
            <>
              <span className="sr-only">{facts.picks} </span>
              {t(facts.evaluation ? "home.hero.evaluation" : "home.hero.picks", {
                count: facts.picks,
              })}
            </>
          ) : (
            t(`home.hero.${state === "unknown" ? "none" : state}`)
          )}
        </p>
        {body ? (
          <p
            className={cn(
              "mt-1.5 text-sm",
              state === "picks" ? "text-muted-foreground" : "text-foreground-soft",
            )}
            data-testid="home-hero-body"
          >
            {body}
          </p>
        ) : null}
      </div>
      <Link
        to={toMatches ? "/matches" : "/picks"}
        data-testid="home-hero-link"
        className={buttonVariants({ variant: state === "picks" ? "primary" : "secondary" })}
      >
        {t(
          toMatches
            ? "home.hero.seeMatches"
            : state === "picks"
              ? "home.hero.seePicks"
              : "home.hero.why",
        )}
        <ArrowRight aria-hidden className="h-4 w-4" />
      </Link>
    </section>
  );
}

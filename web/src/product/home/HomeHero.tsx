/**
 * «El día en PrediGol» (plan maestro UX/UI 2026, sheets I01, I03 and I06): the day at a glance, on the pitch - how many
 * picks PrediGol recommends today, or that today there is none, and the day's facts in one line (the parlay of the day,
 * the matches of the reader's leagues, what is in play). It counts what the page already loaded: no figure of its own.
 * The owner's preview of the evaluation records says so and never calls them recommended.
 */
import { Link } from "@tanstack/react-router";
import { ArrowRight } from "lucide-react";
import { useNoPrices } from "@/lib/auth/AuthProvider";
import { t } from "@/lib/i18n";
import { formatTime } from "@/lib/time";
import { cn } from "@/lib/utils";
import { buttonVariants } from "@/components/ui/button";
import type { DailyBoard } from "@/lib/api/v1/types_records";
import { ShadowBadge } from "@/product/shared/Bits";

export interface HeroFacts {
  /** The picks of today's set. */
  picks: number;
  /** The owner's preview: evaluation records, never a recommendation. */
  evaluation: boolean;
  /** PrediGol built today's parlay. */
  parlay: boolean;
  /** Today's matches of the reader's (or the suggested) leagues; null while not known. */
  matches: number | null;
  /** In play now; null while not known. */
  live: number | null;
  /** Of today's matches, how many already carry PrediGol's forecast (what GET /today says); null while not known. */
  forecasts: number | null;
}

export function heroFacts(
  board: DailyBoard | undefined,
  matches: number | null,
  live: number | null,
  forecasts: number | null = null,
): HeroFacts | null {
  if (!board) return null;
  return {
    picks: board.set?.items.length ?? 0,
    evaluation: board.evaluation_mode,
    parlay: (board.daily_parlay?.legs.length ?? 0) > 0,
    matches,
    live,
    forecasts,
  };
}

/**
 * The day's facts in one line (sheet I02): the parlay of the day, the matches and what is in play. A day without picks gives
 * the counts as three cards of their own instead (`heroFigures`, sheet I03), so its line keeps only the parlay.
 */
export function heroLine(f: HeroFacts): string[] {
  const out: string[] = [];
  if (f.parlay) out.push(t("home.hero.parlay"));
  if (f.picks > 0) {
    if (f.matches) out.push(t("home.hero.matchesShort", { count: f.matches }));
    if (f.live) out.push(t("home.hero.live", { count: f.live }));
  }
  return out;
}

export interface HeroFigure {
  key: "matches" | "forecasts" | "live";
  value: number;
  label: string;
}

/**
 * The three figures of sheets I03 and I06 (matches today, with a forecast, in play), each only when the page knows it and it
 * is not zero: they count what GET /today and GET /home already answered, never a figure of their own.
 */
export function heroFigures(f: HeroFacts): HeroFigure[] {
  const out: HeroFigure[] = [];
  if (f.matches)
    out.push({
      key: "matches",
      value: f.matches,
      label: t("home.hero.matchesLabel", { count: f.matches }),
    });
  if (f.forecasts)
    out.push({ key: "forecasts", value: f.forecasts, label: t("home.hero.forecasts") });
  if (f.live) out.push({ key: "live", value: f.live, label: t("home.hero.liveLabel") });
  return out;
}

export function HomeHero({
  facts,
  updatedAt,
  className,
}: {
  facts: HeroFacts;
  /** When the day was read (lámina I01: «Actualizado 17:18» at the card's corner; plan UX, A9). */
  updatedAt?: number | undefined;
  className?: string;
}) {
  // «solo fútbol» or a pause (PM-14-07): it counts the day's picks - also the ones read before the reader chose the mode
  const noPrices = useNoPrices();
  if (noPrices) return null;
  const line = heroLine(facts);
  const figures = heroFigures(facts);
  const none = facts.picks === 0;
  return (
    <div className={cn("space-y-3", className)}>
      <section
        data-testid="home-hero"
        data-picks={facts.picks}
        aria-label={t("home.hero.overline")}
        className={cn(
          "surface-pitch relative flex flex-wrap items-center gap-x-5 gap-y-4 overflow-hidden rounded-feature px-5 py-5 sm:px-6",
        )}
      >
        {none ? null : (
          <span
            className="numeric font-display text-[3.5rem] font-bold leading-none text-primary sm:text-[4rem]"
            aria-hidden
          >
            {facts.picks}
          </span>
        )}
        <div className="min-w-0 flex-1 basis-56">
          <p className="flex flex-wrap items-center gap-2 text-overline text-primary">
            {t("home.hero.overline")}
            {facts.evaluation ? <ShadowBadge compact /> : null}
            {updatedAt ? (
              <span
                className="ml-auto text-caption normal-case tracking-normal text-muted-foreground"
                data-testid="home-hero-updated"
              >
                {t("home.hero.updated", { time: formatTime(updatedAt) })}
              </span>
            ) : null}
          </p>
          <p className="mt-1 font-display text-2xl font-bold leading-tight tracking-tight sm:text-[1.75rem]">
            {none ? (
              t("home.hero.none")
            ) : (
              <>
                <span className="sr-only">{facts.picks} </span>
                {t(facts.evaluation ? "home.hero.evaluation" : "home.hero.picks", {
                  count: facts.picks,
                })}
              </>
            )}
          </p>
          {none ? (
            <p className="mt-1.5 text-sm text-foreground-soft">{t("home.hero.noneBody")}</p>
          ) : null}
          {line.length > 0 ? (
            <p className="mt-1.5 text-sm text-muted-foreground" data-testid="home-hero-facts">
              {line.join(" · ")}
            </p>
          ) : null}
        </div>
        <div className="flex flex-wrap gap-2">
          <Link
            to="/picks"
            data-testid="home-hero-picks"
            className={buttonVariants({ variant: none ? "secondary" : "primary" })}
          >
            {t(none ? "home.hero.why" : "home.hero.seePicks")}
            <ArrowRight aria-hidden className="h-4 w-4" />
          </Link>
          {none ? (
            <Link
              to="/transparency/methodology"
              data-testid="home-hero-how"
              className={buttonVariants({ variant: "secondary" })}
            >
              {t("home.hero.how")}
            </Link>
          ) : null}
          <Link
            to="/matches"
            data-testid="home-hero-matches"
            className={cn(buttonVariants({ variant: "secondary" }), none && "lg:hidden")}
          >
            {t("home.hero.matchesToday")}
          </Link>
        </div>
      </section>
      {none && figures.length > 0 ? (
        <ul data-testid="home-hero-figures" className="grid grid-cols-3 gap-2 sm:gap-3">
          {figures.map((f) => (
            <li
              key={f.key}
              data-figure={f.key}
              className="rounded-xl border border-border bg-card px-3 py-2.5 sm:px-4 sm:py-3"
            >
              <span
                className={cn(
                  "numeric block font-display text-xl font-bold leading-none sm:text-2xl",
                  f.key === "live" ? "text-primary" : "text-foreground",
                )}
              >
                {f.value}
              </span>
              <span className="mt-1 block text-caption text-muted-foreground">{f.label}</span>
            </li>
          ))}
        </ul>
      ) : null}
    </div>
  );
}

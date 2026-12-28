/**
 * «Destacados» of «Jugadores» (lámina J01; UX-373): the best rated of the competition's latest round, with their match and what they
 * did in it. The rating is the provider's, from 1 to 10, shown as it is. A phone slides them sideways, a tablet puts them two by two
 * and a desktop in a column beside the leaders; «Todos» opens the rest.
 */
import { useState } from "react";
import { Link } from "@tanstack/react-router";
import { ChevronRight } from "lucide-react";
import type { PlayerHighlight, PlayerHighlightsOut } from "@/lib/api/v1/types_seasonplayers";
import { intlTag } from "@/lib/i18n";
import { useMediaQuery } from "@/lib/useMediaQuery";
import { cn } from "@/lib/utils";
import { SECTION_TITLE } from "@/product/shared/pageTitle";
import { roundLabel } from "@/product/shared/rounds";
import { t as tp } from "@/product/teams/profileText";
import { didText } from "./highlightText";
import { t } from "./hubText";
import { Face, MORE, PlayerLink } from "./pieces";
import { ofWomen, womenSide } from "@/lib/i18n/feminine";

function Highlight({ entry, className }: { entry: PlayerHighlight; className?: string }) {
  const did = didText(entry);
  const score =
    entry.goals_home !== null && entry.goals_away !== null
      ? `${entry.goals_home} – ${entry.goals_away}`
      : "–";
  return (
    // under a finger the player and the match, one over the other, need 44 px each (UX-438)
    <li
      className={cn("flex flex-col gap-1.5 p-3 pointer-coarse:gap-3", className)}
      data-testid="hub-highlight"
    >
      <div className="flex items-start gap-2.5">
        <Face name={entry.name} photo={entry.photo_url} />
        <PlayerLink id={entry.player_id} className="tap-y relative min-w-0 flex-1 rounded-md">
          <span className="block break-words text-sm font-semibold leading-snug">{entry.name}</span>
          <span className="block break-words text-caption text-muted-foreground">
            {[
              entry.position
                ? ofWomen(
                    tp(`playerprofile.position.${entry.position}`),
                    womenSide(entry.team.name),
                  )
                : null,
              entry.team.name,
            ]
              .filter(Boolean)
              .join(" · ")}
          </span>
        </PlayerLink>
        <span className="numeric inline-flex h-7 min-w-10 shrink-0 items-center justify-center rounded-lg bg-primary-soft px-2 text-[0.9375rem] font-bold text-primary">
          {new Intl.NumberFormat(intlTag(), {
            minimumFractionDigits: 1,
            maximumFractionDigits: 1,
          }).format(entry.rating)}
        </span>
      </div>
      <Link
        to="/matches/$fixtureId"
        params={{ fixtureId: String(entry.fixture_id) }}
        className="tap-y relative flex min-h-6 items-center rounded-md text-caption text-muted-foreground hover:text-primary focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
      >
        <span className="min-w-0 break-words">
          {entry.home.name} {score} {entry.away.name}
        </span>
      </Link>
      {did ? <p className="text-[0.8125rem] leading-snug">{did}</p> : null}
    </li>
  );
}

export function Highlights({ data }: { data: PlayerHighlightsOut }) {
  const [all, setAll] = useState(false);
  const desk = useMediaQuery("(min-width: 1024px)");
  const tablet = useMediaQuery("(min-width: 640px)");
  if (data.entries.length === 0) return null;
  const first = desk ? 5 : tablet ? 4 : 6;
  const rows = all ? data.entries : data.entries.slice(0, first);
  const round = roundLabel(data.round);
  const slides = !desk && !tablet && !all;
  return (
    <section
      aria-labelledby="hub-highlights-title"
      className="min-w-0 space-y-3"
      data-testid="hub-highlights"
    >
      <div className="flex items-start justify-between gap-3">
        <div className="min-w-0">
          <h2 id="hub-highlights-title" className={SECTION_TITLE}>
            {[t("playershub.highlights.title"), round].filter(Boolean).join(" · ")}
          </h2>
          <p className="text-caption text-muted-foreground">{t("playershub.highlights.rating")}</p>
        </div>
        {data.entries.length > first ? (
          <button
            type="button"
            onClick={() => setAll((v) => !v)}
            aria-expanded={all}
            className={MORE}
            data-testid="hub-highlights-all"
          >
            {all ? t("playershub.highlights.fewer") : t("playershub.highlights.all")}
            <span className="sr-only">: {t("playershub.highlights.title")}</span>
            {all ? null : <ChevronRight aria-hidden className="h-3.5 w-3.5" />}
          </button>
        ) : null}
      </div>
      <ul
        className={cn(
          desk
            ? "card-surface divide-y divide-border rounded-card"
            : slides
              ? "scroll-strip -mx-4 flex snap-x snap-mandatory gap-2 px-4"
              : "grid gap-2 sm:grid-cols-2",
        )}
      >
        {rows.map((e) => (
          <Highlight
            key={`${e.player_id}-${e.fixture_id}`}
            entry={e}
            className={cn(
              !desk && "card-surface rounded-card",
              slides && "w-60 shrink-0 snap-start scroll-ml-4",
            )}
          />
        ))}
      </ul>
      <p className="text-caption text-subtle-foreground">{t("playershub.highlights.note")}</p>
    </section>
  );
}

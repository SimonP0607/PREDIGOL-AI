/**
 * «Sin noticia nueva» (IA-572, UX-525): who was out for an earlier match and nobody has spoken of since. It is not news of this match, so it
 * stands apart from it, under its own label and never «confirmado», «probable» or «rumor»: seven in ten of them are still out, and three are
 * not. The server writes the two sentences and says who told it that day; here they only find their team.
 */
import { ChevronRight } from "lucide-react";
import type { CarriedAbsence } from "@/lib/api/v1/types_news";
import { getLocale, t } from "@/lib/i18n";
import { plainName } from "@/lib/plainName";
import { TeamLogo } from "@/components/football/Logos";
import { SourcesFoot } from "./NewsCard";

/** A side of the match, as its heading draws it. */
interface Team {
  name: string;
  logo_url?: string | null | undefined;
}

function Player({ one }: { one: CarriedAbsence }) {
  return (
    <li className="space-y-1 px-3.5 py-2.5" data-testid="news-unheard-player">
      <p className="break-words text-sm font-semibold leading-snug">
        {plainName(one.player) ?? one.player}
      </p>
      <p className="break-words text-caption leading-snug text-muted-foreground">
        {getLocale() === "en" ? one.text_en : one.text_es}
      </p>
      {one.sources.length ? <SourcesFoot sources={one.sources} /> : null}
    </li>
  );
}

export function Unheard({
  list,
  teams,
  folded,
}: {
  list: readonly CarriedAbsence[] | null | undefined;
  /** The two sides with their crests; without them, the names the list carries. */
  teams?: { home: Team; away: Team } | undefined;
  /** Under the news of the match it is folded; open when it is all there is. */
  folded: boolean;
}) {
  if (!list?.length) return null;
  const sides = (["home", "away"] as const).flatMap((side) => {
    const of = list.filter((x) => x.team.side === side);
    return of[0] ? [{ side, team: teams?.[side] ?? { name: of[0].team.name }, of }] : [];
  });
  return (
    <details className="group" open={!folded} data-testid="news-unheard">
      <summary className="flex min-h-11 cursor-pointer list-none items-center gap-1.5 text-xs font-semibold uppercase tracking-[0.08em] text-muted-foreground [&::-webkit-details-marker]:hidden">
        <ChevronRight
          aria-hidden
          className="h-3.5 w-3.5 shrink-0 transition-transform group-open:rotate-90"
        />
        {t("match.news.unheard.title")}{" "}
        <span className="numeric ml-0.5 text-subtle-foreground">{list.length}</span>
      </summary>
      <div className="space-y-2.5 pt-1">
        <p className="text-caption leading-snug text-subtle-foreground">
          {t("match.news.unheard.note")}
        </p>
        <div className="grid items-start gap-5 md:grid-cols-2 md:gap-4">
          {sides.map(({ side, team, of }) => (
            <section key={side} className="min-w-0 space-y-2.5" data-side={side}>
              <h3 className="flex min-w-0 items-center gap-2 text-sm font-semibold">
                <TeamLogo src={team.logo_url} name={team.name} size={24} />
                <span className="min-w-0 break-words">{team.name}</span>
                <span className="numeric text-caption font-normal text-subtle-foreground">
                  {of.length}
                </span>
              </h3>
              <ul className="divide-y divide-border/60 rounded-xl border border-border bg-card">
                {of.map((one) => (
                  <Player key={one.player} one={one} />
                ))}
              </ul>
            </section>
          ))}
        </div>
      </div>
    </details>
  );
}

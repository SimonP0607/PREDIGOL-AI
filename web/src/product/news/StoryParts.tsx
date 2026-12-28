/**
 * How the news of football is drawn (UX-552), with the pieces a match's news have: the news as its title, how sure it is and what kind it is
 * under it, and beside it the face of whom it is about - the photo and the crest the rest of the site shows, never a picture of an article.
 */
import { useState } from "react";
import { Link } from "@tanstack/react-router";
import {
  ArrowLeftRight,
  Building2,
  CalendarClock,
  ClipboardList,
  type LucideIcon,
  Megaphone,
  MessageSquareQuote,
  Newspaper,
  ShieldAlert,
  Trophy,
  UserMinus,
} from "lucide-react";
import { PlayerPhoto, TeamLogo } from "@/components/football/Logos";
import { buttonVariants } from "@/components/ui/button";
import type { StoryCard, StoryNewsType } from "@/lib/api/v1/types_stories";
import { formatRelative } from "@/lib/time";
import { cn } from "@/lib/utils";
import { whole } from "@/product/shared/whole";
import { Block } from "./FrontParts";
import { StatusChip } from "./NewsCard";
import { sourcesLine } from "./news";
import {
  type Said,
  type StoryLine,
  certaintyOf,
  facesOf,
  headlineOf,
  kindOf,
  outletsOf,
  summaryOf,
} from "./stories";
import { t } from "./storyText";

const ICON: Readonly<Partial<Record<StoryNewsType, LucideIcon>>> = {
  transfer: ArrowLeftRight,
  absence: UserMinus,
  coach: ClipboardList,
  discipline: ShieldAlert,
  statement: MessageSquareQuote,
  stakes: Trophy,
  institutional: Building2,
  schedule: CalendarClock,
  opinion: Megaphone,
};

/**
 * The player with his club's crest at his side, the crest alone or, where the news names nobody the site knows, the sign of its kind; nothing
 * where not even that is told.
 */
export function StoryFace({ line, size }: { line: StoryLine; size: number }) {
  const { player, team } = facesOf({ entities: line.entities ?? [] });
  const badge = Math.round(size * 0.44);
  if (player)
    return (
      <span
        className="relative inline-flex shrink-0 self-start"
        data-testid="story-face"
        data-of="player"
      >
        <PlayerPhoto src={player.src} name={player.name} size={size} />
        {team ? (
          <span className="absolute -bottom-0.5 -right-1 inline-flex rounded-full bg-card p-0.5">
            <TeamLogo src={team.src} name={team.name} size={badge} />
          </span>
        ) : null}
      </span>
    );
  if (team)
    return (
      <span className="inline-flex shrink-0 self-start" data-testid="story-face" data-of="team">
        <TeamLogo src={team.src} name={team.name} size={size} />
      </span>
    );
  if (!line.news_type) return null;
  const Icon = ICON[line.news_type] ?? Newspaper;
  return (
    <span
      aria-hidden
      data-testid="story-face"
      data-of="kind"
      className="inline-flex shrink-0 items-center justify-center self-start rounded-full bg-elevated text-muted-foreground"
      style={{ width: size, height: size }}
    >
      <Icon style={{ width: size * 0.45, height: size * 0.45 }} />
    </span>
  );
}

/** «(en español)» after PrediGol's words where they have no translation. */
export function InSpanish({ said }: { said: Said | null }) {
  return said?.lang ? (
    <>
      {" "}
      <span className="text-caption text-subtle-foreground">{t("stories.inSpanish")}</span>
    </>
  ) : null;
}

/** «Probable · Fichajes · hace 3 h». */
function Foot({ line, now }: { line: StoryLine; now: number }) {
  const status = certaintyOf(line);
  const kind = kindOf(line);
  return (
    <span className="flex flex-wrap items-center gap-x-2 gap-y-1 text-caption text-muted-foreground">
      {status ? <StatusChip status={status} bare /> : null}
      {kind ? <span>{kind}</span> : null}
      {line.latest_at ? (
        <span className="text-subtle-foreground">{formatRelative(line.latest_at, now)}</span>
      ) : null}
    </span>
  );
}

const OPEN =
  "focus-visible:outline-none focus-visible:ring-1 focus-visible:ring-inset focus-visible:ring-ring";

/** The news as lines, each to its own page; `wide`, two beside each other where they fit. */
export function StoryList({
  lines,
  now,
  wide = false,
}: {
  lines: readonly StoryLine[];
  now: number;
  wide?: boolean;
}) {
  return (
    <ul
      className={cn(
        "card-surface overflow-hidden rounded-card [&>li]:-mt-px [&>li]:border-t [&>li]:border-border/60",
        wide && lines.length > 1 && "md:grid md:grid-cols-2 md:[&>li:nth-child(even)]:border-l",
      )}
      data-testid="story-list"
    >
      {lines.map((line) => {
        const title = headlineOf(line);
        return title ? (
          <li key={line.id} data-testid="story-row" data-story={line.id}>
            <Link
              to="/news/$key"
              params={{ key: line.id }}
              className={cn(
                "flex h-full gap-3 px-4 py-3 transition-colors hover:bg-elevated/50",
                OPEN,
              )}
            >
              <StoryFace line={line} size={40} />
              <span className="min-w-0 flex-1 space-y-1">
                <span
                  className="block text-pretty break-words text-sm font-semibold leading-snug"
                  lang={title.lang}
                >
                  {whole(title.text)}
                </span>
                <Foot line={line} now={now} />
              </span>
            </Link>
          </li>
        ) : null;
      })}
    </ul>
  );
}

/** What opens the page: whom it is about, the news and its sentence, and who tells it. */
export function StoryLead({ card, now }: { card: StoryCard; now: number }) {
  const title = headlineOf(card);
  const body = summaryOf(card);
  if (!title) return null;
  return (
    <article className="card-surface rounded-card border-primary/30" data-testid="story-lead">
      <Link
        to="/news/$key"
        params={{ key: card.id }}
        className={cn("block space-y-2.5 rounded-card p-4 hover:bg-elevated/30 sm:p-5", OPEN)}
      >
        <span className="flex items-start gap-3.5">
          <StoryFace line={card} size={64} />
          <span className="min-w-0 flex-1 space-y-1.5">
            <h3
              className="text-pretty break-words text-title leading-snug md:text-[1.375rem]"
              lang={title.lang}
            >
              {whole(title.text)}
            </h3>
            <Foot line={card} now={now} />
          </span>
        </span>
        {body ? (
          <span className="block text-sm leading-relaxed text-foreground/90" lang={body.lang}>
            {whole(body.text)}
            <InSpanish said={body} />
          </span>
        ) : null}
        <span className="block break-words text-caption text-muted-foreground">
          {sourcesLine(outletsOf(card))}
        </span>
      </Link>
    </article>
  );
}

/** The lines the front shows before «Ver más»; one more alone is not worth a tap. */
const SHOWN = 6;

/** «Actualidad»: the news of football, what opens it with its sentence and the rest under it. */
export function StoriesBlock({
  lead,
  rest,
  now,
}: {
  lead: StoryCard | null;
  rest: readonly StoryCard[];
  now: number;
}) {
  const [all, setAll] = useState(false);
  if (!lead && rest.length === 0) return null;
  const shown = all || rest.length <= SHOWN + 1 ? rest : rest.slice(0, SHOWN);
  const hidden = rest.length - shown.length;
  return (
    <Block title={t("stories.title")} testId="news-general">
      {lead ? <StoryLead card={lead} now={now} /> : null}
      {rest.length > 0 ? <StoryList lines={shown} now={now} wide /> : null}
      {hidden > 0 ? (
        <button
          type="button"
          onClick={() => setAll(true)}
          className={buttonVariants({ variant: "secondary", block: true })}
          data-testid="news-general-more"
        >
          {t("stories.more", { count: hidden })}
        </button>
      ) : null}
    </Block>
  );
}

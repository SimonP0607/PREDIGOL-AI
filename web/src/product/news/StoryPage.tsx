/**
 * One piece of the news of football (UX-552; maqueta 09), as a match's news have theirs (UX-509): the news as its title and its sentence, in
 * PrediGol's own words, how sure it is and what that rests on, every outlet in the order they told it with its time and its link, the teams and
 * the players it names, one tap away, and what else there is on them. Never an article's text, title, author or picture. Behind FBI_NEWS_FEED
 * and FBI_NEWS_V2.
 */
import type { ReactNode } from "react";
import { useQuery } from "@tanstack/react-query";
import { Link } from "@tanstack/react-router";
import { ArrowLeft, ChevronRight, ExternalLink, Newspaper } from "lucide-react";
import { PlayerPhoto, TeamLogo } from "@/components/football/Logos";
import { LiveApiError } from "@/lib/api/v1/client";
import { isMissing } from "@/lib/api/v1/types_intelligence";
import type { StoryDetail } from "@/lib/api/v1/types_stories";
import { t as tg } from "@/lib/i18n";
import { formatRelative } from "@/lib/time";
import { track } from "@/lib/track";
import { EmptyState, ErrorState, SkeletonCards } from "@/product/shared/States";
import { whole } from "@/product/shared/whole";
import { ROW, Section, SourceRow } from "./ItemPage";
import { StatusChip } from "./NewsCard";
import { InSpanish, StoryFace, StoryList } from "./StoryParts";
import { t as ti } from "./itemText";
import {
  certaintyOf,
  essentialsOf,
  headlineOf,
  kindOf,
  lineOfRelated,
  namedBy,
  outletsOf,
  restsOn,
} from "./stories";
import { stories } from "./storiesApi";
import { t } from "./storyText";
import { useStoriesOn } from "./useStories";

export function StoryBody({ story, now = Date.now() }: { story: StoryDetail; now?: number }) {
  const title = headlineOf(story);
  const body = essentialsOf(story);
  const status = certaintyOf(story);
  const kind = kindOf(story);
  const rests = restsOn(story);
  const outlets = outletsOf(story);
  const link = outlets.find((s) => s.url);
  const named = namedBy(story);
  const related = story.related.items.map(lineOfRelated).filter((r) => headlineOf(r) !== null);
  return (
    <article className="flex flex-col gap-5" data-testid="story-page">
      <header className="space-y-2.5">
        <div className="flex items-center gap-3.5">
          <StoryFace line={story} size={52} />
          <p className="flex min-w-0 flex-wrap items-center gap-x-2 gap-y-1 text-caption text-muted-foreground">
            {status ? <StatusChip status={status} bare /> : null}
            {kind ? <span>{kind}</span> : null}
            <span>{formatRelative(story.latest_at, now)}</span>
          </p>
        </div>
        <h1
          className="text-pretty break-words font-display text-[1.5rem] font-semibold leading-tight tracking-[-0.01em] md:text-[1.75rem]"
          lang={title?.lang}
          data-testid="story-headline"
        >
          {title ? whole(title.text) : t("stories.untitled")}
        </h1>
        {body ? (
          <p className="leading-relaxed text-foreground/90" lang={body.lang}>
            {whole(body.text)}
            <InSpanish said={body} />
          </p>
        ) : null}
        {link?.url ? (
          <a
            href={link.url}
            target="_blank"
            rel="noopener noreferrer"
            onClick={() => track("news_link_clicked")}
            className="inline-flex min-h-11 max-w-full items-center justify-center gap-2 rounded-control border border-border-strong px-4 py-2 text-sm font-semibold hover:bg-elevated/60 max-sm:w-full"
            data-testid="story-read"
          >
            <span className="min-w-0 break-words">
              {tg("match.news.readAt", { source: link.name })}
              <span className="sr-only">{tg("match.news.newTab")}</span>
            </span>
            <ExternalLink aria-hidden className="h-4 w-4 shrink-0" />
          </a>
        ) : null}
      </header>

      {rests ? (
        <Section title={ti("newsitem.level.title")} testId="story-level">
          <div className="space-y-2 p-4">
            {status ? <StatusChip status={status} bare /> : null}
            <p className="text-sm leading-relaxed text-foreground/90">{rests}</p>
          </div>
        </Section>
      ) : null}

      {outlets.length > 0 ? (
        <Section title={ti("newsitem.sources.title")} testId="story-sources">
          <ol className="divide-y divide-border/60">
            {outlets.map((s) => (
              <SourceRow key={s.name} source={s} />
            ))}
          </ol>
        </Section>
      ) : null}

      {named.length > 0 ? (
        <Section title={t("stories.story.about")} testId="story-about">
          <ul className="divide-y divide-border/60">
            {named.map((n) => (
              <li key={`${n.type}-${n.id}`} data-testid="story-named" data-type={n.type}>
                <Link
                  {...(n.type === "team"
                    ? { to: "/teams/$teamId", params: { teamId: String(n.id) } }
                    : { to: "/players/$playerId", params: { playerId: String(n.id) } })}
                  className={ROW}
                >
                  {n.type === "team" ? (
                    <TeamLogo src={n.src} name={n.name} size={28} />
                  ) : (
                    <PlayerPhoto src={n.src} name={n.name} size={28} />
                  )}
                  <span className="min-w-0 flex-1 break-words text-sm font-semibold">{n.name}</span>
                  <ChevronRight aria-hidden className="h-4 w-4 shrink-0 text-subtle-foreground" />
                </Link>
              </li>
            ))}
          </ul>
        </Section>
      ) : null}

      {related.length > 0 ? (
        <section
          aria-label={t("stories.story.related")}
          data-testid="story-related"
          className="space-y-2"
        >
          <h2 className="px-1 text-subheading">{t("stories.story.related")}</h2>
          <StoryList lines={related} now={now} />
        </section>
      ) : null}

      <p className="px-1 text-caption text-muted-foreground" data-testid="story-rights">
        {ti("newsitem.rights")}
      </p>
    </article>
  );
}

const nothing = (title: string) => (
  <EmptyState page icon={<Newspaper aria-hidden className="h-6 w-6" />} title={title} />
);

/** What the API gave for the story: the story, or why it is not shown. */
export function StoryResult({
  data,
}: {
  data: StoryDetail | { missing_reason: string } | null | undefined;
}) {
  if (!data) return nothing(ti("newsitem.notFound.title"));
  if (isMissing(data))
    return (
      <div data-testid="story-hidden">
        {nothing(
          t(
            data.missing_reason === "retirado_por_derechos"
              ? "stories.story.withdrawn"
              : "stories.story.moderation",
          ),
        )}
      </div>
    );
  return <StoryBody story={data as StoryDetail} />;
}

export function StoryPage({ storyKey }: { storyKey: string }) {
  const open = useStoriesOn();
  const q = useQuery({
    queryKey: ["v1", "story", storyKey],
    queryFn: () => stories.story(storyKey),
    enabled: open,
    retry: false,
  });
  let content: ReactNode;
  if (!open) content = nothing(ti("newsitem.closed"));
  else if (q.isPending) content = <SkeletonCards count={3} />;
  else if (q.isError)
    content =
      q.error instanceof LiveApiError && q.error.status === 404 ? (
        nothing(ti("newsitem.notFound.title"))
      ) : (
        <ErrorState page error={q.error} onRetry={() => void q.refetch()} />
      );
  else content = <StoryResult data={q.data.data?.story} />;
  return (
    <div className="mx-auto flex w-full max-w-3xl flex-col gap-4" data-testid="story-view">
      <Link
        to="/news"
        className="tap-y relative inline-flex min-h-11 items-center gap-1 text-sm font-semibold text-primary"
        data-testid="story-back"
      >
        <ArrowLeft aria-hidden className="h-4 w-4" />
        {ti("newsitem.back")}
      </Link>
      {content}
    </div>
  );
}

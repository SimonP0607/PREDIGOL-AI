/**
 * The news of football as the pages ask for it (UX-552), behind FBI_NEWS_FEED and FBI_NEWS_V2: an answer that is not there - a switch off, the
 * news kept from readers, an older API - is simply none, never an error on a page that has its matches' news to show.
 */
import { useInfiniteQuery, useQuery } from "@tanstack/react-query";
import { useAuth } from "@/lib/auth/AuthProvider";
import type { StoriesQuery } from "@/lib/api/v1/types_stories";
import { stories } from "./storiesApi";
import { type StoryLine, headlineOf, lineOfHit, newsOfFront } from "./stories";

/** Whether the reader's news include the ones of no match. */
export function useStoriesOn(): boolean {
  const user = useAuth().user;
  return user?.news_feed === true && user?.news_v2 === true;
}

const FRESH = 5 * 60_000;

/** The front page of the news of football: what opens it, the rest and the reader's own. */
export function useStoriesFront(): ReturnType<typeof newsOfFront> & { pending: boolean } {
  const on = useStoriesOn();
  const q = useQuery({
    queryKey: ["v1", "stories", "front"],
    queryFn: () => stories.news(),
    enabled: on,
    refetchInterval: FRESH,
    retry: false,
  });
  return { ...newsOfFront(on ? q.data?.data?.front : null), pending: on && q.isPending };
}

/** Lines of a list asked for at a time. */
const PAGE = 20;

/** The stories a text or a team leaves, the newest first, a page at a time; nothing is asked while `query` is null. */
export function useStoryList(query: StoriesQuery | null): {
  lines: StoryLine[];
  total: number;
  pending: boolean;
  more: (() => void) | null;
  loading: boolean;
} {
  const on = useStoriesOn();
  const q = useInfiniteQuery({
    queryKey: ["v1", "stories", "list", query],
    queryFn: ({ pageParam }) => stories.news({ ...query, limit: PAGE, offset: pageParam }),
    initialPageParam: 0,
    getNextPageParam: (last) => last.data?.search?.next_offset ?? undefined,
    enabled: on && query !== null,
    staleTime: FRESH,
    retry: false,
  });
  const pages = (on && query !== null && q.data?.pages) || [];
  return {
    lines: pages
      .flatMap((p) => p.data?.search?.results.items ?? [])
      .map(lineOfHit)
      .filter((l) => headlineOf(l) !== null),
    total: pages[0]?.data?.search?.total ?? 0,
    pending: on && query !== null && q.isPending,
    more: pages.length > 0 && q.hasNextPage ? () => void q.fetchNextPage() : null,
    loading: q.isFetchingNextPage,
  };
}

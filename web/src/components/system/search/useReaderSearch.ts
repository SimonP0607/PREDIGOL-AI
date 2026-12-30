/**
 * The readers' search (AP-B07): `GET /search/v2` (C-10) in groups, from two characters, kept a minute. If v2 does not answer
 * (the route off, an error), the earlier `GET /search` answers instead, so the search never goes dark; going back is this hook
 * reading `useSearchHits` alone. The Spanish names of countries and competitions come from C-10 1.1 itself (the table of
 * AP-B02 is no longer asked here; the earlier `GET /search`, which has no aliases, still uses it).
 */
import { useQuery } from "@tanstack/react-query";
import { v1 } from "@/lib/api/v1/client";
import { useProfilesOpen, usePmReaderSwitches } from "@/lib/auth/AuthProvider";
import { storedSide } from "@/lib/sideMarks";
import { getTimeZone } from "@/lib/time";
import { staysHere } from "@/product/help/harm";
import { entriesOfV2, MIN_QUERY, suggestionsOfV2, withSides, type Entry } from "./model";
import { useSearchHits } from "./useSearchHits";

export interface ReaderAnswer {
  hits: Entry[] | undefined;
  /** «¿Quisiste decir…?»: only with no hit, only from v2. */
  suggestions: string[];
  pending: boolean;
  error: boolean;
  refetch: () => void;
}

/**
 * One question to C-10, with the reader's time zone: all the page knows of where they are, and enough for the team of their
 * country to go first among those of the same name (IA-638). In Colombia, «nacional» is Atlético Nacional.
 */
export function searchQuery(q: string) {
  const zone = getTimeZone();
  return {
    queryKey: ["v1", "search-v2", q, zone],
    queryFn: () => v1.searchV2(q, zone),
    staleTime: 60_000,
    retry: false,
  } as const;
}

export function useReaderSearch(term: string, enabled = true): ReaderAnswer {
  const q = term.trim();
  // what somebody the game is hurting writes is answered by the help and never leaves their phone (UX-591)
  const on = enabled && q.length >= MIN_QUERY && !staysHere(q);
  const profiles = useProfilesOpen();
  const { competitionPage } = usePmReaderSwitches();
  const res = useQuery({ ...searchQuery(q), enabled: on });
  // «arsenal femenino» is stored as «Arsenal W»: both are asked, and one list comes out (UX-549)
  const side = on ? storedSide(q) : null;
  const marked = useQuery({ ...searchQuery(side ?? ""), enabled: side !== null });
  // the earlier search answers only while v2 cannot; if neither can, the reader is told at once and not seven seconds later
  const older = useSearchHits(term, enabled && res.isError, false);
  const opened = { profiles, competitionPage };
  if (res.isError) {
    return {
      hits: older.hits,
      suggestions: [],
      pending: older.pending,
      error: older.error,
      refetch: older.refetch,
    };
  }
  const waiting = side !== null && marked.isPending;
  const own =
    res.data && !waiting
      ? entriesOfV2(
          side === null ? res.data.data : withSides(res.data.data, marked.data?.data, side),
          opened,
        )
      : undefined;
  const hits = !on ? [] : own;
  return {
    hits,
    suggestions: own && own.length === 0 ? suggestionsOfV2(res.data?.data) : [],
    pending: on && (res.isPending || waiting),
    error: false,
    refetch: () => void res.refetch(),
  };
}

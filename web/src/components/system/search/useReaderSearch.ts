/**
 * The readers' search (AP-B07): `GET /search/v2` (C-10) in groups, from two characters, kept a minute. If v2 does not answer
 * (the route off, an error), the earlier `GET /search` answers instead, so the search never goes dark; going back is this hook
 * reading `useSearchHits` alone. The Spanish names of countries and competitions come from C-10 1.1 itself (the table of
 * AP-B02 is no longer asked here; the earlier `GET /search`, which has no aliases, still uses it).
 */
import { keepPreviousData, useQuery } from "@tanstack/react-query";
import { v1 } from "@/lib/api/v1/client";
import { useProfilesOpen, usePmReaderSwitches } from "@/lib/auth/AuthProvider";
import { storedSide } from "@/lib/sideMarks";
import { getTimeZone } from "@/lib/time";
import { useDebounced } from "@/lib/useDebounced";
import { staysHere } from "@/product/help/harm";
import { entriesOfV2, MIN_QUERY, saysTyped, suggestionsOfV2, withSides, type Entry } from "./model";
import { useSearchHits } from "./useSearchHits";

const NOTHING: ReaderAnswer = {
  hits: [],
  suggestions: [],
  pending: false,
  error: false,
  here: false,
  refetch: () => {},
};

export interface ReaderAnswer {
  hits: Entry[] | undefined;
  /** «¿Quisiste decir…?»: only with no hit, only from v2. */
  suggestions: string[];
  pending: boolean;
  error: boolean;
  /** Somebody the game is hurting (UX-591): only the help answers it, and nobody else is asked. */
  here: boolean;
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
  const typed = term.trim();
  const here = enabled && typed.length >= MIN_QUERY && staysHere(typed);
  const on = enabled && typed.length >= MIN_QUERY && !here;
  // asked once the hand stops for a moment, as every other box of the page, and not once per letter (UX-592). What stays here has
  // nobody to wait for: a longer moment, so that «nothing found» is not said to somebody halfway through a sentence
  const q = useDebounced(typed, here ? 600 : 200);
  const asks = on && q.length >= MIN_QUERY && !staysHere(q);
  const profiles = useProfilesOpen();
  const { competitionPage } = usePmReaderSwitches();
  const res = useQuery({ ...searchQuery(q), enabled: asks, placeholderData: keepPreviousData });
  // «arsenal femenino» is stored as «Arsenal W»: both are asked, and one list comes out (UX-549)
  const side = asks ? storedSide(q) : null;
  const marked = useQuery({ ...searchQuery(side ?? ""), enabled: side !== null });
  // the earlier search answers only while v2 cannot; if neither can, the reader is told at once and not seven seconds later
  const older = useSearchHits(q, asks && res.isError, false);
  if (!on) return here ? { ...NOTHING, here, pending: q !== typed } : NOTHING;
  const opened = { profiles, competitionPage };
  const waiting = side !== null && marked.isPending;
  const own =
    res.data && !waiting
      ? entriesOfV2(
          side === null ? res.data.data : withSides(res.data.data, marked.data?.data, side),
          opened,
        )
      : undefined;
  const found = res.isError ? older.hits : own;
  // until the answer to what is typed comes, the rows of the last one that still say it stay: the list narrows, and does not blink
  const late = q !== typed || res.isPlaceholderData;
  const hits = late ? found?.filter((hit) => saysTyped(hit, typed)) : found;
  const error = res.isError && older.error;
  return {
    hits,
    suggestions: !late && own?.length === 0 ? suggestionsOfV2(res.data?.data) : [],
    pending: !error && (hits === undefined || (late && hits.length === 0)),
    error,
    here,
    refetch: res.isError ? older.refetch : () => void res.refetch(),
  };
}

/**
 * What a page asks for in a second turn, asked for in the first (UX-613). The parts of a match and of a player are drawn once its own answer
 * is here, and only then asked for theirs: on 31-dic-2026 the forecast of a match left 0.4 s late, and the matches of a player two seconds
 * late, when nobody had opened his page in a while. Their addresses only need the number that is in the page's own address.
 *
 * Each question is the one the part will ask, with its key and its way of trying again: the part finds it on its way or here, and it is
 * asked once.
 */
import { useQueryClient, type QueryClient, type QueryKey } from "@tanstack/react-query";
import { useEffect } from "react";

export interface Question {
  queryKey: QueryKey;
  queryFn: () => Promise<unknown>;
  staleTime?: number;
  retry?: boolean | number;
}

export function askAhead(client: QueryClient, questions: readonly Question[]): void {
  for (const { queryKey, queryFn, staleTime, retry } of questions)
    void client.prefetchQuery({
      queryKey,
      queryFn,
      ...(staleTime === undefined ? {} : { staleTime }),
      ...(retry === undefined ? {} : { retry }),
    });
}

/** Asks for all of them when the page opens and when its number changes. */
export function useAhead(number: string, questions: readonly Question[], on = true): void {
  const client = useQueryClient();
  useEffect(() => {
    if (on) askAhead(client, questions);
    // the questions are made again on each drawing; what they ask changes with the number alone
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [client, number, on]);
}

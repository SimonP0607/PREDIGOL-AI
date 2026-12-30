/** What the help says to what is typed in the search (UX-571), read only when `on`: the first time, its texts are fetched. */
import { useEffect, useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { live } from "@/lib/api/v1/queries";
import { usePush } from "@/product/push/usePush";
import { reachOf } from "@/product/help/reach";
import type { SaidByHelp } from "./help";

type Help = typeof import("./help");
let loaded: Help | null = null;

const NOTHING: SaidByHelp = { answers: [], crisis: null };

export function useSearchHelp(term: string, on: boolean): SaidByHelp & { pending: boolean } {
  const [help, setHelp] = useState<Help | null>(loaded);
  const [gone, setGone] = useState(false);
  const support = useQuery({ ...live.support, enabled: on, staleTime: 60_000 });
  const push = usePush(on);
  useEffect(() => {
    if (!on || help) return;
    let here = true;
    import("./help").then(
      (m) => {
        loaded = m;
        if (here) setHelp(m);
      },
      // no connection, or another version of the page: the search goes on without the help instead of waiting for it
      () => {
        if (here) setGone(true);
      },
    );
    return () => {
      here = false;
    };
  }, [on, help]);
  if (!on) return { ...NOTHING, pending: false };
  if (!help) return { ...NOTHING, pending: !gone };
  return {
    ...help.helpFor(
      term,
      { push: push.available, telegram: Boolean(support.data?.contact?.telegram_bot) },
      reachOf(support.data?.contact),
    ),
    pending: false,
  };
}

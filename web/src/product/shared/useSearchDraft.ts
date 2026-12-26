/**
 * A search as it is typed, and the search the list follows (Partidos, Cuotas): the list follows 200 ms after the last keystroke, and a
 * cleared box at once. A change from outside (Limpiar, a chip's «×», the back button) replaces what is typed - unless it is only what is
 * typed without its trailing space.
 */
import { useEffect, useState } from "react";

export const SEARCH_WAIT_MS = 200;

export function useSearchDraft(committed: string, commit: (query: string) => void) {
  const [draft, setDraft] = useState(committed);
  const [seen, setSeen] = useState(committed);
  if (committed !== seen) {
    setSeen(committed);
    if (committed !== draft.trim()) setDraft(committed);
  }
  useEffect(() => {
    if (draft.trim() === committed) return;
    if (!draft.trim()) {
      commit("");
      return;
    }
    const id = window.setTimeout(() => commit(draft), SEARCH_WAIT_MS);
    return () => window.clearTimeout(id);
  }, [draft, committed, commit]);
  return [draft, setDraft] as const;
}

/**
 * The browser's tab says what the page shows once it is known (UX-388): «E. Haaland · PrediGol», where the route's own title
 * (src/lib/i18n/head.ts) can only say «Jugador · PrediGol» - with four pages open, four tabs alike, and the same line in the history.
 */
import { useEffect } from "react";

/** Names the tab; returns how to give it back, unless another page has named it since. */
export function nameTab(doc: { title: string }, name: string): () => void {
  const before = doc.title;
  const mine = `${name} · PrediGol`;
  doc.title = mine;
  return () => {
    if (doc.title === mine) doc.title = before;
  };
}

export function useNamedTab(name: string | null | undefined): void {
  useEffect(() => (name ? nameTab(document, name) : undefined), [name]);
}

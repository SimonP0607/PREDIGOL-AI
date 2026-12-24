/**
 * The figures of a running text, each in one piece: a score, a formation, a season («2–1», «3-5-2», «2026-27»), a percentage or «35 de
 * cada 100». A browser may end a line after the hyphen or before the «%», and the reader got «3-» on one line and «5-2» on the next
 * (UX-421); or a last line with «100).» alone (UX-443).
 */
import type { ReactNode } from "react";

const FIGURES = /(\d+(?:[–-]\d+)+|\d+(?:[.,]\d+)?[ \u00a0]%|\d+ (?:de cada|in) \d+)/;

export function whole(text: string): ReactNode {
  const parts = text.split(FIGURES);
  if (parts.length === 1) return text;
  return parts.map((part, i) =>
    i % 2 === 1 ? (
      <span key={i} className="whitespace-nowrap">
        {part}
      </span>
    ) : (
      part
    ),
  );
}

/**
 * What a running text never cuts at the end of a line: a score, a formation, a season («2–1», «3-5-2», «2026-27»), a percentage,
 * «35 de cada 100», an hour with its «a. m.», and a player's initial with his surname. A browser may end a line after the hyphen or before the «%», and the
 * reader got «3-» on one line and «5-2» on the next (UX-421); a last line with «100).» alone (UX-443); or «…ni con L. Coyle. O.» and
 * «McBurnie» under it (UX-448).
 */
import type { ReactNode } from "react";

const PIECES =
  /(\d+(?:[–-]\d+)+|\d+(?:[.,]\d+)?[ \u00a0]%|\d+ (?:de cada|in) \d+|\d{1,2}:\d{2}[ \u00a0][ap]\.[ \u00a0]?m\.|(?:\p{Lu}\. )+\p{L}[\p{L}'’-]*)/u;

export function whole(text: string): ReactNode {
  const parts = text.split(PIECES);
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

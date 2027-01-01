/**
 * How the first visit's JS is cut (UX-366), for `vite.config.ts`. Left to itself the bundler makes 108 files of it, and most of the app
 * imports some piece that a deploy renames even when what it holds is the same: a returning reader downloaded half of the startup again
 * after every deploy, and most of each screen. Here a piece changes only when what it holds does:
 *
 *   react    React
 *   libs     the other libraries, without the icons: which ones there are changes with the app
 *   words…   the Spanish words, which only the entry names (src/lib/i18n/spanish.ts), in three: a deploy changes one or two of their
 *            files, those of a match more than any other
 *   app      the modules every screen shares
 *   index    the entry: the routes' names, the root and what puts the words in place
 *
 * Only what the first visit brings anyway is grouped (`$initial`); a screen's own code stays as the bundler cuts it. All but the icons that
 * more than one screen draws (UX-621): one file each, of 300 bytes, they were a quarter of what a page asked for, and on a network that
 * Chrome takes for slow it asks for ten at a time. In one, 8 KB, whichever the page.
 */
const PACKAGE = /[\\/]node_modules[\\/]/;
/** The framework's own entry imports the app: in `libs` it would take everything with it. */
const FRAMEWORK_ENTRY = /[\\/]node_modules[\\/]@tanstack[\\/](?:react-start|start-)/;
const REACT = /[\\/]node_modules[\\/](?:react|react-dom|scheduler)[\\/]/;
const ICONS = /[\\/]node_modules[\\/]lucide-react[\\/]/;
const WORDS = /[\\/]src[\\/]locales[\\/]es[\\/](\w+)\.json$/;
const OF_A_MATCH = /^(?:match|matches|center|markets|stats|live|intelligence|profiles)$/;
const OF_THE_PICKS = /^(?:records|picks|parlays|odds|explorer|explain|home|transparency)$/;
const ENTRY =
  /[\\/]src[\\/](?:routes[\\/]|routeTree\.gen\.ts|router\.tsx|start\.ts|lib[\\/]i18n[\\/]spanish\.ts)/;
const OURS = /[\\/]src[\\/]/;

const PIECES = ["react", "libs", "words-match", "words-picks", "words", "app"] as const;

/** The piece a module of the first visit goes to; null is the entry. */
export function startupPiece(id: string): (typeof PIECES)[number] | null {
  if (REACT.test(id)) return "react";
  if (ICONS.test(id)) return "app";
  if (PACKAGE.test(id)) return FRAMEWORK_ENTRY.test(id) ? null : "libs";
  const words = WORDS.exec(id)?.[1];
  if (words) {
    if (OF_A_MATCH.test(words)) return "words-match";
    return OF_THE_PICKS.test(words) ? "words-picks" : "words";
  }
  return OURS.test(id) && !ENTRY.test(id) ? "app" : null;
}

const INITIAL: Array<"$initial"> = ["$initial"];

/** For `codeSplitting.groups`: the libraries first, so that no other piece takes them as something it depends on. */
export const startupGroups = [
  ...PIECES.map((name, i) => ({
    name,
    test: (id: string) => startupPiece(id) === name,
    tags: INITIAL,
    priority: PIECES.length - i,
  })),
  // after them: an icon of the first visit is already in `app`
  { name: "icons", test: (id: string) => ICONS.test(id), minShareCount: 2, priority: 0 },
];

/**
 * The player's profile tabs and how a position reads (UX-327). Kept apart from playerModel.ts: the route and the squad
 * grouping load at start-up, and only these few lines come with them.
 */
export type PlayerTab = "summary" | "matches" | "stats" | "career";
export const PLAYER_TABS: readonly PlayerTab[] = ["summary", "matches", "stats", "career"];

export function parsePlayerTab(raw: unknown): PlayerTab {
  return PLAYER_TABS.includes(raw as PlayerTab) ? (raw as PlayerTab) : "summary";
}

export type PositionKey = "Goalkeeper" | "Defender" | "Midfielder" | "Attacker";

const LETTERS: Record<string, PositionKey> = {
  G: "Goalkeeper",
  D: "Defender",
  M: "Midfielder",
  F: "Attacker",
};

const WORDS: Record<string, PositionKey> = {
  goalkeeper: "Goalkeeper",
  defender: "Defender",
  midfielder: "Midfielder",
  attacker: "Attacker",
  forward: "Attacker",
};

/**
 * The provider names a position with a word on a profile («Attacker») and with a letter on a line-up («F»): both read the
 * same. Null when it is neither - never guessed.
 */
export function positionKey(raw: string | null | undefined): PositionKey | null {
  const s = (raw ?? "").trim();
  if (!s) return null;
  return LETTERS[s.toUpperCase()] ?? WORDS[s.toLowerCase()] ?? null;
}

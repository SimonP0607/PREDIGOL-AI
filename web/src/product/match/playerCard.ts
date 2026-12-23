/**
 * What a player's card in the line-ups says of the match (lámina J05; UX-345), pure: the eight figures of an outfield player, the four of
 * who kept goal, and what the match's events name him for, with their minutes.
 */
import type { MatchEvent, PlayerLine } from "@/lib/api/v1/types_center";
import { localInt } from "@/lib/i18n/format";
import { t } from "@/product/shared/matchSheetsText";
import { eventKind } from "./model";

// ── The events that name him ────────────────────────────────────────────────

const SHOWN = ["goal", "penalty", "ownGoal", "yellow", "secondYellow", "red"] as const;

export type MomentKind = (typeof SHOWN)[number] | "subIn" | "subOut";

export interface PlayerMoment {
  kind: MomentKind;
  /** «34′», «45+2′». */
  at: string;
}

/**
 * Each player's goals, cards and substitution with their minute, in the order of the match, by his id. A substitution names two: who goes
 * off (`player`) and who comes on (`assist`), as the API writes them (UX-413).
 */
export function momentsByPlayer(events: readonly MatchEvent[]): Map<number, PlayerMoment[]> {
  const out = new Map<number, PlayerMoment[]>();
  const add = (id: number | null | undefined, kind: MomentKind | undefined, e: MatchEvent) => {
    if (id == null || !kind) return;
    const at = e.extra_minute ? `${e.minute}+${e.extra_minute}′` : `${e.minute}′`;
    out.set(id, [...(out.get(id) ?? []), { kind, at }]);
  };
  for (const e of events) {
    const kind = eventKind(e);
    if (kind === "sub") {
      add(e.player_id, "subOut", e);
      add(e.assist_id, "subIn", e);
    } else
      add(
        e.player_id,
        SHOWN.find((k) => k === kind),
        e,
      );
  }
  return out;
}

// ── His figures ─────────────────────────────────────────────────────────────

export type FigureKey =
  | "goals"
  | "assists"
  | "shots"
  | "shotsOn"
  | "keyPasses"
  | "dribbles"
  | "duels"
  | "foulsDrawn"
  | "saves"
  | "conceded"
  | "passes";

export interface CardFigure {
  key: FigureKey;
  /** As it is read: «4», «2/3», «—» when the provider does not measure it. */
  text: string;
  /** For the singular or the plural of its name; null when not measured. */
  count: number | null;
}

type Count = number | null | undefined;

const single = (key: FigureKey, v: Count): CardFigure => ({
  key,
  text: v === null || v === undefined ? "—" : localInt(v),
  count: v ?? null,
});

/** «2/3»: what came off of what he tried; «0» when he tried none, never «0/0». */
const share = (key: FigureKey, done: Count, tried: Count): CardFigure =>
  done === null || done === undefined || tried === null || tried === undefined
    ? single(key, null)
    : tried === 0
      ? single(key, 0)
      : { key, text: `${localInt(done)}/${localInt(tried)}`, count: tried };

/** He was on the pitch: a substitute who never came on has no figures of the match. */
export const played = (line: PlayerLine | null | undefined): line is PlayerLine =>
  (line?.minutes ?? 0) > 0;

export function cardFigures(line: PlayerLine): CardFigure[] {
  const goals = single("goals", line.goals);
  const assists = single("assists", line.assists);
  const duels = share("duels", line.duels_won, line.duels_total);
  if ((line.position_played ?? "").toUpperCase() === "G")
    return [
      single("saves", line.saves),
      single("conceded", line.goals_conceded),
      single("passes", line.passes),
      duels,
      // a goalkeeper's goal or assist is news; his zeros are not
      ...[goals, assists].filter((f) => (f.count ?? 0) > 0),
    ];
  return [
    goals,
    assists,
    single("shots", line.shots),
    single("shotsOn", line.shots_on),
    single("keyPasses", line.key_passes),
    share("dribbles", line.dribbles_success, line.dribbles_attempts),
    duels,
    single("foulsDrawn", line.fouls_drawn),
  ];
}

// ── Who he is ───────────────────────────────────────────────────────────────

const POSITION: Record<string, string> = {
  G: "goalkeeper",
  GOALKEEPER: "goalkeeper",
  D: "defender",
  DEFENDER: "defender",
  M: "midfielder",
  MIDFIELDER: "midfielder",
  F: "forward",
  ATTACKER: "forward",
};

/** The word for a position, as the line-up («F») or the player's file («Attacker») gives it; null for one we do not know. */
export function positionKey(raw: string | null | undefined): string | null {
  return POSITION[(raw ?? "").trim().toUpperCase()] ?? null;
}

/** «Delantero · 9» over his name and «Manchester City · titular · 90′» under it; what is not known is left out. */
export function cardLines({
  position,
  number,
  team,
  line,
}: {
  position?: string | null | undefined;
  number?: number | null | undefined;
  team?: string | null | undefined;
  line?: PlayerLine | null | undefined;
}): { over: string; under: string } {
  const word = positionKey(position ?? line?.position_played);
  const role =
    played(line) && line.substitute !== null
      ? t(`matchsheets.playerCard.${line.substitute ? "cameOn" : "started"}`, {
          minutes: line.minutes ?? 0,
        })
      : null;
  return {
    over: [word ? t(`matchsheets.playerCard.position.${word}`) : null, number ?? null]
      .filter((x) => x !== null)
      .join(" · "),
    under: [team, role].filter(Boolean).join(" · "),
  };
}

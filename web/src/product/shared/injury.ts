/**
 * The reason a player is out, in the reader's words (decision of the owner of 21-dic-2026: the injury and the reason of an absence
 * are shown, as the data provider gives them; UX-342). The provider writes them in English and in a few shapes: a part of the body and
 * «Injury» («Ankle Injury», «Hip/Thigh Injury»), a bare part («Hamstring») or a word («Knock», «Illness», «Yellow Cards»). Known
 * ones are said in the reader's language; anything else is shown as the provider wrote it, never guessed.
 */
import type { PlayerSidelined } from "@/lib/api/v1/types_center";
import { t } from "./matchSheetsText";

const PARTS = [
  "ankle",
  "foot",
  "hip",
  "knee",
  "groin",
  "thigh",
  "hamstring",
  "calf",
  "back",
  "shoulder",
  "head",
  "achilles",
  "wrist",
  "hand",
  "arm",
  "elbow",
  "neck",
  "toe",
  "leg",
  "rib",
  "face",
  "abdominal",
  "adductor",
] as const;
export type BodyPart = (typeof PARTS)[number];

const WORDS: Record<string, string> = {
  injury: "injury",
  "muscle injury": "muscle",
  "muscular injury": "muscle",
  knock: "knock",
  illness: "illness",
  "health problems": "illness",
  sick: "illness",
  inactive: "inactive",
  tendonitis: "tendonitis",
  "tendon irritation": "tendon",
  "yellow cards": "yellowCards",
  "red card": "redCard",
  suspended: "suspended",
  suspension: "suspended",
  "personal reasons": "personal",
  "coach's decision": "coach",
  "lack of fitness": "fitness",
  "broken leg": "brokenLeg",
  concussion: "concussion",
  surgery: "surgery",
};

export type InjuryReading =
  | { kind: "word"; key: string }
  | { kind: "parts"; parts: BodyPart[] }
  | { kind: "raw"; text: string };

/** What the provider's text says, read without guessing; null without one. */
export function readInjury(raw: string | null | undefined): InjuryReading | null {
  const text = (raw ?? "").trim();
  if (!text) return null;
  const low = text.toLowerCase();
  const word = WORDS[low];
  if (word) return { kind: "word", key: word };
  const body = low.replace(/\s+injury$/, "");
  const pieces = body.split(/\s*\/\s*/);
  if (pieces.every((p) => (PARTS as readonly string[]).includes(p)))
    return { kind: "parts", parts: pieces as BodyPart[] };
  return { kind: "raw", text };
}

/** The reason in the reader's language: «Lesión de tobillo», «Golpe», «Sanción por amarillas»; else as the provider wrote it. */
export function injuryLabel(raw: string | null | undefined): string | null {
  const r = readInjury(raw);
  if (!r) return null;
  if (r.kind === "raw") return r.text;
  if (r.kind === "word") return t(`matchsheets.injury.word.${r.key}`);
  const parts = r.parts.map((p) => t(`matchsheets.injury.part.${p}`));
  const said = t("matchsheets.injury.ofParts", { parts: parts.join(t("matchsheets.injury.or")) });
  return said.charAt(0).toUpperCase() + said.slice(1);
}

export interface CurrentAbsence {
  state: "out" | "doubt";
  reason: string | null;
  /** The match he misses or is doubtful for (from the absences), else null. */
  fixtureAt: string | null;
  /** Since when he is out (from the injury list), else null. */
  since: string | null;
  /** Until when, as the provider expects it, else null. */
  until: string | null;
}

/**
 * Whether he is out or doubtful now: the first absence of a match still to be played, or an injury that has started and not ended.
 * Null when nothing says so - and then nothing is said: «Apto» is never claimed on the provider's silence.
 */
export function currentAbsence(
  absences: ReadonlyArray<{
    kickoff_at: string | null;
    type: string | null;
    reason: string | null;
  }>,
  sidelined: readonly PlayerSidelined[],
  now: number = Date.now(),
): CurrentAbsence | null {
  const next = absences
    .filter((a) => a.kickoff_at && Date.parse(a.kickoff_at) >= now)
    .sort((a, b) => Date.parse(a.kickoff_at!) - Date.parse(b.kickoff_at!))[0];
  const today = new Date(now).toISOString().slice(0, 10);
  const open = sidelined
    .filter((s) => s.start && s.start <= today && (!s.end || s.end >= today))
    .sort((a, b) => (b.start ?? "").localeCompare(a.start ?? ""))[0];
  if (next) {
    const doubt = /question|doubt/i.test(next.type ?? "");
    return {
      state: doubt ? "doubt" : "out",
      reason: next.reason,
      fixtureAt: next.kickoff_at,
      since: open?.start ?? null,
      until: open?.end ?? null,
    };
  }
  if (open)
    return {
      state: "out",
      reason: open.type,
      fixtureAt: null,
      since: open.start,
      until: open.end,
    };
  return null;
}

/** His injuries and absences of the provider's list, newest first; the ones without a start date last. */
export function injuryHistory(sidelined: readonly PlayerSidelined[]): PlayerSidelined[] {
  return sidelined
    .filter((s) => s.type)
    .sort((a, b) => (b.start ?? "").localeCompare(a.start ?? ""));
}

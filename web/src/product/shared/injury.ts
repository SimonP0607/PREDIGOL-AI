/**
 * The reason a player is out, in the reader's words (decision of the owner of 21-dic-2026: the injury and the reason of an absence
 * are shown, as the data provider gives them; UX-342), and whether he is out now (UX-343).
 *
 * The provider writes the reasons in English and in a few shapes: a part of the body and «Injury» («Ankle Injury», «Hip/Thigh
 * Injury»), a bare part («Hamstring»), what happened to it («Sprained Ankle», «Thigh Problems», «Back Bruise») or a phrase («Knock»,
 * «Jumpers Knee», «Yellow Cards»). The ones it writes in production are said in the reader's language; anything else is shown as
 * the provider wrote it, never guessed.
 */
import type { PlayerSidelined } from "@/lib/api/v1/types_center";
import { t } from "./matchSheetsText";

/** The provider's word for a part of the body → our key. */
const PARTS: Record<string, BodyPart> = {
  ankle: "ankle",
  foot: "foot",
  heel: "heel",
  hip: "hip",
  knee: "knee",
  groin: "groin",
  thigh: "thigh",
  hamstring: "hamstring",
  "hamstring muscle": "hamstring",
  calf: "calf",
  shin: "shin",
  back: "back",
  shoulder: "shoulder",
  head: "head",
  neck: "neck",
  chest: "chest",
  "achilles tendon": "achilles",
  achilles: "achilles",
  wrist: "wrist",
  hand: "hand",
  finger: "finger",
  arm: "arm",
  elbow: "elbow",
  toe: "toe",
  leg: "leg",
  rib: "rib",
  ribs: "rib",
  face: "face",
  facial: "face",
  abdominal: "abdominal",
  adductor: "adductor",
  gluteal: "gluteal",
  "lower back": "lowerBack",
  collarbone: "collarbone",
  nose: "nose",
  fibula: "fibula",
  calfbone: "fibula",
  shinbone: "tibia",
  jawbone: "jaw",
  jaw: "jaw",
  pelvis: "pelvis",
};
export type BodyPart =
  | "ankle"
  | "foot"
  | "heel"
  | "hip"
  | "knee"
  | "groin"
  | "thigh"
  | "hamstring"
  | "calf"
  | "shin"
  | "back"
  | "lowerBack"
  | "shoulder"
  | "head"
  | "neck"
  | "chest"
  | "achilles"
  | "wrist"
  | "hand"
  | "finger"
  | "arm"
  | "elbow"
  | "toe"
  | "leg"
  | "rib"
  | "face"
  | "abdominal"
  | "adductor"
  | "gluteal"
  | "collarbone"
  | "nose"
  | "fibula"
  | "tibia"
  | "jaw"
  | "pelvis";

/** The provider's whole phrases → our key. */
const WORDS: Record<string, string> = {
  injury: "injury",
  injured: "injury",
  "injured doubtful": "doubtful",
  "muscle injury": "muscle",
  "muscular injury": "muscle",
  "muscle bruise": "muscleBruise",
  contusion: "contusion",
  knock: "knock",
  "dead leg": "deadLeg",
  "gashed leg": "gashedLeg",
  wound: "wound",
  "lower-body injury": "lowerBody",
  "face injury": "facial",
  "facial injury": "facial",
  "abdominal injury": "abdominalInjury",
  "achilles injury": "achillesInjury",
  "achilles tendon injury": "achillesInjury",
  "lower back injury": "lumbar",
  "finger injury": "finger",
  "toe injury": "toe",
  "rib injury": "ribs",
  "ribs injury": "ribs",
  "eye injury": "eye",
  "tooth injury": "tooth",
  "acl knee injury": "acl",
  "lcl knee injury": "lcl",
  "mcl knee injury": "mcl",
  "cruciate ligament rupture": "cruciate",
  "jumpers knee": "jumpersKnee",
  "jumper's knee": "jumpersKnee",
  concussion: "concussion",
  hernia: "hernia",
  tendonitis: "tendonitis",
  "tendon irritation": "tendon",
  surgery: "surgery",
  operation: "surgery",
  illness: "illness",
  sick: "illness",
  virus: "virus",
  appendicitis: "appendicitis",
  tonsillitis: "tonsillitis",
  "stomach disorder": "stomach",
  "health problems": "health",
  "medical condition": "medical",
  "yellow card": "yellowCards",
  "yellow cards": "yellowCards",
  "red card": "redCard",
  "red card suspended": "redCard",
  suspended: "suspended",
  suspension: "suspended",
  "personal reasons": "personal",
  "disciplinary reasons": "disciplinary",
  doping: "doping",
  "escape clause": "contract",
  "coach's decision": "coach",
  fitness: "fitness",
  "lack of fitness": "fitness",
  "lacking match fitness": "fitness",
  rest: "rest",
  inactive: "inactive",
  "international duty": "nationalTeam",
  "national selection": "nationalTeam",
  "loan agreement": "loan",
  "transfer negotiations": "transfer",
  unknown: "unknown",
};

/** What happened to the part, by the shape of the phrase; the bare part and «… Injury» come last. */
const SHAPES: readonly (readonly [RegExp, InjuryShape])[] = [
  [/^bruise on the (.+)$/, "bruise"],
  [/^(.+) bruise$/, "bruise"],
  [/^(.+) problems?$/, "problems"],
  [/^broken (.+)$/, "broken"],
  [/^sprained (.+)$/, "sprained"],
  [/^(.+) strain$/, "strain"],
  [/^(.+?)(?: injury)?$/, "injury"],
];
export type InjuryShape = "injury" | "bruise" | "problems" | "broken" | "sprained" | "strain";

export type InjuryReading =
  | { kind: "word"; key: string }
  | { kind: "parts"; shape: InjuryShape; parts: BodyPart[] }
  | { kind: "raw"; text: string };

/** What the provider's text says, read without guessing; null without one. */
export function readInjury(raw: string | null | undefined): InjuryReading | null {
  const text = (raw ?? "").trim();
  if (!text) return null;
  const low = text
    .toLowerCase()
    .replace(/[’`]/g, "'")
    .replace(/\s+/g, " ")
    // the ligament after the part or before it: «Knee Injury - ACL» is «ACL Knee Injury» (UX-410)
    .replace(/^(.+ injury) - ([a-z]+)$/, "$2 $1");
  const word = WORDS[low];
  if (word) return { kind: "word", key: word };
  for (const [re, shape] of SHAPES) {
    const body = re.exec(low)?.[1];
    if (!body) continue;
    const parts = body.split(/\s*\/\s*/).map((p) => PARTS[p]);
    if (parts.every((p) => p !== undefined)) return { kind: "parts", shape, parts };
  }
  return { kind: "raw", text };
}

/** The reason in the reader's language: «Lesión de tobillo», «Golpe», «Sanción por amarillas»; else as the provider wrote it. */
export function injuryLabel(raw: string | null | undefined): string | null {
  const r = readInjury(raw);
  if (!r) return null;
  if (r.kind === "raw") return r.text;
  if (r.kind === "word") return t(`matchsheets.injury.word.${r.key}`);
  // «Lesión de tobillo o pie», but «Molestias en el muslo»: every other shape takes the part with its article
  const form = r.shape === "injury" ? "part" : "at";
  const names = r.parts.map((p) => t(`matchsheets.injury.${form}.${p}`));
  const said = t(`matchsheets.injury.shape.${r.shape}`, {
    parts: names.join(t("matchsheets.injury.or")),
  });
  return said.charAt(0).toUpperCase() + said.slice(1);
}

export interface CurrentAbsence {
  state: "out" | "doubt";
  reason: string | null;
  /** The match he misses or is doubtful for, else null. */
  fixtureAt: string | null;
  /** Since when he is out: only when he has not played since, else null. */
  since: string | null;
  /** Until when, as the provider expects it, else null. */
  until: string | null;
}

/** The API lists a player's 25 furthest absences (`PLAYER_ABSENCES`). */
const LISTED = 25;
/** An absence of a match further away than this does not say he is out now (a postponed match keeps the old one). */
const NEAR = 21 * 24 * 3_600_000;

/**
 * Whether the provider says he is out or doubtful NOW (UX-343). Two things say it, and nothing else:
 *   - an absence of a match still to be played, within three weeks;
 *   - a period out with an end date still to come, when he has not played since it began.
 * A period without an end says nothing by itself: the provider leaves old ones open for good (measured on 21-dic: 33 of the 35 players
 * of a sample with one had played after it). Null when nothing says so, and then nothing is said: «Apto» is never claimed.
 */
export function currentAbsence(
  absences: ReadonlyArray<{
    kickoff_at: string | null;
    type: string | null;
    reason: string | null;
  }>,
  sidelined: readonly PlayerSidelined[],
  /** The kick-offs of the matches he played (minutes > 0). */
  played: readonly string[],
  now: number = Date.now(),
): CurrentAbsence | null {
  const upcoming = absences
    .filter((a) => a.kickoff_at && Date.parse(a.kickoff_at) >= now)
    .sort((a, b) => Date.parse(a.kickoff_at!) - Date.parse(b.kickoff_at!));
  // a full list of matches to come: he misses them all and the nearest ones fell off it, so no match is named
  const cut = absences.length >= LISTED && upcoming.length === absences.length;
  const next = upcoming.find((a) => cut || Date.parse(a.kickoff_at!) <= now + NEAR);

  const today = new Date(now).toISOString().slice(0, 10);
  const last = played.reduce((max, k) => (k.slice(0, 10) > max ? k.slice(0, 10) : max), "");
  const standing = sidelined
    .filter((s) => s.start && s.start <= today && last <= s.start && (!s.end || s.end >= today))
    .sort((a, b) => (b.start ?? "").localeCompare(a.start ?? ""));

  if (next) {
    // the same reason in the reader's words: the two lists do not always write it alike («Knee Injury - ACL», «ACL Knee Injury»)
    const same = (s: PlayerSidelined) => injuryLabel(s.type) === injuryLabel(next.reason);
    const period = standing.find(same);
    return {
      state: /question|doubt/i.test(next.type ?? "") ? "doubt" : "out",
      reason: next.reason,
      fixtureAt: cut ? null : next.kickoff_at,
      since: period?.start ?? null,
      until: period?.end ?? null,
    };
  }
  const period = standing.find((s) => s.end);
  if (!period) return null;
  return {
    state: "out",
    reason: period.type,
    fixtureAt: null,
    since: period.start,
    until: period.end,
  };
}

/** His injuries and absences of the provider's list, newest first; the ones without a start date last. */
export function injuryHistory(sidelined: readonly PlayerSidelined[]): PlayerSidelined[] {
  return sidelined
    .filter((s) => s.type)
    .sort((a, b) => (b.start ?? "").localeCompare(a.start ?? ""));
}

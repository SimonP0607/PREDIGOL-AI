/**
 * The phases of a competition's format by their name (UX-392), from the provider's words for their rounds: «Todos contra todos»,
 * «Cuadrangulares», «De 1/64 de final a semifinales». Pure.
 */
import type { FormatStep } from "@/lib/api/v1/types_competition_format";
import { getLocale } from "@/lib/i18n";
import { stageLabel } from "@/product/shared/rounds";
import { t } from "./text";

export const say = (key: string, vars?: Parameters<typeof t>[1]) =>
  t(`competitions.format.${key}`, vars);

/** A phase as the page shows it: one of the regulation, or several knock-out rounds in a row that are played the same way. */
export interface Phase extends FormatStep {
  parts: FormatStep[];
}

export interface PhaseContext {
  /** «Apertura», when the provider files the rounds under it. */
  lead: string | null;
  /** The phase is the only one of its block. */
  alone: boolean;
  /** The phases the best of the table before them skip: the provider names them as the round they are not. */
  playOff: ReadonlySet<FormatStep>;
}

export const isKnockout = (s: FormatStep) => s.kind === "knockout";

/** «Octavos de final» inside a sentence; «UEFA», «1/32 de final» and «Conference League group» stay as they are. */
export const inside = (w: string) =>
  /^(?:[A-ZÁÉÍÓÚ]{2}|\d|Conference League)/.test(w) ? w : w.charAt(0).toLowerCase() + w.slice(1);

/** «a, b y c». */
export function joined(words: readonly string[]): string {
  const [first = "", ...rest] = words;
  const last = rest.pop();
  return last === undefined ? first : say("and", { list: [first, ...rest].join(", "), last });
}

const LEFT: Record<string, number> = { "Quarter-finals": 8, "Semi-finals": 4, Final: 2 };
/** The teams left at a knock-out round, which orders them; two names for the same number are the same round. Null for any other label. */
export function teamsLeft(label: string): number | null {
  const of = /^Round of (\d+)$/.exec(label)?.[1];
  return of ? Number(of) : (LEFT[label] ?? null);
}
/** The part of a round's name that says which one it is: «Semi-finals» of «Promotion Play-offs - Semi-finals». */
export const roundIn = (label: string) =>
  label.split(/\s+-\s+/).find((part) => teamsLeft(part) !== null) ?? null;

const REPLAY = / Replays?$/;
/** The provider's ways of saying just «play-offs»: «Play Offs», «Playoff round», the UEFA's «Knockout Round Play-offs». */
const PLAY_OFFS = /^(?:knockout round )?play-?\s?offs?(?: round)?$/i;
/** What says only that it is a play-off, which the title of its block says already. */
const PLAY_OFF =
  /play-?\s?(?:offs?|out)|^relegation(?: round)?$|^promotion$|^knock-?out$|^J3-JFL$/i;

const HALF = /^(Championship|Promotion|Relegation|Conference League) (?:Round|Group)$/;
/** The groups a league splits into: «Championship», «Relegation». */
export const halvesOf = (labels: readonly string[]) =>
  labels.flatMap((l) => HALF.exec(l)?.[1] ?? []);
/** «Grupo por el título». */
export const halfLabel = (half: string) => stageLabel(`${half} Group`);

/** The leagues of a competition that are played at the same time: «League B» of the Nations League. */
export const isParallel = (s: FormatStep) => s.rounds.some((r) => /^League [A-Z]$/.test(r));

/** «Apertura - Quarter-finals» and «Apertura Quadrangular» in the Apertura: «Quarter-finals», «Quadrangular». */
export function own(label: string, lead: string | null): string {
  const rest =
    lead && label.startsWith(lead) ? label.slice(lead.length).replace(/^[\s-]+/, "") : label;
  // «1/8-finals» is the «Round of 16»
  return rest.replace(/^1\/(\d+)-finals$/, (_, n: string) => `Round of ${Number(n) * 2}`);
}

/** The rounds of a knock-out phase, each once and in order: the provider names many in two ways, and the regulation read has both. */
export function roundsOf(step: FormatStep, c: PhaseContext): string[] {
  const labels = step.rounds.map((r) => own(r, c.lead));
  const known: string[] = [];
  let before = Infinity;
  for (const label of labels) {
    const round = roundIn(label);
    const left = round === null ? null : teamsLeft(round);
    if (round === null || left === null || left >= before) continue;
    before = left;
    known.push(round);
  }
  // the UEFA's play-offs come before its last sixteen, and the provider also files them as «Round of 32»
  const uefa = labels[0] !== undefined && /^knockout round/i.test(labels[0]);
  if (known.length > 0)
    return c.playOff.has(step) || uefa
      ? ["Play-offs", ...known.filter((r) => (uefa ? r !== "Round of 32" : r !== known[0]))]
      : known;
  // a replay is said with what decides a level match, and a play-off in the title of its block
  const others = labels.filter(
    (l) => !REPLAY.test(l) && (step.stake === "title" || !PLAY_OFF.test(l)),
  );
  return [...new Set((others.length > 0 ? others : labels).map(plainPlayOffs))];
}

const plainPlayOffs = (label: string) => (PLAY_OFFS.test(label) ? "Play-offs" : label);

/** The rounds with a number, which go in one name when they follow each other. */
const NUMBERED: ReadonlyArray<readonly [string, RegExp]> = [
  [
    "qualifying",
    /^(?:(\d)\w\w Qualifying Round|Qualification Round (\d)|(\d)\w\w Round Qualifying)$/,
  ],
  ["preliminary", /^(\d)\w\w Preliminary Round$/],
  ["round", /^(\d)\w\w Round$/],
];
/** This many rounds in a row, the final apart, are said by the first and the last. */
const A_RUN = 4;
const OF_FINAL = " de final";

/**
 * Several rounds in one name: «Rondas previas 1 a 3 y play-offs», «Play-offs, octavos y cuartos», «De 1/64 a octavos de final». The
 * replays of a round are not named beside others.
 */
export function together(all: readonly string[]): string {
  const played = all.filter((l) => !REPLAY.test(l));
  const labels = played.length > 0 ? played : all;
  const words: string[] = [];
  for (const [kind, pattern] of NUMBERED) {
    const his = labels.filter((l) => pattern.test(l));
    const numbers = his.map((l) => Number(/\d/.exec(l)?.[0]));
    const [from, to] = [Math.min(...numbers), Math.max(...numbers)];
    if (from < to)
      words.push(say(`rounds.${kind}.${to - from === 1 ? "two" : "many"}`, { from, to }));
    else if (his[0] !== undefined) words.push(stageLabel(his[0]));
  }
  const rest = labels.filter((l) => !NUMBERED.some(([, pattern]) => pattern.test(l)));
  const run = rest.filter((l) => (teamsLeft(l) ?? 0) > 2);
  const [first, last] = [run[0], run.at(-1)];
  if (run.length < A_RUN || first === undefined || last === undefined)
    words.push(...rest.map(stageLabel));
  else {
    const [from, to] = [inside(stageLabel(first)), inside(stageLabel(last))];
    // «de 1/64 a octavos de final», «de 1/64 de final a semifinales»
    const short = from.endsWith(OF_FINAL) && to.endsWith(OF_FINAL);
    const phrase = say("rounds.from", { from: short ? from.slice(0, -OF_FINAL.length) : from, to });
    const at = rest.indexOf(first);
    const after = rest.slice(at).filter((l) => !run.includes(l));
    words.push(...rest.slice(0, at).map(stageLabel), phrase, ...after.map(stageLabel));
  }
  const once = [...new Set(words)];
  if (once.length < 2) return once[0] ?? "";
  // in a list «octavos» is enough
  return joined(once.map((w, i) => (i === 0 ? w : inside(w)).replace(/^(\D+) de final$/, "$1")));
}

/** Every pair of the table meets the same number of times. */
const everyPair = (s: FormatStep) => {
  const rivals = (s.group_size ?? s.teams ?? 0) - 1;
  return !s.matches || rivals < 1 || s.matches % rivals === 0;
};

/** What the competition's rules call a knock-out line, when they give all its rounds one name (IA-504). */
function given(step: Phase): string | null {
  const names = step.parts.flatMap((p) => p.names);
  const said = new Set(names.map((n) => (n === null ? null : getLocale() === "en" ? n.en : n.es)));
  const [only] = said;
  return said.size === 1 && only ? only : null;
}

export function nameOf(step: Phase, c: PhaseContext): string {
  if (isKnockout(step)) {
    const said = step.parts.flatMap((p) => roundsOf(p, c));
    // a tie on its own that decides no title is not «la final», whatever the provider calls it
    const single = said.every((l) => PLAY_OFF.test(l) || (c.alone && l === "Final"));
    const plain = step.stake !== "title" && single ? say("tie") : together(said);
    // as the header of its matches calls it; the shorter name stays when that one only adds what the title of the block says
    const name = c.alone ? null : given(step);
    return name && !name.toLowerCase().startsWith(plain.toLowerCase()) ? name : plain;
  }
  const labels = [...new Set(step.rounds.map((r) => own(r, c.lead)))];
  const [first = ""] = labels;
  // the group that goes up is filed as the one for the title too, in Denmark's second division
  const halves = [...new Set(halvesOf(labels))].filter(
    (h, _, all) => h !== "Championship" || !all.includes("Promotion"),
  );
  if (halves.length > 0)
    return joined(halves.map(halfLabel).map((w, i) => (i === 0 ? w : inside(w))));
  if (/quadrangular/i.test(first)) return stageLabel("Quadrangulars");
  if (step.kind === "league_phase" || /^league (?:phase|stage)$/i.test(first))
    return stageLabel("League Phase");
  if (isParallel(step)) return stageLabel(first);
  if ((step.groups ?? 0) > 2) return stageLabel("Group Stage");
  return everyPair(step) ? say("everyone") : stageLabel("Regular Season");
}

/** More rounds than these go in fewer lines: a cup has a dozen, and most are played the same way. */
const LONG = 5;

/** The phases as the page shows them; the last one stays apart. */
export function phasesOf(steps: readonly FormatStep[]): Phase[] {
  const long = steps.filter(isKnockout).length > LONG;
  const out: Phase[] = [];
  steps.forEach((s, i) => {
    const before = out.at(-1);
    const same = before && isKnockout(before) && isKnockout(s) && before.legs === s.legs;
    if (long && same && i < steps.length - 1) {
      before.rounds = [...before.rounds, ...s.rounds];
      before.parts.push(s);
    } else out.push({ ...s, parts: [s] });
  });
  return out;
}

/** The knock-out phases that come after a table which sends some places to a play-off and lets the best ones wait. */
export function playOffsOf(steps: readonly FormatStep[]): Set<FormatStep> {
  return new Set(
    steps.filter(
      (s, i) => s.stake === "title" && steps[i - 1]?.places.some((p) => p.kind === "playoff_place"),
    ),
  );
}

/** The tournament a phase's rounds are filed under: «Apertura». */
export const leadOf = (steps: readonly FormatStep[]) =>
  /^(Apertura|Clausura)\b/.exec(steps[0]?.rounds[0] ?? "")?.[1] ?? null;

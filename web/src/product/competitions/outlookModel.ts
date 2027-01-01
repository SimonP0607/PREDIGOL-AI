/**
 * «Cómo termina la temporada» (UX-635), as it is said. Pure: the figures are the count's, and here they only get their words.
 *
 * A figure is not a proof: «ya es campeón» comes from the results (`decided`) and never from a share of 1, which is «más de 99 de cada 100»; and
 * a share of nothing is «menos de 1» while it can still happen.
 */
import type {
  OutlookLine,
  OutlookLineKind,
  OutlookShare,
  OutlookTeam,
} from "@/lib/api/v1/types_outlook";

const AGAINST: ReadonlySet<OutlookLineKind> = new Set([
  "relegation",
  "relegation_playoff",
  "eliminated",
]);

/** Whether a line is one nobody wants. */
export const isAgainst = (kind: OutlookLineKind): boolean => AGAINST.has(kind);

export type Mark = "in" | "out" | "little" | "nearly" | "number" | "unsaid";

/** What a cell of the table says: a whole number of a hundred, or why there is none. */
export function markOf(x: OutlookShare): { mark: Mark; n: number | null } {
  if (x.decided === "in") return { mark: "in", n: null };
  if (x.decided === "out") return { mark: "out", n: null };
  if (x.share === null) return { mark: "unsaid", n: null };
  const n = Math.round(x.share * 100);
  if (n < 1) return { mark: "little", n: null };
  if (n > 99) return { mark: "nearly", n: null };
  return { mark: "number", n };
}

/** The lines of a table that have room for `most` columns: the title, what comes after it and who goes down first; the rest in their order. */
export function linesFor(lines: readonly OutlookLine[], most: number): number[] {
  const at = (test: (x: OutlookLine, i: number) => boolean) => lines.findIndex(test);
  const title = at((x) => x.kind === "champion");
  const wanted = at((x) => x.kind !== "champion" && !isAgainst(x.kind));
  const down = ["relegation", "relegation_playoff", "eliminated"]
    .map((k) => at((x) => x.kind === k))
    .find((i) => i >= 0);
  const first = [title, wanted, down ?? -1].filter((i) => i >= 0);
  const rest = lines.map((_, i) => i).filter((i) => !first.includes(i));
  return [...first, ...rest].slice(0, most).sort((a, b) => a - b);
}

/** What a club still plays for: of its lines, the one that is furthest from settled; null when nothing of it is open. */
export function openLine(team: Pick<OutlookTeam, "lines">): number | null {
  let [best, far] = [-1, 0.015];
  team.lines.forEach((x, i) => {
    if (x.decided !== null || x.share === null) return;
    const open = Math.min(x.share, 1 - x.share);
    if (open > far) [best, far] = [i, open];
  });
  return best < 0 ? null : best;
}

/** The club a table opens with and the line it is said by: who has most of the title, or of the first line where nothing is said of it. */
export function firstOf(
  lines: readonly OutlookLine[],
  teams: readonly OutlookTeam[],
): { team: OutlookTeam; line: number } | null {
  const said = (i: number) =>
    teams.some((x) => x.lines[i]?.share !== null || x.lines[i]?.decided === "in");
  const title = lines.findIndex((x, i) => x.kind === "champion" && said(i));
  const line = title >= 0 ? title : lines.findIndex((x, i) => !isAgainst(x.kind) && said(i));
  if (line < 0) return null;
  const share = (x: OutlookTeam) =>
    x.lines[line]?.decided === "in" ? 2 : (x.lines[line]?.share ?? -1);
  const team = teams.reduce<OutlookTeam | null>(
    (best, x) => (best && share(best) >= share(x) ? best : x),
    null,
  );
  return team && share(team) > 0 ? { team, line } : null;
}

/** «a la Champions League», or the zone a line is: the cups of a continent are entered, and the rest of the places are a part of the table. */
export function isCup(label: string): boolean {
  return /^(Champions|Europa |Conference|Libertadores|Sudamericana|Copa )/.test(label);
}

/** The name of a line inside a sentence: «play-off de ascenso», and a competition keeps its capital. */
export function inSentence(kind: OutlookLineKind, label: string): string {
  return kind === "continental" ? label : label.charAt(0).toLowerCase() + label.slice(1);
}

/** How strong a cell is, from the share: a club nearly there and one nearly out are told apart before the number is read. */
export function strength(x: OutlookShare): number {
  const share = x.decided === "in" ? 1 : x.decided === "out" ? 0 : (x.share ?? 0);
  return Math.round((0.12 + 0.46 * share) * 100);
}

/** Labels beside the ends of the lines of a race, apart from each other by `gap` and inside the chart. */
export function apart(ys: readonly number[], gap: number, top: number, bottom: number): number[] {
  const order = ys.map((y, i) => ({ y, i })).sort((a, b) => a.y - b.y);
  let last = top - gap;
  for (const o of order) last = o.y = Math.max(o.y, last + gap);
  let next = bottom + gap;
  for (const o of [...order].reverse()) next = o.y = Math.min(o.y, next - gap);
  const out = [...ys];
  for (const o of order) out[o.i] = o.y;
  return out;
}

export interface Spread {
  /** Between which places it ends eight of ten times. */
  low: number;
  high: number;
  /** The one it ends in most. */
  most: number;
}

/** What the share of each place says; null when nothing was counted of them. */
export function spreadOf(shares: readonly number[] | null): Spread | null {
  const all = (shares ?? []).reduce((a, b) => a + b, 0);
  if (!shares || shares.length < 2 || all < 0.9) return null;
  const upTo = (part: number) => {
    let sum = 0;
    return shares.findIndex((s) => (sum += s / all) >= part - 1e-9) + 1;
  };
  return { low: upTo(0.1), high: upTo(0.9), most: shares.indexOf(Math.max(...shares)) + 1 };
}

/** What a place of the table gives: something everybody wants, something nobody does, or neither. */
export function worthOf(lines: readonly OutlookLine[], place: number): "good" | "bad" | null {
  const here = lines.filter(
    (x) => x.first !== null && x.last !== null && place >= x.first && place <= x.last,
  );
  if (here.some((x) => isAgainst(x.kind))) return "bad";
  return here.length > 0 ? "good" : null;
}

/** The round numbers of the race's axis, from zero to the first one that holds every share («0, 20, 40, 60»). */
export function axisOf(shares: readonly (number | null)[]): number[] {
  const top = Math.max(0, ...shares.map((s) => s ?? 0)) * 100;
  const step = top <= 10 ? 5 : top <= 30 ? 10 : top <= 80 ? 20 : 25;
  return Array.from({ length: Math.max(2, Math.ceil(top / step)) + 1 }, (_, i) => i * step);
}

/** Where each day of a race is, from 0 to 1. */
export function dayPlaces(days: readonly string[]): number[] {
  const at = days.map((d) => Date.parse(`${d}T12:00:00Z`));
  const [from, to] = [at[0] ?? 0, at.at(-1) ?? 0];
  return at.map((t) => (to > from ? (t - from) / (to - from) : 0));
}

/** The name of a line at the head of a narrow column: «Champions», «Libertadores». */
export function shortLabel(label: string): string {
  return label.split(",")[0]!.replace(/ League$/, "");
}

/** Where the long words of the lines break: not every browser knows how to break one, and a column is as wide as its longest. */
const BREAKS = [
  "Cam·peón",
  "Cham·pion·ship",
  "Cham·pion",
  "Confe·rence",
  "Cuadran·gular",
  "Des·censo",
  "Liber·tadores",
  "Promo·tion",
  "Rele·gation",
  "Repe·chaje",
  "Semi·finales",
  "Sudame·ricana",
  "perma·nencia",
];

/** A label that may break inside its long words, with a hyphen that only shows where it does. */
export function softened(label: string): string {
  return BREAKS.reduce(
    (s, b) => s.replace(b.replaceAll("·", ""), b.replaceAll("·", "\u00ad")),
    label,
  );
}

/** A club's name beside the end of its line: its first words while they fit, and no small word left hanging. */
export function shortName(name: string): string {
  if (name.length <= 16) return name;
  const out: string[] = [];
  for (const word of name.split(" ")) {
    if ([...out, word].join(" ").length > 16) break;
    out.push(word);
  }
  while (out.length > 1 && /^(de|del|la|las|los|el|of|the|do|da|y|e)$/i.test(out.at(-1)!))
    out.pop();
  return out.length ? out.join(" ") : `${name.slice(0, 15)}…`;
}

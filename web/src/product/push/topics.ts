/**
 * What a reader hears of their teams, said the same in the profile, in a team's sheet and in the bell of a match (UX-594). Three places
 * decide and the closest one wins: the profile, one team, one match - the server's rule (backend fbi.customer.push). Pure but for its words.
 */
import type {
  PushCategories,
  PushCategory,
  PushState,
  PushTeam,
  TeamTopic,
} from "@/lib/api/v1/types_push";
import { t } from "@/lib/i18n";
import { listText } from "@/product/shared/availabilityState";

/** In the order a match has them. */
export const TOPICS: readonly TeamTopic[] = [
  "lineup",
  "start",
  "goals",
  "reds",
  "half",
  "end",
  "story",
];

/** A switch of the profile, and what it turns on and off. */
export interface NoticeRow {
  key: string;
  categories: readonly PushCategory[];
  /** Beyond «Lo importante»: not offered while that is what the reader has. */
  extra?: true;
  /** Of a pick or a parlay: not for who chose to see none. */
  picks?: true;
}

/** «Tus equipos». The start and the half-time go together, as in the bell of a match. */
export const TEAM_ROWS: readonly NoticeRow[] = [
  { key: "before", categories: ["lineup"] },
  { key: "during", categories: ["goals", "reds"] },
  { key: "after", categories: ["end"] },
  { key: "more", categories: ["start", "half"], extra: true },
  { key: "story", categories: ["story"], extra: true },
];
/** «Lo que guardas». */
export const SAVED_ROWS: readonly NoticeRow[] = [
  { key: "saved_goals", categories: ["saved_goals"], picks: true },
  { key: "result", categories: ["result"], picks: true },
];
/** «PrediGol». */
export const OUR_ROWS: readonly NoticeRow[] = [
  { key: "picks", categories: ["picks"], picks: true },
  { key: "pools", categories: ["pools"] },
  { key: "challenge", categories: ["challenge"] },
  { key: "digest", categories: ["digest"] },
  { key: "account", categories: ["account"] },
];

export function rowOn(row: NoticeRow, categories: PushCategories): boolean {
  return row.categories.every((c) => categories[c]);
}

/** Every category of the row, turned the other way. */
export function flipped(row: NoticeRow, categories: PushCategories): Partial<PushCategories> {
  const on = !rowOn(row, categories);
  return Object.fromEntries(row.categories.map((c) => [c, on]));
}

/**
 * «las alineaciones, los goles y el resultado»: what a sentence says of what they get. The red cards go without saying beside the goals,
 * as in the profile's row.
 */
export function topicsText(topics: readonly TeamTopic[]): string {
  const said = TOPICS.filter(
    (topic) => topics.includes(topic) && !(topic === "reds" && topics.includes("goals")),
  );
  return listText(said.map((topic) => t(`push.topic.${topic}.said`)));
}

export function teamOf(state: PushState | undefined, teamId: number): PushTeam | undefined {
  return state?.teams.find((team) => team.team_id === teamId);
}

export interface Followed {
  name: string;
  topics: readonly TeamTopic[];
}

/** The side of a match the reader follows and hears of - the home one first, and the one that tells more when they follow both. */
export function followedSide(
  state: PushState | undefined,
  sides: ReadonlyArray<{ id: number; name: string }>,
): Followed | null {
  const heard = sides
    .map((side) => ({ name: side.name, topics: teamOf(state, side.id)?.topics ?? [] }))
    .filter((side) => side.topics.length > 0);
  return heard.length === 2 && heard[1]!.topics.length > heard[0]!.topics.length
    ? heard[1]!
    : (heard[0] ?? null);
}

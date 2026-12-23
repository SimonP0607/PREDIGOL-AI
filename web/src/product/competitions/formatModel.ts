/**
 * A competition's format in the reader's words (UX-392), from the codes of `competition-format-v1`: the phases of each tournament in
 * order and the days they are played on, what their places give, who takes the places of the year, what tells level teams apart, what
 * decides a level tie and the names the competition goes by. Pure.
 *
 * The provider files as «Final» the ties a league plays after its table has given the champion - promotion, a place to stay up, one in a
 * continental cup. Those go in a block of their own that says what they are for, and a tie alone in its block is not called a final.
 */
import type {
  CompetitionFormat,
  FormatPlace,
  FormatPlaceKind,
  FormatSpots,
  FormatStake,
  FormatStep,
  FormatTable,
  FormatTournament,
} from "@/lib/api/v1/types_competition_format";
import { getLocale } from "@/lib/i18n";
import { dayKey, formatDateYear, formatDay } from "@/lib/time";
import { stageLabel } from "@/product/shared/rounds";
import { venuePlace } from "@/product/shared/venue";
import {
  halfLabel,
  halvesOf,
  inside,
  isKnockout,
  isParallel,
  joined,
  leadOf,
  nameOf,
  own,
  phasesOf,
  playOffsOf,
  roundIn,
  roundsOf,
  say,
  teamsLeft,
  together,
  type Phase,
  type PhaseContext,
} from "./formatPhases";

/** The mark of a place, as in the table: it goes on, it plays for it, it is out. */
export type PlaceTone = "up" | "playoff" | "down";
const TONE: Record<FormatPlaceKind, PlaceTone> = {
  champion: "up",
  next_phase: "up",
  continental: "up",
  promotion: "up",
  playoff_place: "playoff",
  relegation_playoff: "playoff",
  title_playoff: "playoff",
  relegation: "down",
  eliminated: "down",
};

export interface FormatPlaceLine {
  tone: PlaceTone;
  text: string;
}

export interface FormatLine {
  name: string;
  details: string[];
  /** Who is at home in its ties: «La vuelta, en casa del mejor clasificado». */
  home: string | null;
  /** The days it is played on, as the season's calendar has them, and the ground of a single final: «24 ene – 17 may». */
  when: string | null;
  /** It is being played. */
  now: boolean;
  places: FormatPlaceLine[];
  /** The match or the tie that gives the champion. */
  cup: boolean;
}

export interface FormatBlock {
  title: string | null;
  /** Under the title of a table that is no phase: what it adds up. */
  details: string[];
  lines: FormatLine[];
  /** Of a table that is no phase: the year's, the average's. */
  places: FormatPlaceLine[];
  /** Under the places: the clubs it counts another way. */
  after: string[];
}

// ── what a place gives ──────────────────────────────────────────────────────────────────────────────────────────────────────

interface Around extends PhaseContext {
  /** The phases after this one in its tournament. */
  next: readonly Phase[];
  /** The ties after the table, by what they are played for. */
  ties: ReadonlyMap<FormatStake, readonly FormatStep[]>;
  /** The competition leads up to another division. */
  goesUp: boolean;
}

const ORDINAL = new Intl.PluralRules("en", { type: "ordinal" });
const ENDING: Partial<Record<Intl.LDMLPluralRule, string>> = { one: "st", two: "nd", few: "rd" };
/** «1st», «22nd»; in Spanish the «.º» is in the words. */
const nth = (n: number) =>
  getLocale() === "en" ? `${n}${ENDING[ORDINAL.select(n)] ?? "th"}` : `${n}`;

/** «1.º», «1.º y 2.º», «3.º a 8.º», «Los 2 últimos». */
function which(p: Pick<FormatPlace, "first" | "last" | "bottom" | "per_group">): string {
  const [a, b] = [p.first ?? 0, p.last ?? 0];
  const range =
    p.bottom !== null
      ? say(p.bottom === 1 ? "places.lastOne" : "places.last", { n: p.bottom })
      : say(a === b ? "places.one" : b === a + 1 ? "places.two" : "places.many", {
          a: nth(a),
          b: nth(b),
        });
  return p.per_group ? say("places.ofEach", { places: range }) : range;
}

const isOne = (p: FormatPlace) => p.bottom === 1 || (p.bottom === null && p.first === p.last);
const stakeWord = (stake: FormatStake) => inside(say(`stake.${stake}`));

/** The provider's word for a round, inside a sentence. */
function roundWord(round: string): string {
  if (round === "Qualifying Rounds") return inside(say("rounds.before"));
  return inside(stageLabel(round === "Quadrangular" ? "Quadrangulars" : round));
}

/**
 * Where the places of a phase go on to: the round the regulation names or, when it calls it another way («Finals Series elimination
 * finals»), the half of the league or the round that comes next. Null when neither says it.
 */
function whereTo(p: FormatPlace, step: Phase | null, c: Around): string | null {
  if (p.to) return p.to.name;
  const main = c.next.filter((s) => s.stake === null || s.stake === "title");
  if (p.enters) {
    // the semi-finals of a play-off for something else: «play-offs por una plaza internacional»
    const known = main.flatMap((s) => s.parts).flatMap((s) => [...s.rounds, ...roundsOf(s, c)]);
    const other = [...c.ties].find(([, ties]) =>
      ties.some((s) => s.rounds.join().includes(p.enters ?? "")),
    );
    return other && !known.some((r) => r.includes(p.enters ?? ""))
      ? stakeWord(other[0])
      : roundWord(p.enters);
  }
  const goesOn = (x: FormatPlace) =>
    x.kind === "next_phase" || (x.kind === "playoff_place" && c.ties.size === 0);
  const on = (step?.places ?? []).filter(goesOn);
  const at = on.indexOf(p);
  const halves = halvesOf(main.filter((s) => !isKnockout(s)).flatMap((s) => s.rounds));
  const half = (h: string) => (halves.includes(h) ? inside(halfLabel(h)) : null);
  if (at >= 0 && on.length > 1 && halves.length > 0) {
    if (at === 0) return half("Promotion") ?? half("Championship");
    if (at === on.length - 1 && half("Relegation")) return half("Relegation");
    if (half("Conference League")) return half("Conference League");
  }
  const [entry] = main;
  // the leagues of the Nations League are parallel: what comes next in the list is not theirs
  if (at < 0 || !entry || (step && isParallel(step))) return null;
  if (!isKnockout(entry)) return on.length === 1 ? inside(nameOf(entry, c)) : null;
  // the best of the table wait a round for the others
  const round = main
    .filter(isKnockout)
    .flatMap((s) => s.parts)
    .flatMap((s) => roundsOf(s, c))[on.length > 1 && at === 0 ? 1 : 0];
  return round ? roundWord(round) : null;
}

/** The ties a play-off place leads to, when they are not of this phase's title: the way up, or a continental place. */
function tiesFor(p: FormatPlace, to: string | null, c: Around): FormatStake | null {
  if (p.kind !== "playoff_place" || p.enters) return null;
  if (c.ties.has("promotion") || (c.goesUp && (c.ties.size > 0 || to === null))) return "promotion";
  return c.ties.has("continental") ? "continental" : null;
}

function givesOf(p: FormatPlace, step: Phase | null, c: Around): string {
  const plain = say(`gives.${p.kind}.${isOne(p) ? "one" : "many"}`);
  if (p.kind === "continental")
    return [p.to?.name ?? plain, ...(p.enters ? [roundWord(p.enters)] : [])].join(", ");
  // the play-off group of a division: who wins it plays there, wherever it comes from
  if (p.kind === "promotion" && step && halvesOf(step.rounds).includes("Relegation"))
    return say("gives.stays");
  if (p.kind !== "next_phase" && p.kind !== "playoff_place") return plain;
  const to = whereTo(p, step, c);
  const ties = tiesFor(p, to, c);
  return ties ? stakeWord(ties) : (to ?? plain);
}

/**
 * What the places give, one line for each run of places, from the first to the last: «1.º a 4.º: UEFA Champions League». Two runs in a
 * row that give the same are one, and what the same places give twice goes in the same line.
 */
function placesOf(
  places: readonly FormatPlace[],
  step: Phase | null,
  c: Around,
): FormatPlaceLine[] {
  const conditional = (p: FormatPlace) => p.conditional && p.kind !== "continental";
  const items = places
    .map((p) => ({
      ...p,
      tone: TONE[p.kind],
      gives: [{ text: givesOf(p, step, c), if: conditional(p) }],
    }))
    .sort((a, b) => (a.first ?? 99) - (b.first ?? 99) || (a.last ?? 99) - (b.last ?? 99));
  const same = (a: (typeof items)[number], b: (typeof items)[number]) =>
    a.tone === b.tone && JSON.stringify(a.gives) === JSON.stringify(b.gives);
  const runs: typeof items = [];
  for (const p of items) {
    const before = runs.find((r) => r.last !== null && r.last + 1 === p.first && same(r, p));
    if (before) before.last = p.last;
    else runs.push(p);
  }
  const lines: typeof items = [];
  for (const r of runs) {
    const line = lines.find(
      (l) => l.first === r.first && l.last === r.last && l.bottom === r.bottom,
    );
    if (line) line.gives.push(...r.gives);
    else lines.push(r);
  }
  return lines.map((l) => {
    // said once when everything the places give is on conditions
    const all = l.gives.every((g) => g.if);
    const words = [
      ...new Set(
        l.gives.map((g) => (g.if && !all ? say("conditional", { gives: g.text }) : g.text)),
      ),
    ];
    const gives = words.join(" · ");
    return {
      tone: l.tone,
      text: say("place", { places: which(l), gives: all ? say("conditional", { gives }) : gives }),
    };
  });
}

// ── the tournaments ─────────────────────────────────────────────────────────────────────────────────────────────────────────

/** «Apertura»; «Repechaje por el ascenso», of a tournament that is only a tie. */
function titleOf(x: FormatTournament): string {
  const lead = x.steps.every(isKnockout) ? null : leadOf(x.steps);
  return lead ? stageLabel(lead) : x.name.replace(/\s+\d{4}(?:[/-]\d{2,4})?$/, "");
}

/** What all the rounds of a line share; null when one of them says another thing, or nothing. */
function shared<K extends "pairing" | "home">(
  parts: readonly FormatStep[],
  key: K,
): NonNullable<FormatStep[K]> | null {
  const [first, ...rest] = parts.map((s) => s[key] ?? null);
  return first && rest.every((x) => x === first) ? first : null;
}

/** Who meets whom in the ties of a line. The two clubs of a single tie are the ones the lines before it say. */
const pairingOf = (step: Phase) => (step.teams === 2 ? null : shared(step.parts, "pairing"));

/**
 * Who is at home, in the second match of a tie of two (a best of three says nothing). The ground of a final the calendar has says more than
 * «La organización define la sede».
 */
function homeOf(step: Phase): string | null {
  const side = isKnockout(step) ? shared(step.parts, "home") : null;
  if (side === null || step.legs === null || step.legs === 3) return null;
  if (side === "neutral")
    return step.legs === 1 && step.parts.every((s) => !s.venue) ? say("atHome.1.neutral") : null;
  return say(`atHome.${step.legs}.${side}`);
}

function detailsOf(step: Phase): string[] {
  if (isKnockout(step)) {
    const pairing = pairingOf(step);
    return [
      ...(step.legs ? [say(`legs.${step.legs}`)] : []),
      ...(pairing ? [say(`pairing.${pairing}`)] : []),
    ];
  }
  return [
    step.groups && step.group_size
      ? say("groups", { groups: step.groups, size: step.group_size })
      : step.teams
        ? say("teams", { count: step.teams })
        : null,
    step.matches ? say(step.matches === 1 ? "matchOne" : "matches", { count: step.matches }) : null,
    step.halved ? say("halved") : step.carries ? say("carries") : null,
  ].filter((x): x is string => x !== null);
}

/** «24 ene – 17 may»; with the year when it is not this one: «15 ago 2026 – 23 may 2027». */
function daysOf(first: string, last: string, today: Date): string {
  const [a, b, year] = [dayKey(first), dayKey(last), dayKey(today).slice(0, 4)];
  const thisYear = a.startsWith(year) && b.startsWith(year);
  const to = thisYear ? formatDay(last) : formatDateYear(last);
  if (a === b) return to;
  const sameYear = a.slice(0, 4) === b.slice(0, 4);
  return say("when.range", { from: sameYear ? formatDay(first) : formatDateYear(first), to });
}

/** When a phase of the page is played: from the first match of its rounds to the last one the calendar has. */
function whenOf(parts: readonly FormatStep[], today: Date): Pick<FormatLine, "when" | "now"> {
  const days = parts.flatMap((s) => (s.first && s.last ? [[s.first, s.last] as const] : []));
  if (days.length === 0) return { when: null, now: false };
  const first = days.map(([a]) => a).reduce((x, y) => (Date.parse(y) < Date.parse(x) ? y : x));
  const last = days.map(([, b]) => b).reduce((x, y) => (Date.parse(y) > Date.parse(x) ? y : x));
  const [only] = parts;
  const ground = parts.length === 1 && only?.venue ? venuePlace({ id: null, ...only.venue }) : null;
  return {
    when: [daysOf(first, last, today), ...(ground ? [ground] : [])].join(" · "),
    now: parts.some((s) => s.now),
  };
}

/** The formats whose last round gives no champion: they qualify for another competition. */
const NO_CHAMPION: ReadonlySet<string | null> = new Set(["ties_then_groups"]);

/** The cup goes on the last round of the title; or on a line of its own while the regulation read does not tell the last rounds. */
function crown(lines: FormatLine[], phases: readonly Phase[], lead: string | null) {
  const last = phases.map((s) => s.stake).lastIndexOf("title");
  const line = lines[last];
  if (!line) return;
  const rounds = (phases[last]?.rounds ?? []).map((r) => teamsLeft(roundIn(own(r, lead)) ?? ""));
  const left = Math.min(...rounds.map((n) => n ?? Infinity));
  if (left === 2) line.cup = true;
  else if (left < Infinity)
    lines.push({
      name: left === 4 ? stageLabel("Final") : say("toTheFinal"),
      details: [say("notRead")],
      home: null,
      when: null,
      now: false,
      places: [],
      cup: true,
    });
}

function tournamentBlocks(x: FormatTournament, f: CompetitionFormat, today: Date): FormatBlock[] {
  const lead = leadOf(x.steps);
  const ties = new Map<FormatStake, FormatStep[]>();
  for (const s of x.steps)
    if (s.stake && s.stake !== "title") ties.set(s.stake, [...(ties.get(s.stake) ?? []), s]);
  const goesUp = f.links.some((l) => l.via === "promotion");
  const around = { lead, playOff: playOffsOf(x.steps), ties, goesUp };
  const linesOf = (phases: readonly Phase[], alone: boolean): FormatLine[] =>
    phases.map((s, i) => {
      const c: Around = { ...around, alone, next: phases.slice(i + 1) };
      return {
        name: nameOf(s, c),
        details: detailsOf(s),
        home: homeOf(s),
        ...whenOf(s.parts, today),
        places: placesOf(s.places, s, c),
        cup: false,
      };
    });
  const main = phasesOf(x.steps.filter((s) => s.stake === null || s.stake === "title"));
  const lines = linesOf(main, false);
  if (!NO_CHAMPION.has(f.format)) crown(lines, main, lead);
  if (x.table)
    lines.push({
      name: say("table.final"),
      details: [say("table.finalOf"), ...(x.table.halves ? [say("table.halves")] : [])],
      home: null,
      when: null,
      now: false,
      places: placesOf(x.table.places, null, { ...around, alone: false, next: [] }),
      cup: false,
    });
  const title = f.tournaments.length > 1 ? titleOf(x) : null;
  return [
    ...(lines.length > 0 ? [{ title, details: [], lines, places: [], after: [] }] : []),
    ...[...ties].map(([stake, steps]) => {
      const its = linesOf(phasesOf(steps), steps.length === 1);
      its.at(-1)?.places.push({ tone: "up", text: say(`wins.${stake}`) });
      return {
        title: (lines.length === 0 && title) || say(`stake.${stake}`),
        details: [],
        lines: its,
        places: [],
        after: [],
      };
    }),
  ];
}

// ── the year ────────────────────────────────────────────────────────────────────────────────────────────────────────────────

/** «CONMEBOL Libertadores: campeón del Apertura, campeón del Clausura y los 2 mejores sin plaza». */
function spotsLine(s: FormatSpots, f: CompetitionFormat): FormatPlaceLine {
  const takers = s.takers.map((x) => {
    if (x.source === "table_rank")
      return say(x.places === 1 ? "takers.best.one" : "takers.best.many", { count: x.places });
    if (x.source === "cup_winner") return say("takers.cup", { cup: x.cup?.name ?? "" });
    const his = x.tournament === null ? undefined : f.tournaments[x.tournament];
    if (!his) return say("gives.champion.one");
    const ties = his.steps.every(isKnockout);
    return say(ties ? "takers.winner" : "takers.champion", {
      of: ties ? inside(titleOf(his)) : titleOf(his),
    });
  });
  const places = s.to?.name ?? say(`takers.${s.kind}`);
  return { tone: "up", text: say("place", { places, gives: joined(takers) }) };
}

function yearBlock(table: FormatTable, f: CompetitionFormat): FormatBlock {
  const c: Around = {
    lead: null,
    alone: false,
    playOff: new Set(),
    next: [],
    ties: new Map(),
    goesUp: false,
  };
  // a club that came up counts the seasons it has played: «Promedio solo desde 2026: Jaguares FC y Cúcuta Deportivo»
  const since = new Map<number, string[]>();
  for (const club of table.clubs) {
    const from = Math.min(...club.seasons);
    if (club.seasons.length < table.seasons)
      since.set(from, [...(since.get(from) ?? []), club.name]);
  }
  return {
    title: say(`table.${table.kind}`, { seasons: table.seasons }),
    details: [
      ...(table.per_match ? [say("table.perMatch")] : []),
      ...(table.adds ? [say(`table.adds.${table.adds}`)] : []),
    ],
    lines: [],
    places: [...table.spots.map((s) => spotsLine(s, f)), ...placesOf(table.places, null, c)],
    after: [...since]
      .sort(([a], [b]) => b - a)
      .map(([season, clubs]) => say("table.since", { season, clubs: joined(clubs) })),
  };
}

export function formatBlocks(f: CompetitionFormat, today: Date = new Date()): FormatBlock[] {
  return [
    ...f.tournaments.flatMap((x) => tournamentBlocks(x, f, today)),
    ...f.tables.map((x) => yearBlock(x, f)),
  ];
}

/** The tables beyond the season's own that decide places, when only the sheet says there are. */
export function otherTables(f: CompetitionFormat): string | null {
  const told = new Set(f.tables.map((x) => x.kind));
  const year = f.aggregate !== null && f.aggregate !== "averages" && !told.has("year");
  const average = f.aggregate !== null && f.aggregate !== "annual_table" && !told.has("average");
  if (!year && !average) return null;
  return say(
    `aggregate.${year && average ? "annual_and_averages" : year ? "annual_table" : "averages"}`,
  );
}

/** What the lines leave open: a place on conditions, and the international ones, which move with the cup. */
export function formatNotes(f: CompetitionFormat): string[] {
  const open = [
    ...f.tournaments.flatMap((x) => [
      ...x.steps.flatMap((s) => s.places),
      ...(x.table?.places ?? []),
    ]),
    ...f.tables.flatMap((x) => x.places),
  ].filter((p) => p.conditional);
  const points = f.points && f.tournaments.some((x) => x.steps.some((s) => !isKnockout(s)));
  return [
    ...(points && f.points
      ? [say("notes.points", { win: f.points.win, draw: f.points.draw })]
      : []),
    ...(open.some((p) => p.kind !== "continental") ? [say("notes.conditional")] : []),
    ...(open.some((p) => p.kind === "continental") ? [say("notes.continental")] : []),
    ...(f.points?.shootout ? [say("notes.shootout")] : []),
  ];
}

// ── level teams, level ties ─────────────────────────────────────────────────────────────────────────────────────────────────

export interface FormatOrder {
  title: string;
  /** Under the title, when the rule is not the same for all. `note`: what is known of a rule nobody read. */
  lists: Array<{ title: string | null; items: string[]; note?: string }>;
  /** Under the lists: when the matches between the level teams count. */
  notes: string[];
}

/** «Diferencia de gol»; «Partido de desempate, si decide algo»; «Puntos entre los empatados, en la fase anterior». */
function criterion(code: string): string {
  const [what = "", ...whens] = code.split(":");
  return whens.reduce(
    (said, when) => say(`criterionWhen.${when}`, { what: said }),
    say(`criterion.${what}`),
  );
}

/** What closes a list when the results do not tell the teams apart. */
const LAST_RESORT =
  /^(?:lots|playoff|official_decision|fair_play|disciplinary_points|.*_cards_fewer)/;

/** The criteria of a table, in order. A later table that has the first one's in a row says so in one line. */
function criteria(ties: readonly string[], first: readonly string[]): string[] {
  const common = first.filter((c) => !LAST_RESORT.test(c));
  for (const [when, same] of [
    ["", "ties.same"],
    [":earlier", "ties.sameEarlier"],
  ] as const) {
    const at = ties.findIndex((_, i) => common.every((c, j) => ties[i + j] === c + when));
    if (common.length > 1 && at >= 0)
      return [
        ...ties.slice(0, at).map(criterion),
        say(same),
        ...ties.slice(at + common.length).map(criterion),
      ];
  }
  return ties.map(criterion);
}

interface NamedStep {
  s: FormatStep;
  name: string;
  rounds: string[];
}

function tableOrders(all: readonly NamedStep[], tables: readonly FormatTable[]): FormatOrder[] {
  const out: FormatOrder[] = [];
  const said = new Set<string>();
  const lists = new Set<string>();
  let first: FormatStep | null = null;
  for (const { s, name } of all) {
    const key = JSON.stringify([s.ties, s.ties_of_two, s.ties_live, s.h2h, s.h2h_up_to]);
    if (s.ties.length === 0 || said.has(key)) continue;
    said.add(key);
    lists.add(JSON.stringify(s.ties));
    const items = criteria(s.ties, first?.ties ?? []);
    const ofTwo = criteria(s.ties_of_two, first?.ties_of_two ?? []);
    const live = s.ties_live.map(criterion);
    out.push({
      title: first ? name : say("ties.table"),
      lists: [
        ...(ofTwo.length > 0
          ? [
              { title: say("ties.ofTwo"), items: ofTwo },
              { title: say("ties.ofMore"), items },
            ]
          : [{ title: live.length > 0 ? say("ties.atTheEnd") : null, items }]),
        ...(live.length > 0 ? [{ title: say("ties.live"), items: live }] : []),
      ],
      notes: [
        ...(s.h2h ? [say(`h2h.${s.h2h}`)] : []),
        ...(s.h2h_up_to ? [say("h2h.upTo", { count: s.h2h_up_to })] : []),
      ],
    });
    first ??= s;
  }
  // a table of the year or an average, when it is not ranked as the season's tables are
  for (const x of tables) {
    const key = JSON.stringify(x.ties);
    if (x.ties.length === 0 || lists.has(key)) continue;
    lists.add(key);
    out.push({
      title: say(`ties.inTable.${x.kind}`),
      lists: [
        {
          title: x.ties_over ? say(`ties.over.${x.ties_over}`) : null,
          items: criteria(x.ties, first?.ties ?? []),
        },
      ],
      notes: [],
    });
  }
  return out;
}

function tieOrder(all: readonly NamedStep[]): FormatOrder[] {
  const rules = new Map<
    string,
    { legs: FormatStep["legs"]; rounds: string[]; items: string[]; note?: string }
  >();
  for (const { s, rounds } of all) {
    if (!isKnockout(s)) continue;
    const straight = s.decides.includes("penalties") && !s.decides.includes("extra_time");
    const items = s.decides.map((d) =>
      say(`decides.${d === "penalties" && straight ? "penaltiesOnly" : d}`),
    );
    // a tie whose rule nobody read says so: an empty place would read as «nothing decides it»
    const unread = items.length === 0 ? { note: say("ties.unread") } : {};
    const key = `${s.legs}|${items.join()}`;
    const rule = rules.get(key) ?? { legs: s.legs, rounds: [], items, ...unread };
    rule.rounds.push(...rounds.filter((r) => !rule.rounds.includes(r)));
    rules.set(key, rule);
  }
  const lists = [...rules.values()];
  // by how it is played, unless two rules are played alike: then by its rounds
  const alike = (r: (typeof lists)[number]) => lists.filter((x) => x.legs === r.legs).length > 1;
  const title = (r: (typeof lists)[number]) =>
    lists.length === 1 ? null : r.legs && !alike(r) ? say(`legs.${r.legs}`) : together(r.rounds);
  return lists.length > 0
    ? [
        {
          title: say("ties.tie"),
          lists: lists.map((r) => ({
            title: title(r),
            items: r.items,
            ...(r.note ? { note: r.note } : {}),
          })),
          notes: [],
        },
      ]
    : [];
}

export function formatTies(f: CompetitionFormat): FormatOrder[] {
  const all = f.tournaments.flatMap((x) => {
    const c: PhaseContext = { lead: leadOf(x.steps), alone: false, playOff: playOffsOf(x.steps) };
    return x.steps.map((s) => ({
      s,
      name: nameOf({ ...s, parts: [s] }, c),
      rounds: isKnockout(s) ? roundsOf(s, c) : [],
    }));
  });
  const tables = [...f.tournaments.flatMap((x) => (x.table ? [x.table] : [])), ...f.tables];
  return [...tableOrders(all, tables), ...tieOrder(all)];
}

// ── the competition's own sheet ─────────────────────────────────────────────────────────────────────────────────────────────

export interface SheetRow {
  label: string;
  value: string;
}

/** What the competition is: the names it goes by, who runs it, its confederation and its level. Only what its sheet has. */
export function sheetRows(f: CompetitionFormat): SheetRow[] {
  const rows: Array<[string, string | null]> = [
    ["official", f.official],
    ["aka", f.aka.length > 0 ? f.aka.join(", ") : null],
    ["organiser", f.organiser],
    ["confederation", f.confederation],
    ["division", f.division ? say("sheet.divisionOf", { n: f.division }) : null],
    // that no reserve side plays in a first division needs no telling
    [
      "reservesLabel",
      f.reserves && (f.reserves === "allowed" || (f.division ?? 1) > 1)
        ? say(`sheet.reserves.${f.reserves}`)
        : null,
    ],
  ];
  return rows.flatMap(([key, value]) => (value ? [{ label: say(`sheet.${key}`), value }] : []));
}

// ── without a regulation ────────────────────────────────────────────────────────────────────────────────────────────────────

/** How it is played as the sheet has it: the format, and how it ends in one sentence, written in Spanish. */
export function formatSummary(
  f: CompetitionFormat,
  supercup: boolean,
): { title: string; text: string | null } | null {
  if (!f.format) return null;
  // a super cup's format is «knock-out», and it is one tie: only its sentence tells the ones with semi-finals
  const one = supercup && f.format === "knockout" && !f.text;
  const text = getLocale() === "es" ? f.text : null;
  const legs = f.legs && f.format !== "single_match" ? say(`legsGeneral.${f.legs}`) : null;
  return {
    title: say(one ? "tie" : `general.${f.format}`),
    text: text ? text.charAt(0).toUpperCase() + text.slice(1) : legs,
  };
}

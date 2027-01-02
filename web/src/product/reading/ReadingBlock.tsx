/**
 * ANÁLISIS PREDIGOL, the structured reading (plan UX, A9; section 26): six sections - summary, context, data, market, risks
 * and PrediGol's conclusion - each a list of facts the API sends as codes with their references, written here in the reader's
 * language. No AI writes it and no visit calls one: «Escrita con los datos de PrediGol de las 12:30».
 *
 * Every state shows: loading, an error with its reference and a retry, the owner having turned it off (said, not hidden) and a
 * partial reading when PrediGol has not gathered the match's context yet. The conclusion carries its caveat: a probability is
 * not a recommendation, and a PrediGol pick is published apart.
 *
 * THE CHRONICLE (A11, UX-025). When the API sends one - the story of the match written by PrediGol's AI from the match's own
 * facts and verified news, and checked sentence by sentence before it was stored - the block shows it first, in the page's
 * language: the lead, a paragraph for each side under its name, the head-to-head and what could go wrong, then the outlets of
 * the news it tells («Fuentes»). It says nothing of the forecast, the market or a pick: those stay below it, written from the
 * reading's own templates («Lo que dicen las casas» and, only when the chronicle does not say what may be expected, «Conclusión de
 * PrediGol»). Without a chronicle, the facts: never a text the server did
 * not validate.
 *
 * THE DERIVED SECTIONS (UX-011). Besides the six, the API sends key_points, value and factors, written from the same facts
 * with no AI. This block is the six and only the six (the derived ones repeat what the six say).
 *
 * THE RESUMEN'S ONE READING (plan Partidos y Match Center, R2: `ReadingLeadView`, inside PrediGol Intelligence). The
 * chronicle's first stretch when there is one; otherwise the structured reading as a short running text - the summary with
 * its key points, how the sides arrive, the key absences, what could go wrong and the conclusion. Never both.
 */
import { useId, type ReactNode } from "react";
import {
  BarChart3,
  BookOpenText,
  CircleHelp,
  Gauge,
  Info,
  ListOrdered,
  Sparkles,
  Telescope,
  TrendingUp,
  TriangleAlert,
} from "lucide-react";
import { Loading } from "@/components/system/Loading";
import { useNoPrices } from "@/lib/auth/AuthProvider";
import { getLocale, t } from "@/lib/i18n";
import { formatDateTime, formatTime, relativeDay } from "@/lib/time";
import { onDemand } from "@/lib/onDemand";
import { cn } from "@/lib/utils";
import type {
  BaseSectionKey,
  MatchReading,
  NarrativeSection,
  NarrativeSectionKey,
  NarrativeSentence,
  ReadingFact,
  ReadingNarrative,
  ReadingSection,
} from "@/lib/api/v1/types_reading";
import { ErrorState, SkeletonBlock } from "@/product/shared/States";
import { whole } from "@/product/shared/whole";
import { useUsefulMoment } from "@/product/feedback/moments";
import { ExplainButton } from "@/product/explain/ExplainSheet";
import { HelpfulVote } from "@/product/feedback/HelpfulVote";
import { useIdeasOn } from "@/product/ideas/useIdeasOn";
import type { MatchCtx } from "@/product/match/context";
import { TeamLogo } from "@/components/football/Logos";
import { FoldedParts, type FoldedPart } from "./FoldedParts";
import { factText } from "./text";
import { keyFigures } from "./figuresModel";
import { KeyFiguresView } from "./KeyFigures";
import { placesOfMatch, spotMapOfMatch, type SpotMap, type TablePlaces } from "./spots";
import { isUnknown } from "./unknown";
import { useReading, type ReadingLoad } from "./useReading";

/** The pick that comes out of the chronicle (UX-581): the owner's alone for now, so no reader brings its code. */
const IdeaAtReading = onDemand(
  () => import("@/product/ideas/IdeaAtReading").then((m) => m.IdeaAtReading),
  null,
);

/** The six sections of the structured reading: the ones the full analysis shows. */
const BASE_KEYS: readonly BaseSectionKey[] = [
  "summary",
  "context",
  "data",
  "market",
  "risks",
  "conclusion",
];

function isBase(section: ReadingSection): boolean {
  return (BASE_KEYS as readonly string[]).includes(section.key);
}

/** The facts of one section of a reading, or none. */
function factsOf(reading: MatchReading, key: ReadingSection["key"]): ReadingFact[] {
  return reading.sections.find((s) => s.key === key)?.facts ?? [];
}

/** «Escrita con los datos de PrediGol de las 12:30», or of a day when it is not today's (UX-505: how and when, in one line). */
function writtenWith(how: "ai" | "data", iso: string | null | undefined): string {
  if (!iso) return t(`match.readingBlock.written.${how}`);
  return relativeDay(iso) === "today"
    ? t(`match.readingBlock.written.${how}At`, { time: formatTime(iso) })
    : t(`match.readingBlock.written.${how}AtDay`, { date: formatDateTime(iso) });
}

/** How much later than a chronicle its match must have been looked at again for it to be said. */
const LATER_MS = 3_600_000;

/** «Revisado hoy a las 2:59 pm: sigue igual»: the data of a chronicle written days ago are the same today, and nobody rewrote it for that (UX-602). */
function stillTheSame(
  narrative: ReadingNarrative,
  lookedAt: string | null | undefined,
): string | null {
  if (!lookedAt || narrative.refreshing || narrative.kept_from_before_kickoff) return null;
  if (!(Date.parse(lookedAt) - Date.parse(narrative.data_at) >= LATER_MS)) return null;
  return relativeDay(lookedAt) === "today"
    ? t("match.readingBlock.written.sameAt", { time: formatTime(lookedAt) })
    : t("match.readingBlock.written.sameAtDay", { date: formatDateTime(lookedAt) });
}

/**
 * How a chronicle was written and with data of when, under the title. IA-343: one the code wrote from the match's data
 * (`level: "basic"`) does not carry the AI's spark: only the AI's own chronicle is «Escrita con IA».
 */
export function NarrativeLabel({
  narrative,
  lookedAt = null,
}: {
  narrative: ReadingNarrative;
  /** When the match was last looked at, before it starts. */
  lookedAt?: string | null | undefined;
}) {
  // IA-589: for the minutes in which the match already knows something this chronicle does not tell, it says that the next one is on its way (UX-539)
  const next = narrative.refreshing ? (
    <span data-testid="narrative-refreshing">. {t("match.readingBlock.refreshing")}</span>
  ) : null;
  const same = stillTheSame(narrative, lookedAt);
  const checked = same ? <span data-testid="narrative-checked">. {whole(same)}</span> : null;
  if (narrative.level === "basic")
    return (
      <span data-level="basic">
        {whole(writtenWith("data", narrative.data_at))}
        {checked}
        {next}
      </span>
    );
  return (
    <span className="inline-flex items-start gap-1" data-level="full">
      <Sparkles aria-hidden className="mt-0.5 h-3 w-3 shrink-0" />
      <span>
        {whole(writtenWith("ai", narrative.data_at))}
        {checked}
        {next}
      </span>
    </span>
  );
}

/**
 * A match whose data cannot tell a story yet (`narrative_state: "insufficient"`, accepted from Intelligence on 13-dic-2026): said
 * plainly, never dressed as a chronicle. A match whose chronicle is still being written says nothing more than before.
 */
function InsufficientNote({
  reading,
  played = false,
}: {
  reading: MatchReading;
  played?: boolean;
}) {
  if (reading.narrative_state !== "insufficient" || reading.narrative) return null;
  return (
    <p
      className="flex items-start gap-2 rounded-lg border border-border bg-elevated/40 px-3 py-2 text-xs text-muted-foreground"
      data-testid="reading-insufficient"
    >
      <Info aria-hidden className="mt-0.5 h-3.5 w-3.5 shrink-0" />
      {/* UX-325: «Todavía» only before the whistle - once the match has started there is no more to wait for */}
      {t(played ? "match.readingBlock.insufficientPlayed" : "match.readingBlock.insufficient")}
    </p>
  );
}

function sentences(facts: ReadingFact[]): Array<{ fact: ReadingFact; text: string }> {
  return facts.flatMap((fact) => {
    const text = factText(fact);
    return text ? [{ fact, text }] : [];
  });
}

function FactList({ facts, testId }: { facts: ReadingFact[]; testId?: string }) {
  const lines = sentences(facts);
  return (
    <ul className="space-y-1.5" data-testid={testId}>
      {lines.map(({ fact, text }, i) => (
        <li
          key={`${fact.code}-${i}`}
          data-testid="reading-fact"
          data-code={fact.code}
          data-ref={fact.ref}
          className="text-sm leading-relaxed text-foreground/90"
        >
          {whole(text)}
        </li>
      ))}
    </ul>
  );
}

/** The sections the Análisis tells side by side: what each team brings (Contexto) and its numbers (Datos). */
const BY_SIDE: readonly ReadingSection["key"][] = ["context", "data"];

/** A side's facts under its crest and name (the lámina P04's «Contexto» cards). */
function SideFacts({
  name,
  logo,
  facts,
  side,
}: {
  name: string;
  logo: string | null | undefined;
  facts: ReadingFact[];
  side: "home" | "away";
}) {
  return (
    <div
      data-testid={`reading-side-${side}`}
      className="space-y-2 rounded-lg border border-border/70 bg-elevated/40 px-3 py-2.5"
    >
      <p className="flex items-center gap-2 text-sm font-semibold">
        <TeamLogo src={logo} name={name} size={24} />
        <span className="min-w-0 break-words">{name}</span>
      </p>
      <FactList facts={facts} />
    </div>
  );
}

function SectionView({
  section,
  teams,
  titled = true,
}: {
  section: ReadingSection;
  teams?: ChronicleTeams | undefined;
  /** False where its title is already over it. */
  titled?: boolean;
}) {
  const id = useId();
  const bySide = teams && BY_SIDE.includes(section.key);
  const home = bySide ? section.facts.filter((f) => factSide(f, teams) === "home") : [];
  const away = bySide ? section.facts.filter((f) => factSide(f, teams) === "away") : [];
  const rest = bySide ? section.facts.filter((f) => factSide(f, teams) === null) : section.facts;
  return (
    <section
      aria-labelledby={id}
      data-testid={`reading-section-${section.key}`}
      className="space-y-2"
    >
      <h3
        id={id}
        className={cn(
          "text-xs font-semibold uppercase tracking-[0.08em] text-muted-foreground",
          !titled && "sr-only",
        )}
      >
        {t(`match.readingBlock.sections.${section.key}`)}
      </h3>
      {rest.length ? <FactList facts={rest} /> : null}
      {teams && (home.length || away.length) ? (
        <div className="space-y-2 @3xl:grid @3xl:grid-cols-2 @3xl:gap-5 @3xl:space-y-0">
          {home.length ? (
            <SideFacts name={teams.home} logo={teams.homeLogo} facts={home} side="home" />
          ) : null}
          {away.length ? (
            <SideFacts name={teams.away} logo={teams.awayLogo} facts={away} side="away" />
          ) : null}
        </div>
      ) : null}
    </section>
  );
}

const TONE = {
  ours: "bg-primary-soft text-primary",
  info: "bg-info-soft text-info",
  risk: "bg-warning-soft text-warning",
  plain: "bg-elevated text-muted-foreground",
} as const;

/** What marks a part that is not a side's: an icon in its tile. */
function Tile({ tone, children }: { tone: keyof typeof TONE; children: ReactNode }) {
  return (
    <span
      className={cn(
        "flex h-9 w-9 items-center justify-center rounded-lg [&_svg]:h-5 [&_svg]:w-5",
        TONE[tone],
      )}
    >
      {children}
    </span>
  );
}

/** Two parts a row at the desk (from 48 rem of the reading on); on the phone and the tablet, one after another. */
const PARTS = "space-y-4 @3xl:grid @3xl:grid-cols-2 @3xl:gap-5 @3xl:space-y-0";

/**
 * A part of the reading in its card, so that it is not a wall of text (the owner, 24-dic-2026; lámina P04): what marks it - a side's
 * crest, an icon -, its heading, which says it in words, and its text. Alone in its row at the desk, it takes the whole row, with
 * its heading at the left.
 */
function Part({
  testId,
  mark,
  title,
  beside,
  risk = false,
  children,
}: {
  testId: string;
  mark: ReactNode;
  title: string;
  /** It shares its row at the desk. */
  beside: boolean;
  risk?: boolean;
  children: ReactNode;
}) {
  const id = useId();
  return (
    <section
      aria-labelledby={id}
      data-testid={testId}
      data-beside={beside}
      className={cn(
        "rounded-xl border p-4 @3xl:p-5",
        risk ? "border-warning/30 bg-warning-soft/40" : "border-border/70 bg-elevated/40",
        !beside &&
          "@3xl:col-span-2 @3xl:grid @3xl:grid-cols-[13rem_minmax(0,1fr)] @3xl:items-start @3xl:gap-x-8",
      )}
    >
      <div className={cn("mb-3 flex items-center gap-3", !beside && "@3xl:mb-0 @3xl:min-h-9")}>
        <span aria-hidden className="flex shrink-0 gap-1 empty:hidden">
          {mark}
        </span>
        <h3
          id={id}
          className="min-w-0 break-words font-display text-base font-semibold leading-snug"
        >
          {title}
        </h3>
      </div>
      <div className={cn(!beside && "@3xl:pt-1")}>{children}</div>
    </section>
  );
}

/** What the reading closes with, and what marks each: the market, the risks and PrediGol's conclusion. */
const CLOSING: Partial<Record<ReadingSection["key"], ReactNode>> = {
  market: (
    <Tile tone="plain">
      <TrendingUp />
    </Tile>
  ),
  risks: (
    <Tile tone="risk">
      <TriangleAlert />
    </Tile>
  ),
  conclusion: (
    <Tile tone="ours">
      <Gauge />
    </Tile>
  ),
};

/** Those parts in their cards. One with nothing to say (or only codes this page does not know) is left out. */
function Closing({ sections }: { sections: readonly ReadingSection[] }) {
  const said = sections.filter((s) => CLOSING[s.key] && sentences(s.facts).length > 0);
  if (!said.length) return null;
  return (
    <div className={PARTS}>
      {said.map((s, i) => (
        <Part
          key={s.key}
          testId={`reading-section-${s.key}`}
          mark={CLOSING[s.key]}
          title={t(`match.readingBlock.sections.${s.key}`)}
          beside={said.length % 2 === 0 || i < said.length - 1}
          risk={s.key === "risks"}
        >
          <div className="space-y-2">
            <FactList facts={s.facts} />
            {s.key === "market" && s.facts.some((f) => f.code !== "market_unpriced") ? (
              <Note>{t("match.readingBlock.marketNote")}</Note>
            ) : null}
          </div>
        </Part>
      ))}
    </div>
  );
}

/** The chronicle's sections in the order they are read. */
const CHRONICLE_KEYS: readonly NarrativeSectionKey[] = [
  "summary",
  "home",
  "away",
  "h2h",
  "markets",
  "outlook",
  "risks",
];

/** The teams' names for the headings of the two sides' paragraphs (without them: «Local» and «Visitante»). */
export interface ChronicleTeams {
  home: string;
  away: string;
  /** The crests of the two sides, when the page has them (the Análisis draws them by each side's name). */
  homeLogo?: string | null | undefined;
  awayLogo?: string | null | undefined;
  /** The table's international spots, for the key figures («Europa League» instead of «plazas internacionales»). */
  spots?: SpotMap | undefined;
  /** Each side's place in that table, for the one the reading does not say. */
  places?: TablePlaces | undefined;
}

/** Which side a fact speaks of: the one its `team` parameter names, or none (a fact about the match). */
function factSide(fact: ReadingFact, teams: ChronicleTeams | undefined): "home" | "away" | null {
  const team = fact.params["team"];
  if (typeof team !== "string" || !teams) return null;
  if (team === teams.home) return "home";
  return team === teams.away ? "away" : null;
}

/**
 * At the desk the chronicle had lines of 137 letters, and the eye loses its place past some 90 (UX-448). What is read against each
 * other goes side by side there: the two sides, and the markets and what may be expected.
 */
const BESIDE: Partial<Record<NarrativeSectionKey, NarrativeSectionKey>> = {
  home: "away",
  away: "home",
  markets: "outlook",
  outlook: "markets",
};
const READABLE = "@3xl:max-w-2xl";

/** A paragraph of the chronicle: its sentences flow together, each keeping the references it rests on. */
function Paragraph({
  sentences,
  className,
}: {
  sentences: readonly NarrativeSentence[];
  className?: string | undefined;
}) {
  return (
    <p
      className={cn(
        "text-pretty break-words text-sm leading-relaxed text-foreground/90 sm:text-[0.95rem] sm:leading-7",
        className,
      )}
    >
      {sentences.map((s, i) => (
        <span key={i} data-testid="narrative-sentence" data-refs={s.refs.join(" ")}>
          {i > 0 ? " " : ""}
          {whole(s.text)}
        </span>
      ))}
    </p>
  );
}

/** What a sentence of a side tells, by what it rests on: how the side arrives, who plays - the news too -, and the table and the calendar. */
const TELLS: readonly RegExp[] = [
  /^P:(form|results|dossier\.teams)\b/,
  /^(E:|P:(absences|lineups|dossier\.(players|tactics))\b)/,
  /^P:(table_\w+|stakes|match_stakes|standings|calendar_notes|schedule)\b/,
];

/**
 * A side is some 100 words in one breath: a new paragraph where it turns to something else, once the one before has two sentences. A
 * sentence that rests on nothing of these goes on with the one before it.
 */
function byTurn(sentences: readonly NarrativeSentence[]): NarrativeSentence[][] {
  const groups: NarrativeSentence[][] = [];
  let last = -1;
  for (const s of sentences) {
    const tells = TELLS.findIndex((about) => s.refs.some((ref) => about.test(ref)));
    const group = groups.at(-1);
    if (!group || (tells >= 0 && tells !== last && group.length > 1)) groups.push([s]);
    else group.push(s);
    if (tells >= 0) last = tells;
  }
  return groups;
}

/**
 * The markets to watch are some 120 words (IA-538) and what may be expected some 100 (IA-546): a paragraph a market, by what its
 * sentences rest on, and the note that closes them.
 */
function byMarket(sentences: readonly NarrativeSentence[]): NarrativeSentence[][] {
  const groups: NarrativeSentence[][] = [];
  let last: string | null = null;
  for (const s of sentences) {
    const on = s.refs.join(" ");
    if (on === last) groups.at(-1)?.push(s);
    else groups.push([s]);
    last = on;
  }
  return groups;
}

/** What could go wrong, and what PrediGol does not have, which closes it, are two things (UX-458). */
function byKnown(sentences: readonly NarrativeSentence[]): NarrativeSentence[][] {
  const from = sentences.findIndex(isUnknown);
  return from > 0 ? [sentences.slice(0, from), sentences.slice(from)] : [[...sentences]];
}

function paragraphs(section: NarrativeSection): readonly (readonly NarrativeSentence[])[] {
  if (section.key === "home" || section.key === "away") return byTurn(section.sentences);
  if (section.key === "markets" || section.key === "outlook") return byMarket(section.sentences);
  if (section.key === "risks") return byKnown(section.sentences);
  return [section.sentences];
}

/** The sentence that closes the markets rests on all of them. */
function isNote(group: readonly NarrativeSentence[]): boolean {
  return group.every((s) => s.refs.length > 1);
}

function chronicleTitle(section: NarrativeSection, teams: ChronicleTeams | undefined): string {
  const { key } = section;
  if (key === "home" || key === "away") {
    return teams?.[key] || t(`match.readingBlock.narrative.${key}`);
  }
  // UX-417: with no risk to tell, the paragraph only says what PrediGol does not have of the match (IA-533)
  if (onlyUnknown(section)) return t("match.readingBlock.narrative.unknown");
  return key === "summary"
    ? t("match.readingBlock.sections.summary")
    : t(`match.readingBlock.narrative.${key}`);
}

/** «Lo que falta por saber»: the last paragraph has no risk to tell. */
function onlyUnknown(section: NarrativeSection): boolean {
  return section.key === "risks" && section.sentences.every(isUnknown);
}

/** What marks each part of the chronicle: a side's crest, both for their history, and an icon for the rest. */
function markOf(
  section: NarrativeSection,
  teams: ChronicleTeams | undefined,
  size = 40,
): ReactNode {
  const crest = (side: "home" | "away", size: number) =>
    teams ? <TeamLogo src={teams[`${side}Logo`]} name={teams[side]} size={size} /> : null;
  switch (section.key) {
    case "home":
    case "away":
      return crest(section.key, size);
    case "h2h":
      return (
        <>
          {crest("home", 28)}
          {crest("away", 28)}
        </>
      );
    case "markets":
      return (
        <Tile tone="info">
          <BarChart3 />
        </Tile>
      );
    case "outlook":
      return (
        <Tile tone="ours">
          <Telescope />
        </Tile>
      );
    default:
      return onlyUnknown(section) ? (
        <Tile tone="plain">
          <CircleHelp />
        </Tile>
      ) : (
        CLOSING.risks
      );
  }
}

function ChronicleSection({
  section,
  teams,
  beside,
}: {
  section: NarrativeSection;
  teams: ChronicleTeams | undefined;
  beside: boolean;
}) {
  const id = useId();
  const testId = `narrative-section-${section.key}`;
  const title = chronicleTitle(section, teams);
  if (section.key === "summary")
    return (
      <section aria-labelledby={id} data-testid={testId} className="@3xl:col-span-2">
        <h3 id={id} className="sr-only">
          {title}
        </h3>
        <Paragraph
          sentences={section.sentences}
          className={cn("text-[0.95rem] text-foreground sm:text-base sm:leading-7", READABLE)}
        />
      </section>
    );
  const groups = paragraphs(section);
  // the two markets alone in their row share it, and the note that closes them goes under both
  const paired = !beside && section.key !== "home" && section.key !== "away" && groups.length > 2;
  return (
    <Part
      testId={testId}
      mark={markOf(section, teams)}
      title={title}
      beside={beside}
      risk={section.key === "risks" && !onlyUnknown(section)}
    >
      <div
        className={cn(
          "space-y-3",
          paired && "@3xl:grid @3xl:grid-cols-2 @3xl:gap-x-8 @3xl:gap-y-3 @3xl:space-y-0",
        )}
      >
        {groups.map((group, i) => (
          <Paragraph
            key={i}
            sentences={group}
            className={cn(!beside && READABLE, paired && isNote(group) && "@3xl:col-span-2")}
          />
        ))}
      </div>
    </Part>
  );
}

/**
 * The chronicle in the page's language: the lead, a paragraph for each side, the head-to-head and the risks - each only when
 * the match has something to say there - then the outlets of the news it tells.
 */
export function NarrativeBody({
  narrative,
  teams,
}: {
  narrative: ReadingNarrative;
  teams?: ChronicleTeams | undefined;
}) {
  const sections = getLocale() === "es" ? narrative.es : narrative.en;
  const said = CHRONICLE_KEYS.flatMap(
    (key) => sections.find((s) => s.key === key && s.sentences.length > 0) ?? [],
  );
  return (
    <div className="space-y-4" data-testid="reading-narrative" data-version={narrative.version}>
      <div className={PARTS}>
        {said.map((section) => (
          <ChronicleSection
            key={section.key}
            section={section}
            teams={teams}
            beside={said.some((s) => s.key === BESIDE[section.key])}
          />
        ))}
      </div>
      <Outlets narrative={narrative} />
    </div>
  );
}

const wordsIn = (texts: readonly string[]) =>
  texts.reduce((n, text) => n + text.split(/\s+/).filter(Boolean).length, 0);

/** The chronicle's parts for the folded view (UX-623): the same paragraphs, under the same names. Its lead is read above them. */
function chronicleParts(
  sections: readonly NarrativeSection[],
  teams: ChronicleTeams | undefined,
): FoldedPart[] {
  return CHRONICLE_KEYS.flatMap((key) => {
    const section = sections.find((s) => s.key === key && s.sentences.length > 0);
    if (!section || key === "summary") return [];
    return {
      key,
      testId: `narrative-section-${key}`,
      mark: key === "h2h" ? <Both teams={teams} /> : markOf(section, teams, 32),
      title: chronicleTitle(section, teams),
      words: wordsIn(section.sentences.map((x) => x.text)),
      children: paragraphs(section).map((group, i) => <Paragraph key={i} sentences={group} />),
    };
  });
}

/** The parts written from facts, one card each, folded: what the reading has besides its chronicle, or all of it without one. */
function factParts(
  sections: readonly ReadingSection[],
  teams: ChronicleTeams | undefined,
): FoldedPart[] {
  return sections.flatMap((s) => {
    const texts = sentences(s.facts).map((x) => x.text);
    if (texts.length === 0) return [];
    const mark = CLOSING[s.key] ?? (
      <Tile tone="info">
        <BarChart3 />
      </Tile>
    );
    return {
      key: s.key,
      testId: `reading-section-${s.key}`,
      mark,
      title: t(`match.readingBlock.sections.${s.key}`),
      words: wordsIn(texts),
      children: (
        <>
          {CLOSING[s.key] ? (
            <FactList facts={s.facts} />
          ) : (
            <SectionView section={s} teams={teams} titled={false} />
          )}
          {s.key === "market" && s.facts.some((f) => f.code !== "market_unpriced") ? (
            <Note>{t("match.readingBlock.marketNote")}</Note>
          ) : null}
        </>
      ),
    };
  });
}

/** «Cómo quedaría la tabla», folded with the rest. */
function tablePart(reading: MatchReading, teams: ChronicleTeams | undefined): FoldedPart[] {
  const figures = keyFigures(reading, teams);
  if (!figures?.table.length) return [];
  return [
    {
      key: "table",
      testId: "reading-section-table",
      mark: (
        <Tile tone="plain">
          <ListOrdered />
        </Tile>
      ),
      title: t("match.keyFigures.tableTitle"),
      words: 30,
      children: <KeyFiguresView reading={reading} teams={teams} only="table" />,
    },
  ];
}

/** Both crests in the room of one. */
function Both({ teams }: { teams: ChronicleTeams | undefined }) {
  return teams ? (
    <span className="flex -space-x-1.5">
      <TeamLogo src={teams.homeLogo} name={teams.home} size={22} />
      <TeamLogo src={teams.awayLogo} name={teams.away} size={22} />
    </span>
  ) : null;
}

/** Whether the chronicle tells the forecast in words («Qué puede esperarse», IA-546), the most careful of its versions. */
function tellsForecast(narrative: ReadingNarrative): boolean {
  const sections = getLocale() === "es" ? narrative.es : narrative.en;
  return sections.some((s) => s.key === "outlook" && s.sentences.length > 0);
}

/** The chronicle folded (UX-623): its lead to read, and each of its parts behind its name. */
function FoldedChronicle({
  narrative,
  teams,
  more,
}: {
  narrative: ReadingNarrative;
  teams: ChronicleTeams | undefined;
  more: readonly FoldedPart[];
}) {
  const sections = getLocale() === "es" ? narrative.es : narrative.en;
  const lead = sections.find((s) => s.key === "summary" && s.sentences.length > 0);
  return (
    <div className="space-y-5" data-testid="reading-narrative" data-version={narrative.version}>
      {lead ? (
        <section data-testid="narrative-section-summary" aria-label={chronicleTitle(lead, teams)}>
          <Paragraph
            sentences={lead.sentences}
            className="text-[0.95rem] text-foreground sm:text-base sm:leading-7"
          />
        </section>
      ) : null}
      <FoldedParts parts={[...chronicleParts(sections, teams), ...more]} />
      <Outlets narrative={narrative} />
    </div>
  );
}

/** The outlets of the news a chronicle tells, as Noticias names them: an address without its «www.» (UX-458). */
function Outlets({ narrative }: { narrative: ReadingNarrative }) {
  const names = (narrative.sources ?? []).map((o) => o.name.replace(/^www\./, ""));
  const outlets = [...new Set(names)].filter(Boolean);
  return outlets.length ? (
    <Note testId="narrative-sources">
      {t("match.readingBlock.narrative.sources", { names: outlets.join(", ") })}
    </Note>
  ) : null;
}

/** What a probability is not, once, at the foot of the reading; for who sees no picks, without speaking of them (UX-456). */
function Caveat() {
  const notes = useNoPrices() ? "football.caveat" : "caveat";
  return <Note testId="reading-caveat">{t(`match.readingBlock.${notes}`)}</Note>;
}

function Note({ children, testId }: { children: ReactNode; testId?: string }) {
  return (
    <p className="text-caption leading-snug text-subtle-foreground" data-testid={testId}>
      {children}
    </p>
  );
}

function Frame({
  titleId,
  children,
  label,
}: {
  titleId: string;
  children: ReactNode;
  /** The line under the title: how the reading was written, and with data of when. */
  label?: ReactNode;
}) {
  return (
    <section
      aria-labelledby={titleId}
      data-testid="match-reading"
      className="min-w-0 rounded-xl border border-border bg-card"
    >
      {/* Lámina P04: «ANÁLISIS PREDIGOL» as the section's overline, and under it how and when it was written */}
      <header className="px-4 pt-3.5">
        <h2
          id={titleId}
          className="flex items-center gap-2 text-xs font-bold uppercase tracking-[0.1em] text-primary"
        >
          <BookOpenText aria-hidden className="h-3.5 w-3.5 shrink-0" />
          <span className="min-w-0 break-words">{t("match.readingBlock.title")}</span>
        </h2>
        {label ? (
          <p className="mt-0.5 text-xs text-muted-foreground" data-testid="reading-label">
            {label}
          </p>
        ) : null}
      </header>
      <div className="@container space-y-5 px-4 pb-4 pt-3">{children}</div>
    </section>
  );
}

/**
 * The whole reading, from an answer of the API (apart from the query so a test can render it from a fixture). Its key figures
 * and its sentences are always open: the Análisis is where PrediGol's whole chronicle lives (UX-275), not a button that
 * unfolds it. What happened in a match that is over is told by the Análisis tab around it (`AnalysisTab`).
 */
export function ReadingView({
  load,
  footer,
  teams,
  played = false,
  folded = false,
}: {
  load: ReadingLoad;
  /** The end of a reading shown: «¿Te sirvió?» (plan UX, B6). */
  footer?: ReactNode;
  /** The names that head the chronicle's two paragraphs. */
  teams?: ChronicleTeams | undefined;
  /** The match has started, been played or will not be played as scheduled: «No hay datos suficientes», not «Todavía…». */
  played?: boolean;
  /** Its parts folded, under the match at a glance (UX-623): the key figures are drawn there. */
  folded?: boolean;
}) {
  const titleId = useId();
  if (load.status === "pending") {
    return (
      <Frame titleId={titleId}>
        <Loading className="space-y-3">
          <SkeletonBlock className="h-4 w-3/4" />
          <SkeletonBlock className="h-4 w-2/3" />
          <SkeletonBlock className="h-24" />
        </Loading>
      </Frame>
    );
  }
  if (load.status === "error") {
    return (
      <Frame titleId={titleId}>
        <ErrorState error={load.error} onRetry={load.retry} className="py-5" />
      </Frame>
    );
  }
  const reading = load.envelope.data;
  if (load.envelope.status !== "ok" || !reading) {
    return (
      <Frame titleId={titleId}>
        <p
          className="text-sm text-muted-foreground"
          data-empty-state
          data-testid="reading-unavailable"
        >
          {t("match.readingBlock.unavailable")}
        </p>
      </Frame>
    );
  }
  const narrative = reading.narrative ?? null;
  if (narrative) {
    // UX-505: a chronicle that says what may be expected already told the forecast; the same three figures again were one card more
    const told = tellsForecast(narrative);
    const apart = reading.sections.filter(
      (s) => s.key === "market" || (s.key === "conclusion" && !told),
    );
    return (
      <Frame
        titleId={titleId}
        label={<NarrativeLabel narrative={narrative} lookedAt={played ? null : reading.data_at} />}
      >
        {folded ? (
          <FoldedChronicle
            narrative={narrative}
            teams={teams}
            more={[...tablePart(reading, teams), ...factParts(apart, teams)]}
          />
        ) : (
          <>
            <KeyFiguresView reading={reading} teams={teams} />
            <NarrativeBody narrative={narrative} teams={teams} />
            <Closing sections={apart} />
          </>
        )}
        <Caveat />
        {footer}
      </Frame>
    );
  }
  // «Cómo quedaría la tabla» is a table of its own above (`KeyFiguresView`): its three sentences would say it again
  const sections = reading.sections.filter(isBase).map((s) => ({
    ...s,
    facts: s.facts.filter((f) => f.code !== "table_after"),
  }));
  return (
    <Frame
      titleId={titleId}
      label={whole(writtenWith("data", reading.data_at ?? reading.forecast_at))}
    >
      <InsufficientNote reading={reading} played={played} />
      {!reading.complete ? (
        <p
          className="flex items-start gap-2 rounded-lg border border-border bg-elevated/40 px-3 py-2 text-xs text-muted-foreground"
          data-testid="reading-partial"
        >
          <TriangleAlert aria-hidden className="mt-0.5 h-3.5 w-3.5 shrink-0" />
          {t("match.readingBlock.incomplete")}
        </p>
      ) : null}
      {folded ? (
        <>
          {sections
            .filter((s) => s.key === "summary")
            .map((s) => (
              <SectionView key={s.key} section={s} titled={false} />
            ))}
          <FoldedParts
            parts={[
              ...tablePart(reading, teams),
              ...factParts(
                sections.filter((s) => s.key !== "summary"),
                teams,
              ),
            ]}
          />
        </>
      ) : (
        <>
          <KeyFiguresView reading={reading} teams={teams} />
          {sections
            .filter((s) => !CLOSING[s.key])
            .map((s) => (
              <SectionView key={s.key} section={s} teams={teams} />
            ))}
          <Closing sections={sections} />
        </>
      )}
      <Caveat />
      {footer}
    </Frame>
  );
}

/**
 * The Análisis tab's reading. A reading shown is a useful moment (the monthly survey may follow, B6) and ends with
 * «¿Te sirvió?» about it - the narrative's, or the facts'.
 */
export function ReadingBlock({ ctx, folded = false }: { ctx: MatchCtx; folded?: boolean }) {
  const load = useReading(ctx);
  const reading =
    load.status === "success" && load.envelope.status === "ok" ? load.envelope.data : null;
  useUsefulMoment("analysis_opened", reading !== null);
  const ideas = useIdeasOn();
  const fixtureId = Number(ctx.fixtureId);
  const table = ctx.center.data?.standings;
  const lines = table?.status === "ok" ? table.data : [];
  return (
    <div className="space-y-2">
      <ReadingView
        load={load}
        folded={folded}
        played={ctx.phase !== "scheduled" && ctx.phase !== "postponed"}
        teams={{
          home: ctx.match.home.name,
          away: ctx.match.away.name,
          homeLogo: ctx.match.home.logo_url,
          awayLogo: ctx.match.away.logo_url,
          spots: spotMapOfMatch(lines, ctx.center.data?.standings_tables),
          places: placesOfMatch(lines),
        }}
        footer={
          reading ? (
            <>
              {ideas ? <IdeaAtReading fixtureId={fixtureId} /> : null}
              <HelpfulVote
                subject={reading.narrative ? "narrative" : "reading"}
                subjectId={reading.fixture_id}
              />
            </>
          ) : null
        }
      />
      {Number.isInteger(fixtureId) && fixtureId > 0 ? (
        <div className="flex px-1">
          <ExplainButton entity="match" itemId={fixtureId} testId="explain-match" />
        </div>
      ) : null}
    </div>
  );
}

/** Whether a fact is already among others (the same code from the same place). */
function isIn(fact: ReadingFact, others: readonly ReadingFact[]): boolean {
  return others.some((o) => o.code === fact.code && o.ref === fact.ref);
}

/** «Por qué hay valor» belongs to a published pick: the pick's own card, under the reading, says it. */
const PICK_CODES: ReadonlySet<string> = new Set(["value_pick", "value_price"]);
/** How the sides arrive and what they play for. */
const ARRIVAL_CODES: ReadonlySet<string> = new Set([
  "stakes_zone",
  "stakes_gap_up",
  "stakes_gap_down",
  "stakes_pressure",
  "first_leg",
  "tie_outlook",
  "form",
  "streak_unbeaten",
  "streak_winless",
]);
/** The verified news of the match: its key absences. */
const NEWS_CODES: ReadonlySet<string> = new Set(["key_absences"]);
/** A short text: at most this many sentences on how the sides arrive, and the two main risks. */
const MAX_ARRIVAL = 4;
const MAX_RISKS = 2;

type LeadParagraphKey = "summary" | "arrival" | "news" | "risks" | "conclusion";

interface LeadParagraph {
  key: LeadParagraphKey;
  facts: ReadingFact[];
}

/**
 * The structured reading as a short running text (plan Partidos y Match Center, R2): what the match is with its key points,
 * how the sides arrive and what they play for, the verified news (key absences), what could go wrong (two risks at most) and
 * PrediGol's conclusion - each paragraph only when it has a sentence, and each sentence said once.
 */
function leadParagraphs(reading: MatchReading): LeadParagraph[] {
  const said: ReadingFact[] = [];
  const take = (facts: readonly ReadingFact[], max = Infinity): ReadingFact[] => {
    const out: ReadingFact[] = [];
    for (const { fact } of sentences([...facts])) {
      if (out.length >= max || isIn(fact, said)) continue;
      said.push(fact);
      out.push(fact);
    }
    return out;
  };
  const keyPoints = factsOf(reading, "key_points").filter(
    (f) => !PICK_CODES.has(f.code) && !NEWS_CODES.has(f.code),
  );
  const context = [...factsOf(reading, "context"), ...factsOf(reading, "data")];
  const paragraphs: LeadParagraph[] = [
    { key: "summary", facts: take([...factsOf(reading, "summary"), ...keyPoints]) },
    {
      key: "arrival",
      facts: take(
        context.filter((f) => ARRIVAL_CODES.has(f.code)),
        MAX_ARRIVAL,
      ),
    },
    { key: "news", facts: take(context.filter((f) => NEWS_CODES.has(f.code))) },
    { key: "risks", facts: take(factsOf(reading, "risks"), MAX_RISKS) },
    {
      key: "conclusion",
      // the result PrediGol expects, once: the summary already said it
      facts: take(
        factsOf(reading, "conclusion").filter(
          (f) =>
            !PICK_CODES.has(f.code) &&
            !(
              f.code === "likely" &&
              said.some((x) => x.code === "expected_result" && x.ref === f.ref)
            ),
        ),
      ),
    },
  ];
  return paragraphs.filter((p) => p.facts.length > 0);
}

/** The facts of a paragraph flowing together, each sentence keeping its code and the place it comes from. */
function FactParagraph({ facts, lead }: { facts: ReadingFact[]; lead?: ReactNode }) {
  return (
    <p className="break-words text-sm leading-relaxed text-foreground/90">
      {lead ? <strong className="font-semibold text-foreground">{lead} </strong> : null}
      {sentences(facts).map(({ fact, text }, i) => (
        <span
          key={`${fact.code}-${i}`}
          data-testid="reading-fact"
          data-code={fact.code}
          data-ref={fact.ref}
        >
          {i > 0 ? " " : ""}
          {whole(text)}
        </span>
      ))}
    </p>
  );
}

/** The short version stops here: past this many letters it closes with the sentence it is in, two of them at least. */
const SHORT = 230;

/** The first sentences of the lead, as many as a glance takes; the rest is one tap away, in Análisis. */
export function shortLead(sentences: readonly NarrativeSentence[]): NarrativeSentence[] {
  const out: NarrativeSentence[] = [];
  let letters = 0;
  for (const s of sentences) {
    if (out.length > 1 && letters + s.text.length > SHORT) break;
    out.push(s);
    letters += s.text.length;
  }
  return out;
}

/** The chronicle's first stretch: its lead, or the first section it has. */
function chronicleLead(narrative: ReadingNarrative): NarrativeSection | null {
  const sections = getLocale() === "es" ? narrative.es : narrative.en;
  for (const key of CHRONICLE_KEYS) {
    const found = sections.find((s) => s.key === key && s.sentences.length > 0);
    if (found) return found;
  }
  return null;
}

/**
 * ONE reading of the match, for PrediGol Intelligence in the Resumen (plan Partidos y Match Center, R2): the chronicle's
 * first stretch when the API sends one (written for the story in force: `FBI_USER_NARRATIVE` on, or the owner's preview),
 * with the time of its data; otherwise the structured reading as a short running text (`leadParagraphs`). Never both:
 * the whole of either is in Análisis. Its own states: a skeleton, an error with a retry, the owner having turned it off.
 */
export function ReadingLeadView({
  load,
  compact = false,
}: {
  load: ReadingLoad;
  /** The Resumen's short version (UX-275): the summary and what could go wrong, then the way to the whole chronicle. */
  compact?: boolean;
}) {
  if (load.status === "pending") {
    return (
      // as tall as a first stretch usually is - more lines on a phone -, so what follows moves little when it comes (UX-488)
      <Loading className="space-y-2" data-testid="reading-lead" data-kind="loading">
        <SkeletonBlock className="h-4 w-1/2" />
        {["w-full", "w-11/12", "w-full", "w-10/12"].map((width, i) => (
          <SkeletonBlock key={i} className={cn("h-4", width, i > 1 && "lg:hidden")} />
        ))}
        <SkeletonBlock className="h-4 w-2/3" />
      </Loading>
    );
  }
  if (load.status === "error") {
    return (
      <div data-testid="reading-lead" data-kind="error">
        <ErrorState error={load.error} onRetry={load.retry} className="py-4" />
      </div>
    );
  }
  const reading = load.envelope.data;
  if (load.envelope.status !== "ok" || !reading) {
    return (
      <p
        className="text-sm text-muted-foreground"
        data-empty-state
        data-testid="reading-lead"
        data-kind="unavailable"
      >
        {t("match.readingBlock.unavailable")}
      </p>
    );
  }
  const narrative = reading.narrative ?? null;
  const lead = narrative ? chronicleLead(narrative) : null;
  if (narrative && lead) {
    return (
      <div className="space-y-2" data-testid="reading-lead" data-kind="narrative">
        <p className="text-caption text-muted-foreground" data-testid="reading-label">
          {/* the Resumen shows it only before the match starts */}
          <NarrativeLabel narrative={narrative} lookedAt={reading.data_at} />
        </p>
        <div data-testid="reading-narrative-lead" data-section={lead.key}>
          <Paragraph sentences={compact ? shortLead(lead.sentences) : lead.sentences} />
        </div>
      </div>
    );
  }
  const paragraphs = leadParagraphs(reading).filter(
    (p) => !compact || p.key === "summary" || p.key === "risks",
  );
  return (
    <div className="space-y-2.5" data-testid="reading-lead" data-kind="facts">
      <p className="text-caption text-muted-foreground" data-testid="reading-label">
        {whole(writtenWith("data", reading.data_at ?? reading.forecast_at))}
      </p>
      <InsufficientNote reading={reading} />
      {!reading.complete ? (
        <p
          className="flex items-start gap-2 rounded-lg border border-border bg-elevated/40 px-3 py-2 text-xs text-muted-foreground"
          data-testid="reading-partial"
        >
          <TriangleAlert aria-hidden className="mt-0.5 h-3.5 w-3.5 shrink-0" />
          {t("match.readingBlock.incomplete")}
        </p>
      ) : null}
      {paragraphs.map((p) => (
        <div key={p.key} data-testid={`reading-lead-${p.key}`}>
          <FactParagraph
            facts={p.facts}
            lead={p.key === "risks" ? t("match.intelligence.risksLead") : undefined}
          />
        </div>
      ))}
      {!compact && paragraphs.some((p) => p.key === "conclusion") ? <Caveat /> : null}
    </div>
  );
}

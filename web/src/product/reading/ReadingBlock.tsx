/**
 * ANÁLISIS PREDIGOL, the structured reading (plan UX, A9; section 26): six sections - summary, context, data, market, risks
 * and PrediGol's conclusion - each a list of facts the API sends as codes with their references, written here in the reader's
 * language. No AI writes it and no visit calls one: «Lectura automática con los datos de PrediGol», with the time of its data.
 *
 * Every state shows: loading, an error with its reference and a retry, the owner having turned it off (said, not hidden) and a
 * partial reading when PrediGol has not gathered the match's context yet. The conclusion carries its caveat: a probability is
 * not a recommendation, and a PrediGol pick is published apart.
 *
 * THE CHRONICLE (A11, UX-025). When the API sends one - the story of the match written by PrediGol's AI from the match's own
 * facts and verified news, and checked sentence by sentence before it was stored - the block shows it first, in the page's
 * language: the lead, a paragraph for each side under its name, the head-to-head and what could go wrong, then the outlets of
 * the news it tells («Fuentes»). It says nothing of the forecast, the market or a pick: those stay below it, written from the
 * reading's own templates («Mercado», «Conclusión de PrediGol»). Without a chronicle, the facts: never a text the server did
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
import { BookOpenText, Info, Sparkles, TriangleAlert } from "lucide-react";
import { Loading } from "@/components/system/Loading";
import { getLocale, t } from "@/lib/i18n";
import { formatDateTime, formatTime, relativeDay } from "@/lib/time";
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
import type { MatchCtx } from "@/product/match/context";
import { TeamLogo } from "@/components/football/Logos";
import { factText } from "./text";
import { KeyFiguresView } from "./KeyFigures";
import { spotMapOfMatch, type SpotMap } from "./spots";
import { isUnknown } from "./unknown";
import { useReading, type ReadingLoad } from "./useReading";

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

/** The data's time: «Con datos de las 12:30», or of a day when it is not today's. */
function dataAt(iso: string): string {
  return relativeDay(iso) === "today"
    ? t("match.readingBlock.dataAt", { time: formatTime(iso) })
    : t("match.readingBlock.dataAtDay", { date: formatDateTime(iso) });
}

/**
 * How a chronicle was written, under the title. IA-343: one the code wrote from the match's data (`level: "basic"`) is a data
 * summary and says so, without the AI's spark: only the AI's own chronicle is «Redactado con IA».
 */
function NarrativeLabel({ narrative }: { narrative: ReadingNarrative }) {
  if (narrative.level === "basic")
    return <span data-level="basic">{t("match.readingBlock.narrative.basicLabel")}</span>;
  return (
    <span className="inline-flex items-start gap-1" data-level="full">
      <Sparkles aria-hidden className="mt-0.5 h-3 w-3 shrink-0" />
      {t("match.readingBlock.narrative.label")}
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

/** The narrative's time: «Escrito con datos de las 12:30», or of a day. */
function writtenAt(iso: string): string {
  return relativeDay(iso) === "today"
    ? t("match.readingBlock.narrative.writtenAt", { time: formatTime(iso) })
    : t("match.readingBlock.narrative.writtenAtDay", { date: formatDateTime(iso) });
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
}: {
  section: ReadingSection;
  teams?: ChronicleTeams | undefined;
}) {
  const id = useId();
  const tableNote = section.facts.some((f) => f.code === "table_after");
  const bySide = teams && BY_SIDE.includes(section.key);
  const home = bySide ? section.facts.filter((f) => factSide(f, teams) === "home") : [];
  const away = bySide ? section.facts.filter((f) => factSide(f, teams) === "away") : [];
  const rest = bySide ? section.facts.filter((f) => factSide(f, teams) === null) : section.facts;
  const risks = section.key === "risks";
  return (
    <section
      aria-labelledby={id}
      data-testid={`reading-section-${section.key}`}
      className={
        risks
          ? "space-y-2 rounded-lg border border-warning/30 bg-warning-soft/40 px-3 py-2.5"
          : "space-y-2"
      }
    >
      <h3
        id={id}
        className="text-xs font-semibold uppercase tracking-[0.08em] text-muted-foreground"
      >
        {t(`match.readingBlock.sections.${section.key}`)}
      </h3>
      {rest.length ? <FactList facts={rest} /> : null}
      {teams && home.length ? (
        <SideFacts name={teams.home} logo={teams.homeLogo} facts={home} side="home" />
      ) : null}
      {teams && away.length ? (
        <SideFacts name={teams.away} logo={teams.awayLogo} facts={away} side="away" />
      ) : null}
      {tableNote ? <Note>{t("match.facts.tableNote")}</Note> : null}
      {section.key === "market" && section.facts.some((f) => f.code !== "market_unpriced") ? (
        <Note>{t("match.readingBlock.marketNote")}</Note>
      ) : null}
      {section.key === "conclusion" ? (
        <Note testId="reading-caveat">{t("match.readingBlock.caveat")}</Note>
      ) : null}
    </section>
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
}

/** Which side a fact speaks of: the one its `team` parameter names, or none (a fact about the match). */
function factSide(fact: ReadingFact, teams: ChronicleTeams | undefined): "home" | "away" | null {
  const team = fact.params["team"];
  if (typeof team !== "string" || !teams) return null;
  if (team === teams.home) return "home";
  return team === teams.away ? "away" : null;
}

/** A paragraph of the chronicle: its sentences flow together, each keeping the references it rests on. */
function Paragraph({ sentences }: { sentences: readonly NarrativeSentence[] }) {
  return (
    <p className="break-words text-sm leading-relaxed text-foreground/90 sm:text-[0.95rem] sm:leading-7">
      {sentences.map((s, i) => (
        <span key={i} data-testid="narrative-sentence" data-refs={s.refs.join(" ")}>
          {i > 0 ? " " : ""}
          {whole(s.text)}
        </span>
      ))}
    </p>
  );
}

/**
 * The markets to watch are some 120 words (IA-538) and what may be expected some 90 (IA-546): a paragraph a market, by what its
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

function chronicleTitle(section: NarrativeSection, teams: ChronicleTeams | undefined): string {
  const { key } = section;
  if (key === "home" || key === "away") {
    return teams?.[key] || t(`match.readingBlock.narrative.${key}`);
  }
  // UX-417: with no risk to tell, the paragraph only says what PrediGol does not have of the match (IA-533)
  if (key === "risks" && section.sentences.every(isUnknown))
    return t("match.readingBlock.narrative.unknown");
  return key === "summary"
    ? t("match.readingBlock.sections.summary")
    : t(`match.readingBlock.narrative.${key}`);
}

function ChronicleSection({
  section,
  teams,
}: {
  section: NarrativeSection;
  teams: ChronicleTeams | undefined;
}) {
  const id = useId();
  const lead = section.key === "summary";
  return (
    <section
      aria-labelledby={id}
      data-testid={`narrative-section-${section.key}`}
      className={
        section.key === "risks"
          ? "space-y-1.5 rounded-lg border border-border bg-elevated/40 px-3 py-2.5"
          : "space-y-1.5"
      }
    >
      <h3
        id={id}
        className={
          lead
            ? "sr-only"
            : "min-w-0 break-words text-xs font-semibold uppercase tracking-[0.08em] text-muted-foreground"
        }
      >
        {chronicleTitle(section, teams)}
      </h3>
      {section.key === "markets" || section.key === "outlook" ? (
        <div className="space-y-2.5">
          {byMarket(section.sentences).map((group, i) => (
            <Paragraph key={i} sentences={group} />
          ))}
        </div>
      ) : (
        <Paragraph sentences={section.sentences} />
      )}
    </section>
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
  const outlets = (narrative.sources ?? []).map((o) => o.name).filter(Boolean);
  // UX-447: a chronicle that closes with the forecast in words cannot say that the forecast is told apart
  const forecast = sections.some((s) => s.key === "outlook" && s.sentences.length > 0);
  const apart = narrative.level === "basic" ? "apartBasic" : "apart";
  return (
    <div className="space-y-4" data-testid="reading-narrative" data-version={narrative.version}>
      {CHRONICLE_KEYS.flatMap((key) => {
        const section = sections.find((s) => s.key === key);
        return section && section.sentences.length
          ? [<ChronicleSection key={key} section={section} teams={teams} />]
          : [];
      })}
      {outlets.length ? (
        <Note testId="narrative-sources">
          {t("match.readingBlock.narrative.sources", { names: outlets.join(", ") })}
        </Note>
      ) : null}
      <Note testId="narrative-apart">
        {t(`match.readingBlock.narrative.${apart}${forecast ? "Outlook" : ""}`)}
      </Note>
    </div>
  );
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
  right,
  label,
}: {
  titleId: string;
  children: ReactNode;
  right?: ReactNode;
  /** The line under the title: how the reading was written. */
  label?: ReactNode;
}) {
  return (
    <section
      aria-labelledby={titleId}
      data-testid="match-reading"
      className="min-w-0 rounded-xl border border-border bg-card"
    >
      {/* Lámina P04: «ANÁLISIS PREDIGOL» as the section's overline, and when it was written under it on a phone (beside it
          the title broke into two lines and the hour into three). */}
      <header className="flex flex-wrap items-start justify-between gap-x-3 gap-y-1 px-4 pt-3.5 [&>*:last-child:not(:first-child)]:max-sm:basis-full [&>*:last-child:not(:first-child)]:max-sm:text-left">
        <div className="min-w-0">
          <h2
            id={titleId}
            className="flex items-center gap-2 text-xs font-bold uppercase tracking-[0.1em] text-primary"
          >
            <BookOpenText aria-hidden className="h-3.5 w-3.5 shrink-0" />
            <span className="min-w-0 break-words">{t("match.readingBlock.title")}</span>
          </h2>
          <p className="mt-0.5 text-xs text-muted-foreground" data-testid="reading-label">
            {label ?? t("match.readingBlock.label")}
          </p>
        </div>
        {right}
      </header>
      <div className="space-y-5 px-4 pb-4 pt-3">{children}</div>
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
}: {
  load: ReadingLoad;
  /** The end of a reading shown: «¿Te sirvió?» (plan UX, B6). */
  footer?: ReactNode;
  /** The names that head the chronicle's two paragraphs. */
  teams?: ChronicleTeams | undefined;
  /** The match has started, been played or will not be played as scheduled: «No hay datos suficientes», not «Todavía…». */
  played?: boolean;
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
    const apart = reading.sections.filter((s) => s.key === "market" || s.key === "conclusion");
    return (
      <Frame
        titleId={titleId}
        label={<NarrativeLabel narrative={narrative} />}
        right={
          <span
            className="shrink-0 text-right text-caption text-subtle-foreground"
            data-testid="reading-data-at"
          >
            {writtenAt(narrative.data_at)}
          </span>
        }
      >
        <KeyFiguresView reading={reading} teams={teams} />
        <NarrativeBody narrative={narrative} teams={teams} />
        {apart.map((s) => (
          <SectionView key={s.key} section={s} teams={teams} />
        ))}
        {footer}
      </Frame>
    );
  }
  const when = reading.data_at ?? reading.forecast_at;
  return (
    <Frame
      titleId={titleId}
      right={
        when ? (
          <span
            className="shrink-0 text-right text-caption text-subtle-foreground"
            data-testid="reading-data-at"
          >
            {dataAt(when)}
          </span>
        ) : null
      }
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
      <KeyFiguresView reading={reading} teams={teams} />
      {reading.sections.filter(isBase).map((s) => (
        <SectionView key={s.key} section={s} teams={teams} />
      ))}
      {footer}
    </Frame>
  );
}

/**
 * The Análisis tab's reading. A reading shown is a useful moment (the monthly survey may follow, B6) and ends with
 * «¿Te sirvió?» about it - the narrative's, or the facts'.
 */
export function ReadingBlock({ ctx }: { ctx: MatchCtx }) {
  const load = useReading(ctx);
  const reading =
    load.status === "success" && load.envelope.status === "ok" ? load.envelope.data : null;
  useUsefulMoment("analysis_opened", reading !== null);
  const fixtureId = Number(ctx.fixtureId);
  return (
    <div className="space-y-2">
      <ReadingView
        load={load}
        played={ctx.phase !== "scheduled" && ctx.phase !== "postponed"}
        teams={{
          home: ctx.match.home.name,
          away: ctx.match.away.name,
          homeLogo: ctx.match.home.logo_url,
          awayLogo: ctx.match.away.logo_url,
          spots: spotMapOfMatch(
            ctx.center.data?.standings.status === "ok" ? ctx.center.data.standings.data : [],
            ctx.center.data?.standings_tables,
          ),
        }}
        footer={
          reading ? (
            <HelpfulVote
              subject={reading.narrative ? "narrative" : "reading"}
              subjectId={reading.fixture_id}
            />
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
      <Loading className="space-y-2" data-testid="reading-lead" data-kind="loading">
        <SkeletonBlock className="h-4 w-3/4" />
        <SkeletonBlock className="h-4 w-2/3" />
        <SkeletonBlock className="h-4 w-1/2" />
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
          <NarrativeLabel narrative={narrative} />
        </p>
        <div data-testid="reading-narrative-lead" data-section={lead.key}>
          <Paragraph sentences={lead.sentences} />
        </div>
        <Note testId="reading-data-at">{writtenAt(narrative.data_at)}</Note>
      </div>
    );
  }
  const paragraphs = leadParagraphs(reading).filter(
    (p) => !compact || p.key === "summary" || p.key === "risks",
  );
  const when = reading.data_at ?? reading.forecast_at;
  return (
    <div className="space-y-2.5" data-testid="reading-lead" data-kind="facts">
      <p className="text-caption text-muted-foreground" data-testid="reading-label">
        {t("match.readingBlock.label")}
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
      {!compact && paragraphs.some((p) => p.key === "conclusion") ? (
        <Note testId="reading-caveat">{t("match.readingBlock.caveat")}</Note>
      ) : null}
      {when ? <Note testId="reading-data-at">{dataAt(when)}</Note> : null}
    </div>
  );
}

/**
 * «¿Por qué este pick?» (plan UX, B3; section 28; in plain words and in the order a reader asks, UX-510): the lines of the five layers,
 * written from the API's values with the reader's templates - nothing here is prose that came from the server, but for the validated
 * narrative (A11), which is shown as it was checked.
 *
 *   1 conclusion  what PrediGol gives it and what the bookmakers do, in one sentence
 *   2 market      why it has value: what its odds should be for PrediGol, what it paid when it was chosen and what it pays now
 *   3 context     the chronicle's sides and head-to-head, or the reading's facts, each with its reference
 *   4 risks       how often a selection like this fails, the model's doubt, the reading's risks and, only while the AI's
 *                 review is applied, the review's own
 *   5 how         the steps of «Cómo se decide» - the same as Transparencia - and whether it is a pick of the day
 */
import { getLocale, t } from "@/lib/i18n";
import { formatOdds, fmtPct, localizeServerText, toNumber } from "@/lib/i18n/format";
import { formatDateTime, formatTime } from "@/lib/time";
import type {
  PickExplanation,
  ReaderHighlightV11,
  ReaderTextV11,
} from "@/lib/api/v1/types_explanation";
import type { NarrativeSectionKey, NarrativeSentence } from "@/lib/api/v1/types_reading";
import { factText } from "@/product/reading/text";
import { isUnknown } from "@/product/reading/unknown";
import { failsInTen } from "@/product/match/intelligence";
import { pickHeading } from "@/product/shared/markets";
import { factSubject, leaning, type FactSubject } from "./factSubject";

export const LAYERS = ["conclusion", "market", "context", "risks", "how"] as const;
export type Layer = (typeof LAYERS)[number];

/** «Cómo se decide»: every pick of the day passes these, in this order - the same list Transparencia shows. */
export const HOW_STEPS = ["model", "value", "risk", "context", "one"] as const;

/** What heads it, as on its card: «Más/Menos goles» and «Más de 2,5 goles». */
export function headingOf(e: PickExplanation): ReturnType<typeof pickHeading> {
  return pickHeading({
    market_key: e.market_key,
    selection: e.selection,
    line: e.line,
    home: e.match.home.name,
    away: e.match.away.name,
  });
}

/** «Gana Nacional», «Más de 2,5 goles»: the selection in the reader's words. */
export function selectionOf(e: PickExplanation): string {
  return headingOf(e).choice;
}

/** Layer 1, one sentence: PrediGol's probability, against the market's when there is one. */
export function conclusionText(e: PickExplanation): string {
  const vars = { selection: selectionOf(e), p: fmtPct(e.market.p_model, 0) };
  return e.market.p_market === null
    ? t("picks.why.conclusion.alone", vars)
    : t("picks.why.conclusion.text", { ...vars, market: fmtPct(e.market.p_market, 0) });
}

/** The validated narrative's sentences of these sections, in the page's language; empty without a narrative. */
function told(e: PickExplanation, keys: readonly NarrativeSectionKey[]): NarrativeSentence[] {
  if (!e.narrative) return [];
  const sections = getLocale() === "es" ? e.narrative.es : e.narrative.en;
  return keys.flatMap((k) => sections.find((s) => s.key === k)?.sentences ?? []);
}

export function narrativeSentences(
  e: PickExplanation,
  keys: readonly NarrativeSectionKey[],
): string[] {
  return told(e, keys).map((s) => s.text);
}

/** The match's layer: the chronicle's two sides and head-to-head when there is one; otherwise the reading's facts. */
export function contextLines(e: PickExplanation): string[] {
  const narrative = narrativeSentences(e, ["home", "away", "h2h"]);
  if (narrative.length) return narrative;
  return e.context.flatMap((f) => {
    const text = factText(f);
    return text ? [text] : [];
  });
}

/**
 * Whether an AI wrote what the match's layer tells: a chronicle of level «basic», and the justification of a pick born from the reading of its
 * match (IA-635), are put together by the code from the data, and nothing says «Escrito con IA» of them.
 */
export function writtenByAi(e: PickExplanation): boolean {
  return !!e.narrative && e.narrative.level !== "basic";
}

/** Why that layer is empty, when it is: the reading is hidden, or PrediGol has not gathered the match's context yet. */
export function contextEmptyText(e: PickExplanation): string {
  if (!e.reading_shown) return t("picks.why.context.hidden");
  return e.reading_complete ? t("picks.why.context.none") : t("picks.why.context.notYet");
}

/**
 * Why it has value, after the two probabilities: the odds it should have for PrediGol (1 ÷ its probability, the glossary's «Cuota según
 * PrediGol») against what it paid when it was chosen, and the best odds now with whether they still pay more than that.
 */
export function marketLines(e: PickExplanation): string[] {
  const m = e.market;
  const p = toNumber(m.p_model);
  const out: string[] = [];
  if (p !== null && p > 0) {
    const vars = { worth: formatOdds(1 / p), odds: formatOdds(m.published_odds) };
    out.push(
      m.published_bookmaker
        ? t("picks.why.market.worthAt", { ...vars, bookmaker: m.published_bookmaker })
        : t("picks.why.market.worth", vars),
    );
  }
  if (e.started) return [...out, t("picks.why.market.started")];
  if (m.odds_now === null) return [...out, t("picks.why.market.noPriceNow")];
  const now = {
    odds: formatOdds(m.odds_now),
    verdict: t(m.value_now ? "picks.why.market.valueNow" : "picks.why.market.noValueNow"),
  };
  out.push(
    m.bookmaker_now
      ? t("picks.why.market.nowAt", { ...now, bookmaker: m.bookmaker_now })
      : t("picks.why.market.now", now),
  );
  return out;
}

/** The expected value at the odds it was chosen at, by the glossary's own sum: probability × odds − 1. */
export function chosenEv(e: PickExplanation): number | null {
  const p = toNumber(e.market.p_model);
  const odds = toNumber(e.market.published_odds);
  return p === null || odds === null ? null : p * odds - 1;
}

/** Layer 4: how often it fails, the model's doubt, the chronicle's risks or the reading's facts, and what is not known of the match. */
export function riskLines(e: PickExplanation): string[] {
  const out: string[] = [];
  const n = failsInTen(e.market.p_model);
  if (n !== null) out.push(t("picks.why.risks.fails", { n }));
  const low = toNumber(e.market.p_low);
  const high = toNumber(e.market.p_high);
  if (low !== null && high !== null && high > low) {
    out.push(t("picks.why.risks.interval", { low: fmtPct(low, 0), high: fmtPct(high, 0) }));
  }
  const all = told(e, ["risks"]);
  const risks = all.filter((s) => !isUnknown(s));
  const lines = risks.length
    ? risks.map((s) => s.text)
    : e.risks.flatMap((f) => {
        const text = factText(f);
        return text ? [text] : [];
      });
  return [...out, ...lines, ...all.filter(isUnknown).map((s) => s.text)];
}

/**
 * Layer 5's line about this pick: a pick of the day passed every step; one of the list passes the value rule now (or did when
 * it was taken); a candidate in evaluation does not pass the first step.
 */
export function howText(e: PickExplanation): string {
  if (e.user_status === "EVALUATION") return t("picks.why.how.evaluation");
  if (e.day) return t("picks.why.how.dayPick");
  if (e.started) return t("picks.why.how.taken");
  return e.market.value_now ? t("picks.why.how.listPick") : t("picks.why.how.noValue");
}

/** The line of a pick of the day: when it was chosen and what it paid (with its rank in the evaluation set's, in the preview). */
export function dayText(e: PickExplanation): string | null {
  const day = e.day;
  if (!day) return null;
  const vars = { rank: day.rank, time: formatTime(day.selected_at), odds: formatOdds(day.odds) };
  return day.user_status === "EVALUATION"
    ? t("picks.why.dayEvaluation", vars)
    : t("picks.why.day", vars);
}

function readerText(
  v: ReaderTextV11 | { missing_reason: string } | null | undefined,
): string | null {
  if (!v || !("text_es" in v)) return null;
  return localizeServerText(getLocale() === "es" ? v.text_es : v.text_en);
}

/**
 * The reason the server wrote for a reader (C-02 1.1, AP-K05), in the reader's language, or null while the field is absent
 * (the switch is off, an answer of 1.0.0) or says «sin_datos». It passes the same guard as every server text (AP-T02): when
 * it does not pass, the reader sees the conclusion PrediGol builds from the figures instead.
 */
export function serverReason(e: PickExplanation): string | null {
  return readerText(e.intelligence?.reader_reason);
}

/** The fact that explains the pick most, with its source and the hour it was read (C-02 1.1, AP-K06); null without one. */
export function serverHighlight(
  e: PickExplanation,
): { text: string; source: string; asOf: string } | null {
  const h = e.intelligence?.highlight;
  if (!h || !("text_es" in h)) return null;
  const text = readerText(h as ReaderHighlightV11);
  if (!text) return null;
  return { text, source: h.source.name, asOf: formatDateTime(h.as_of) };
}

export { factSubject, type FactSubject } from "./factSubject";

export interface CardReason {
  text: string;
  /** Whose fact it is when it names a side of a 1X2 pick; the card says so, so a rival's run is never read as the pick's. */
  subject: FactSubject;
}

/** The narrative's name for a reading fact's reference: `packet:streak.home` is `P:streak.home` there. */
function narrativeRef(ref: string): string | null {
  const [kind, ...rest] = ref.split(":");
  const path = rest.join(":");
  if (kind === "packet") return `P:${path || "packet"}`;
  return kind === "forecast" ? `P:forecast${path ? `.${path}` : ""}` : null;
}

/**
 * Level one of the explanation on a pick's card (plan «Picks», two levels): the first thing the reading says in the pick's
 * favour - never a fact that points the other way, nor a sentence of the chronicle that rests on one (it cites the fact's
 * reference) - preferring a fact about the team it backs, and what weighs against it: a fact of the reading that points
 * against this pick first (a run of the backed side without a win, a run of the rival without a loss), then the reading's own
 * risks, and only when it has none, how often a pick like this fails. Nothing is written here: every line is the reading's or
 * the model's. `empty` says why there is no reason in favour when there is none (the card never fills the gap with a generic
 * sentence).
 */
export function cardReasons(e: PickExplanation): {
  why: CardReason | null;
  against: CardReason | null;
  empty: string | null;
} {
  const facts = e.context.flatMap((f) => {
    const text = factText(f);
    if (!text) return [];
    const subject = factSubject(e, f);
    return [{ text, subject, lean: leaning(f.code, subject, f.params), ref: narrativeRef(f.ref) }];
  });
  const contraryRefs = facts.flatMap((f) => (f.lean === "against" && f.ref ? [f.ref] : []));
  const restsOnContrary = (refs: readonly string[]) =>
    refs.some((r) => contraryRefs.some((c) => r === c || r.startsWith(`${c}.`)));
  const safe = told(e, ["home", "away", "h2h"]).find(
    (s) => !isUnknown(s) && !restsOnContrary(s.refs),
  );
  let why: CardReason | null = safe ? { text: safe.text, subject: null } : null;
  if (!why) {
    const usable = facts.filter((f) => f.lean !== "against");
    const pick =
      usable.find((f) => f.lean === "for" && f.subject === "chosen") ??
      usable.find((f) => f.lean === "for") ??
      usable.find((f) => f.subject === "chosen") ??
      usable[0] ??
      null;
    why = pick ? { text: pick.text, subject: pick.subject } : null;
  }
  const bad = facts.find((f) => f.lean === "against");
  const contrary: CardReason | null = bad ? { text: bad.text, subject: bad.subject } : null;
  const narrativeRisk = told(e, ["risks"]).filter((s) => !isUnknown(s));
  let against: CardReason | null = contrary
    ? contrary
    : narrativeRisk.length
      ? { text: narrativeRisk[0]!.text, subject: null }
      : null;
  if (!against) {
    for (const f of e.risks) {
      const text = factText(f);
      if (text) {
        against = { text, subject: factSubject(e, f) };
        break;
      }
    }
  }
  if (!against) {
    const n = failsInTen(e.market.p_model);
    if (n !== null) against = { text: t("picks.why.risks.fails", { n }), subject: null };
  }
  const noneInFavour =
    !why && (facts.length > 0 || told(e, ["home", "away", "h2h"]).some((x) => !isUnknown(x)));
  return {
    why,
    against,
    empty: why ? null : noneInFavour ? t("picks.why.card.noneInFavour") : contextEmptyText(e),
  };
}

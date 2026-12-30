/**
 * A pick's whole justification as its match tells it (UX-431, láminas P22): the first sentence leads, the others in its favour follow in one
 * paragraph, and what can go wrong stands apart. Null without one - or with nothing beyond the card's own sentence -: the pick then looks as
 * it did. Each sentence passes the guard of every text the server writes (AP-T02).
 */
import { getLocale, t } from "@/lib/i18n";
import { readerLines } from "@/lib/i18n/format";
import { formatDateTime, formatTime, relativeDay } from "@/lib/time";
import type { Iso } from "@/lib/api/v1/types";
import type { PickArgument, PickWhy } from "@/lib/api/v1/types_product";

export interface FullWhy {
  lead: string;
  body: string[];
  against: string[];
  /** What it says goes against the pick is that nothing was found: no reason came against it, and a risk would name what it rests on. */
  clear: boolean;
  dataAt: Iso | null;
}

export function fullWhy(why: PickWhy | null | undefined): FullWhy | null {
  const full = why?.full;
  if (!full) return null;
  const lang = getLocale() === "en" ? "en" : "es";
  const told = (side: PickArgument["side"]) =>
    readerLines(full.sentences.filter((s) => s.side === side).map((s) => s[lang]));
  const [lead, ...body] = told("for");
  const against = told("against");
  if (!lead || body.length + against.length === 0) return null;
  const clear =
    why.against === false && full.sentences.every((s) => s.side === "for" || s.refs?.length === 0);
  return { lead, body, against, clear, dataAt: full.data_at ?? null };
}

/** When it was written: with data of which hour, before kick-off; that it stays as it was, after it. */
export function writtenText(why: FullWhy, started: boolean): string {
  if (started) return t("picks.why.full.after");
  if (!why.dataAt) return t("picks.why.full.beforePlain");
  return relativeDay(why.dataAt) === "today"
    ? t("picks.why.full.before", { time: formatTime(why.dataAt) })
    : t("picks.why.full.beforeDay", { date: formatDateTime(why.dataAt) });
}

import { intlTag } from "@/lib/i18n";
import { textsOf } from "@/lib/i18n/texts";
import { SYSTEM_TEXTS } from "./texts/system";
import { OPS_TEXTS } from "./texts/ops";

const { t, translateOr } = textsOf({ ...SYSTEM_TEXTS, ...OPS_TEXTS });

/** A type of task for display: its name in the reader's language (`admin.jobs`), or its code in words for one that has none yet. */
export function jobLabel(kind: string): string {
  return translateOr(`admin.jobs.${kind}`, kind.replace(/_/g, " "));
}

/** "pinnacle/closing/shin" -> "Pinnacle · closing · shin". */
export function baselineLabel(key: string): string {
  const [bm, kind, method] = key.split("/");
  const book =
    bm === "AVG"
      ? t("admin.labels.marketAverage")
      : bm === "MAX"
        ? t("admin.labels.bestPrice")
        : titleCase(bm ?? key);
  const when =
    kind === "pre_closing"
      ? t("admin.labels.preClosing")
      : kind === "closing"
        ? t("admin.labels.closing")
        : (kind ?? "");
  return `${book} · ${when}${method ? ` · ${devigLabel(method)}` : ""}`;
}

function titleCase(s: string): string {
  return s.length ? s[0]!.toUpperCase() + s.slice(1) : s;
}

/** How long before kick-off a price was read: "45 min antes", "36 h antes". */
export function beforeText(minutes: number): string {
  return minutes >= 120
    ? t("admin.labels.hoursBefore", { n: Math.round(minutes / 60) })
    : t("admin.labels.minutesBefore", { n: Math.round(minutes) });
}

/** What a match's short status says ("FT"): in words, for the pages of the console that show the record as it was read. */
export function matchStatus(short: string): string {
  return translateOr(`admin.labels.matchStatus.${short}`, short);
}

/** How the margin was taken out of a price, by its name. */
export function devigLabel(method: string): string {
  return translateOr(`admin.labels.devig.${method}`, method);
}

/** 2024 -> "2024/25", the way API-Football labels a season. */
export function seasonLabel(season: number | null | undefined): string {
  if (season === null || season === undefined) return "—";
  return `${season}/${String((season + 1) % 100).padStart(2, "0")}`;
}

const BOOK_LABEL: Record<string, string> = {
  pinnacle: "Pinnacle",
  bet365: "Bet365",
  AVG: "Market average",
  MAX: "Best price",
  betfair_exchange: "Betfair Exchange",
  betfair_sb: "Betfair Sportsbook",
  williamhill: "William Hill",
  bwin: "bwin",
  interwetten: "Interwetten",
  betvictor: "BetVictor",
  "1xbet": "1xBet",
};

/** A Football-Data bookmaker code, for display. */
export function bookLabel(code: string): string {
  if (code === "AVG") return t("admin.labels.marketAverage");
  if (code === "MAX") return t("admin.labels.bestPrice");
  return BOOK_LABEL[code] ?? code;
}

/**
 * A health reason in the reader's language: the backend's stable code with its values (a job name shown as its
 * label), falling back to the English detail when this page does not know the code.
 */
export function healthReason(c: {
  detail: string;
  code?: string | undefined;
  vars?: Record<string, string | number | null> | undefined;
}): string {
  if (!c.code) return c.detail;
  const vars: Record<string, string | number> = {};
  for (const [k, v] of Object.entries(c.vars ?? {})) {
    if (v === null || v === undefined) continue;
    vars[k] =
      k === "job"
        ? jobLabel(String(v))
        : k === "outcome"
          ? translateOr(`system.outcomes.${v}`, String(v).replaceAll("_", " "))
          : typeof v === "number"
            ? v.toLocaleString(intlTag())
            : v;
  }
  return translateOr(`system.health.${c.code}`, c.detail, vars);
}

const REJECTIONS: [RegExp, string][] = [
  [/^odds outside \[([\d.]+), ([\d.]+)\]$/, "oddsOutside"],
  [/^expected value below ([\d.]+)$/, "evBelow"],
  [/^probability edge below ([\d.]+)$/, "edgeBelow"],
];

/** Why the decision rule rejected a price, in the reader's language ("odds outside [1.50, 5.00]"). */
export function rejectionReason(why: string): string {
  for (const [re, key] of REJECTIONS) {
    const m = re.exec(why);
    if (m) return translateOr(`ops.picks.rejection.${key}`, why, { a: m[1] ?? "", b: m[2] ?? "" });
  }
  return why;
}

const EVENTS: [RegExp, string][] = [
  [/^selected by (.+)$/, "selected"],
  [/^the model version beat the market in its backtest$/, "beatMarket"],
  [/^(\w+) on .+$/, "settled"],
];

/** Why a pick changed of status («selected by value-v3», «win on regulation_90»), in the reader's language. */
export function pickEventText(why: string): string {
  for (const [re, key] of EVENTS) {
    const m = re.exec(why);
    if (!m) continue;
    const what = m[1] ?? "";
    return translateOr(`ops.picks.event.${key}`, why, {
      what: key === "settled" ? translateOr(`admin.status.result.${what}`, what) : what,
    });
  }
  return why;
}

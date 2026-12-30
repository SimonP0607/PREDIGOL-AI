/**
 * The help centre's questions (plan UX, A14; section 32): in ES and EN, grouped as the plan lists them - getting
 * started, account and access, membership and payments, matches, picks and parlays, my picks and settlement,
 * notifications and installing, privacy and data, responsible gambling. The words live in the catalogues (helpbook.faq.<id>.q / .a);
 * some answers lead on to the page that does what they describe. Two answer for the notices on the devices (plan UX,
 * B7) and are shown only while the owner made them available (FAQ_NEEDS_PUSH): never a question about something a
 * reader cannot use.
 */
import { t } from "./helpText";
import { fold } from "@/lib/glossary";
import { NO_REACH, reachPhrase, type Reach } from "./reach";

export const FAQ_GROUPS = [
  {
    id: "start",
    items: [
      "what_is",
      "no_pick",
      "forecast_pick",
      "no_forecast",
      "who_forecasts",
      "guarantee",
      "track",
      "pool",
      "challenge",
    ],
  },
  {
    id: "account",
    items: [
      "cant_sign_in",
      "no_mail",
      "create_account",
      "change_password",
      "change_email",
      "alias",
      "two_steps",
      "devices",
      "language_zone",
    ],
  },
  {
    id: "membership",
    items: ["price", "how_pay", "paid", "renew", "cancel", "membership_ends", "trial"],
  },
  {
    id: "matches",
    items: ["when_lineups", "tv", "follow_team", "which_leagues", "which_houses", "my_houses"],
  },
  { id: "picks", items: ["what_pick", "when_picks", "save_pick", "own_selection", "parlay"] },
  { id: "settlement", items: ["when_settled", "void_half", "units", "excel"] },
  { id: "notices", items: ["emails", "push", "goals", "push_iphone", "telegram", "install"] },
  { id: "privacy", items: ["my_data", "delete_account", "legal_texts", "report_context"] },
  { id: "responsible", items: ["should_bet", "get_help", "football_only"] },
] as const;

export type FaqGroup = (typeof FAQ_GROUPS)[number]["id"];
export type FaqId = (typeof FAQ_GROUPS)[number]["items"][number];

export const FAQ_IDS: readonly FaqId[] = FAQ_GROUPS.flatMap((g) => [...g.items]);

/** Where an answer leads on: the page that does what it describes (a label key of support.help.go). */
export const FAQ_LINKS: Partial<Record<FaqId, { to: string; label: string }>> = {
  what_is: { to: "/help/how-it-works", label: "how" },
  no_pick: { to: "/picks", label: "picks" },
  guarantee: { to: "/transparency", label: "transparency" },
  who_forecasts: { to: "/transparency", label: "transparency" },
  track: { to: "/transparency", label: "transparency" },
  pool: { to: "/polla/reglas", label: "poolRules" },
  what_pick: { to: "/help/how-it-works#card-picks", label: "how" },
  when_picks: { to: "/picks", label: "picks" },
  which_houses: { to: "/profile/houses", label: "houses" },
  my_houses: { to: "/profile/houses", label: "houses" },
  tv: { to: "/donde-verlo", label: "tv" },
  follow_team: { to: "/profile/football", label: "teams" },
  excel: { to: "/my-picks", label: "myPicks" },
  save_pick: { to: "/my-picks", label: "myPicks" },
  which_leagues: { to: "/competitions", label: "leagues" },
  challenge: { to: "/reto", label: "challenge" },
  change_password: { to: "/profile#security", label: "profile" },
  alias: { to: "/profile#security", label: "profile" },
  legal_texts: { to: "/legal/terms", label: "legal" },
  devices: { to: "/profile#security", label: "profile" },
  price: { to: "/profile#membership", label: "membership" },
  how_pay: { to: "/profile#membership", label: "membership" },
  paid: { to: "/profile#membership", label: "membership" },
  cancel: { to: "/profile#membership", label: "membership" },
  two_steps: { to: "/profile#security", label: "profile" },
  language_zone: { to: "/profile#region", label: "region" },
  renew: { to: "/profile#membership", label: "membership" },
  membership_ends: { to: "/profile#membership", label: "membership" },
  trial: { to: "/profile#membership", label: "membership" },
  void_half: { to: "/help/glossary#term-halfWon", label: "glossary" },
  when_settled: { to: "/my-picks", label: "myPicks" },
  emails: { to: "/profile#notifications", label: "notifications" },
  push: { to: "/profile#notifications", label: "notifications" },
  goals: { to: "/profile#notifications", label: "notifications" },
  push_iphone: { to: "/profile#notifications", label: "notifications" },
  telegram: { to: "/profile#notifications", label: "telegram" },
  my_data: { to: "/profile#privacy", label: "privacy" },
  delete_account: { to: "/profile#privacy", label: "privacy" },
  should_bet: { to: "/legal/responsible-gaming", label: "responsible" },
  get_help: { to: "/legal/responsible-gaming", label: "responsible" },
  football_only: { to: "/profile#wellbeing", label: "football" },
};

/** The questions about the notices on the devices: shown only while notices are available (GET /me/push). */
export const FAQ_NEEDS_PUSH: ReadonlySet<FaqId> = new Set<FaqId>(["push", "goals", "push_iphone"]);
/** The one about PrediGol's bot in Telegram: shown only while there is a bot. */
export const FAQ_NEEDS_TELEGRAM: ReadonlySet<FaqId> = new Set<FaqId>(["telegram"]);

/** The questions a page shows, with what there is now. */
export function faqAvailable({ push, telegram }: { push: boolean; telegram: boolean }): FaqId[] {
  return FAQ_IDS.filter(
    (id) => (push || !FAQ_NEEDS_PUSH.has(id)) && (telegram || !FAQ_NEEDS_TELEGRAM.has(id)),
  );
}

export function faqQuestion(id: FaqId): string {
  return t(`helpbook.faq.${id}.q`);
}

/**
 * The answer. The ones that send the reader to write to us (`{reach}`) name only the channels that are published
 * (AP-H01): without them, or while the contact has not arrived, «escríbenos desde Ayuda».
 */
export function faqAnswer(id: FaqId, reach: Reach = NO_REACH): string {
  return t(`helpbook.faq.${id}.a`, { reach: reachPhrase(reach) });
}

/** The words of a text, without accents or case. */
const wordsOf = (text: string): string[] =>
  fold(text)
    .split(/[^a-z0-9ñ]+/)
    .filter(Boolean);

/** Whether a question answers a search: each word typed begins a word of its question or its answer («pago» is not in «apago»). */
export function faqMatches(id: FaqId, query: string, reach: Reach = NO_REACH): boolean {
  const typed = wordsOf(query);
  if (typed.length === 0) return query.trim().length === 0;
  const words = wordsOf(`${faqQuestion(id)} ${faqAnswer(id, reach)}`);
  return typed.every((w) => words.some((x) => x.startsWith(w)));
}

/** The anchor of a question: /help#faq-renew opens it. */
export function faqAnchor(id: FaqId): string {
  return `faq-${id}`;
}

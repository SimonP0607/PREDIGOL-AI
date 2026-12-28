/**
 * The help as PrediGol's bot in Telegram reads it (UX-537): the same questions, terms and cards, in the same order and with the same words, and what the
 * assistant of the page understands (its synonyms, its steps, what it never answers), written in one file the server keeps beside the bot
 * (backend/src/fbi/customer/help.json). The bot runs where the web is not, so it keeps a copy; botHelp.test.ts holds the two equal and, with
 * WRITE_BOT_HELP=1, writes it again after a text of the help changes:
 *
 *   WRITE_BOT_HELP=1 bun test src/product/help/botHelp.test.ts
 */
import type glossaryEs from "@/locales/es/glossary.json";
import type supportEs from "@/locales/es/support.json";
import { GLOSSARY_PATH, TERM_KEYS, termAnchor } from "@/lib/glossary";
import { FLOWS, MENU_WORDS, SMALLTALK, SUGGESTED, TOPICS, type Next } from "./assistantFlows";
import { FAQ_GROUPS, FAQ_LINKS, faqAnchor } from "./faq";
import { BLOCKED, STOP, SYNONYMS } from "./helpSearch";
import { cardAnchor, HOW_CARD_IDS, HOW_PATH } from "./howItWorks";

/** The catalogues of a language; the test hands them, because no module of the browser may bring the English ones (languages.test.tsx). */
export interface HelpWords {
  support: typeof supportEs;
  glossary: typeof glossaryEs;
}

/** One text of the help: its title, what it says and the page that holds it (or the one that does what it describes, with the words of its button). */
interface BotAnswer {
  id: string;
  title: string;
  text: string;
  page: string;
  open?: string;
}

/** Where a button of a step leads, in one word: «faq:renew», «step:locked», «person». */
function leadsTo(next: Next): string {
  if ("faq" in next) return `faq:${next.faq}`;
  if ("step" in next) return `step:${next.step}`;
  return "topic" in next ? `topic:${next.topic}` : "person";
}

function helpFor({ support, glossary }: HelpWords) {
  const faq = support.faq as Record<string, { q: string; a: string }>;
  const go = support.help.go as Record<string, string>;
  const terms = glossary.terms as Record<string, { name: string; short: string }>;
  const cards = support.howItWorks.cards as Record<string, { title: string; what: string }>;
  const topics = support.assistant.topics as Record<string, string>;
  const intros = support.assistant.topicIntro as Record<string, string>;
  const steps = support.assistant.flows as Record<string, Record<string, Record<string, string>>>;
  const answers: BotAnswer[] = FAQ_GROUPS.flatMap((group) =>
    group.items.map((id) => {
      const link = FAQ_LINKS[id];
      return {
        id: `faq:${id}`,
        title: faq[id]!.q,
        text: faq[id]!.a,
        page: link ? link.to : `/help#${faqAnchor(id)}`,
        ...(link ? { open: go[link.label]! } : {}),
      };
    }),
  );
  return {
    answers: [
      ...answers,
      ...TERM_KEYS.map((key) => ({
        id: `term:${key}`,
        title: terms[key]!.name,
        text: terms[key]!.short,
        page: `${GLOSSARY_PATH}#${termAnchor(key)}`,
      })),
      ...HOW_CARD_IDS.map((id) => ({
        id: `how:${id}`,
        title: cards[id]!.title,
        text: cards[id]!.what,
        page: `${HOW_PATH}#${cardAnchor(id)}`,
      })),
    ],
    topics: TOPICS.map((topic) => ({
      id: topic.id,
      label: topics[topic.id]!,
      intro: intros[topic.id]!,
      answers: topic.faq.map((id) => `faq:${id}`),
    })),
    flows: Object.fromEntries(
      FLOWS.map((flow) => [
        flow.id,
        Object.fromEntries(
          Object.entries(flow.steps).map(([step, { options }]) => [
            step,
            {
              ask: steps[flow.id]![step]!["ask"]!,
              options: options.map((o) => [steps[flow.id]![step]![o.id]!, leadsTo(o.next)]),
            },
          ]),
        ),
      ]),
    ),
    talk: support.assistant.talk,
    blocked: support.assistant.blocked,
  };
}

export function botHelp(words: Record<"es" | "en", HelpWords>) {
  return {
    es: helpFor(words.es),
    en: helpFor(words.en),
    understands: {
      stop: [...STOP],
      synonyms: SYNONYMS,
      blocked: BLOCKED.map((r) => r.source),
      menu: MENU_WORDS.source,
      talk: SMALLTALK,
      flows: Object.fromEntries(FLOWS.map((f) => [f.id, f.triggers.map((r) => r.source)])),
      suggested: SUGGESTED.map((id) => `faq:${id}`),
    },
  };
}

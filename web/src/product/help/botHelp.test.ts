/** The bot's copy of the help (UX-537) says what the help says: the same answers, topics and words, in both languages. */
import { describe, expect, test } from "bun:test";
import { existsSync, readFileSync, writeFileSync } from "node:fs";
import { join } from "node:path";
import { setLocale } from "@/lib/i18n";
import glossaryEn from "@/locales/en/glossary.json";
import helpbookEn from "@/locales/en/helpbook.json";
import supportEn from "@/locales/en/support.json";
import glossaryEs from "@/locales/es/glossary.json";
import helpbookEs from "@/locales/es/helpbook.json";
import supportEs from "@/locales/es/support.json";
import { ASKED } from "./asked.fixture";
import { botHelp } from "./botHelp";
import { FAQ_IDS } from "./faq";
import { answerTo } from "./HelpAssistant";

const HELP = botHelp({
  es: { helpbook: helpbookEs, support: supportEs, glossary: glossaryEs },
  en: { helpbook: helpbookEn, support: supportEn, glossary: glossaryEn },
});
const BACKEND = join(import.meta.dir, "../../../../backend");
const COPY = join(BACKEND, "src/fbi/customer/help.json");
const CASES = join(BACKEND, "tests/fixtures/help_cases.json");

describe("the help in Telegram", () => {
  test("the server's copy is the help's own words", () => {
    if (!existsSync(join(COPY, ".."))) return; // the web without its backend beside it
    const now = `${JSON.stringify(HELP, null, 1)}\n`;
    if (process.env["WRITE_BOT_HELP"]) writeFileSync(COPY, now);
    expect(
      readFileSync(COPY, "utf8"),
      "a text of the help changed: WRITE_BOT_HELP=1 bun test src/product/help/botHelp.test.ts",
    ).toBe(now);
  });

  test("the bot understands what the page's assistant understands", () => {
    if (!existsSync(join(CASES, ".."))) return;
    const cases = (["es", "en"] as const).flatMap((locale) => {
      setLocale(locale);
      return ASKED[locale].map(([asked]) => {
        const bot = answerTo(asked, FAQ_IDS)[1]!;
        if (bot.who !== "bot") throw new Error(asked);
        return {
          locale,
          asked,
          kind: bot.kind,
          ...(bot.kind === "flow" ? { flow: bot.flow } : {}),
          ...(bot.kind === "found"
            ? {
                answers: bot.answers.map(
                  (a) => `${a.source === "glossary" ? "term" : a.source}:${a.id}`,
                ),
              }
            : {}),
        };
      });
    });
    setLocale("es");
    const now = `[\n${cases.map((c) => JSON.stringify(c)).join(",\n")}\n]\n`;
    if (process.env["WRITE_BOT_HELP"]) writeFileSync(CASES, now);
    expect(readFileSync(CASES, "utf8")).toBe(now);
  });

  test("every question is there, each topic opens questions that are, and both languages have the same", () => {
    const { es, en } = HELP;
    const ids = es.answers.map((a) => a.id);
    expect(new Set(ids).size).toBe(ids.length);
    expect(FAQ_IDS.filter((id) => !ids.includes(`faq:${id}`))).toEqual([]);
    expect(en.answers.map((a) => a.id)).toEqual(ids);
    for (const topic of es.topics) {
      expect(topic.answers.filter((id) => !ids.includes(id))).toEqual([]);
      expect(topic.label.length).toBeGreaterThan(3);
    }
    for (const answer of [...es.answers, ...en.answers]) {
      expect(answer.title.length, answer.id).toBeGreaterThan(1);
      expect(answer.text.length, answer.id).toBeGreaterThan(10);
      expect(answer.page, answer.id).toMatch(/^\/[a-z]/);
    }
  });
});

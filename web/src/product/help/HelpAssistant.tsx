/**
 * The assistant of the help centre (plan maestro UX/UI 2026, decision 5; sheet H02; UX-149): a conversation by steps. The
 * reader writes what they want to know and the assistant answers with, at most, the three answers of the help that say it -
 * each with where it comes from and the way to it - then asks whether that solved it. «Sigo igual» offers a person: the
 * message goes with what was already said, so nothing is written twice (WCAG 3.3.7), or WhatsApp when the owner gave it.
 *
 * Nothing is generated: `helpSearch.ts` searches the help's own texts in the browser; the conversation lives in this view
 * only (nothing is stored or sent until the reader sends it to a person). Shown only while FBI_HELP_ASSISTANT is on.
 */
import { useEffect, useRef, useState, type FormEvent } from "react";
import { Link } from "@tanstack/react-router";
import {
  ChevronRight,
  MessageCircle,
  MessagesSquare,
  Phone,
  SendHorizontal,
  Sparkles,
} from "lucide-react";
import { buttonVariants } from "@/components/ui/button";
import { Sheet, SheetContent, SheetDescription, SheetTitle } from "@/components/ui/sheet";
import { t } from "./helpText";
import { track } from "@/lib/track";
import { cn } from "@/lib/utils";
import { useMediaQuery } from "@/lib/useMediaQuery";
import { useReportProblem } from "@/product/support/report";
import { WhatsappLink } from "@/product/support/WhatsappLink";
import { answerAt, answerOf, ask, unansweredTerms, type AssistantAnswer } from "./helpSearch";
import { faqQuestion, type FaqId } from "./faq";
import { NO_REACH, type Reach } from "./reach";
import { AppLink } from "./AppLink";
import { useFaqLink } from "./useFaqLink";
import {
  PERSON_TOPIC,
  SUGGESTED,
  TOPICS,
  flowById,
  flowOf,
  intentOf,
  smalltalkOf,
  wantsMenu,
  type FlowId,
  type Intent,
  type Next,
  type Smalltalk,
  type TopicId,
} from "./assistantFlows";

export type Turn =
  | { who: "me"; text: string }
  | { who: "bot"; kind: "found"; answers: AssistantAnswer[]; asked: string }
  | { who: "bot"; kind: "none"; asked: string; suggest: FaqId[] }
  | { who: "bot"; kind: "blocked"; asked: string }
  | { who: "bot"; kind: "solved" }
  | { who: "bot"; kind: "person" }
  | { who: "bot"; kind: "crisis" }
  | { who: "bot"; kind: Smalltalk }
  | { who: "bot"; kind: "menu" }
  | { who: "bot"; kind: "topic"; topic: TopicId; questions: FaqId[] }
  | { who: "bot"; kind: "flow"; flow: FlowId; step: string };

/** What is said back to small talk. */
const TALKS: ReadonlySet<string> = new Set<Smalltalk>(["greeting", "thanks", "bye", "wish", "who"]);

/** The three questions offered when nothing was found: the most asked ones that this page shows. */
function suggestionsFor(faqShown: readonly FaqId[]): FaqId[] {
  const shown = SUGGESTED.filter((id) => faqShown.includes(id));
  return shown.length > 0 ? [...shown] : faqShown.slice(0, 3);
}

/** What the assistant says to a button: the next turn (pure), as a flow, a question of the help or a person. */
export function follow(
  next: Next,
  faqShown: readonly FaqId[],
  reach: Reach = NO_REACH,
  flow?: FlowId,
): Turn | null {
  if ("person" in next) return { who: "bot", kind: "person" };
  if ("step" in next && flow) return { who: "bot", kind: "flow", flow, step: next.step };
  if ("topic" in next) {
    const topic = TOPICS.find((x) => x.id === next.topic);
    if (!topic) return null;
    return {
      who: "bot",
      kind: "topic",
      topic: topic.id,
      questions: topic.faq.filter((id) => faqShown.includes(id)),
    };
  }
  if ("faq" in next) {
    const answer = answerOf("faq", next.faq, faqShown, reach);
    if (!answer) return null;
    return { who: "bot", kind: "found", answers: [answer], asked: "" };
  }
  return null;
}

/** The answers of what a question is about, or a person; null when the page does not show any of them. */
function byIntent(
  intent: Intent | null,
  asked: string,
  faqShown: readonly FaqId[],
  reach: Reach,
): Turn | null {
  if (!intent) return null;
  if ("person" in intent.next) return { who: "bot", kind: "person" };
  if ("crisis" in intent.next) return { who: "bot", kind: "crisis" };
  const answers = intent.next.answers
    .map((id) => answerAt(id, faqShown, reach))
    .filter((a) => a !== null);
  return answers.length > 0 ? { who: "bot", kind: "found", answers, asked } : null;
}

/** The next turns after the reader writes `text` (pure): what they said, and the help's answer to it. */
export function answerTo(
  text: string,
  faqShown: readonly FaqId[],
  reach: Reach = NO_REACH,
): Turn[] {
  const q = text.trim();
  if (!q) return [];
  const me: Turn = { who: "me", text: q };
  const talk = smalltalkOf(q);
  if (talk) return [me, { who: "bot", kind: talk }];
  if (wantsMenu(q)) return [me, { who: "bot", kind: "menu" }];
  const harm = intentOf(q, true);
  const result = ask(q, faqShown, reach);
  // somebody the game is hurting is answered before anything else, and then a bet request is declined
  if (harm || result.kind !== "blocked") {
    const about = byIntent(harm ?? intentOf(q), q, faqShown, reach);
    if (about) return [me, about];
    const flow = flowOf(q);
    if (flow) return [me, { who: "bot", kind: "flow", flow: flow.id, step: "start" }];
  }
  if (result.kind === "found")
    return [me, { who: "bot", kind: "found", answers: result.answers, asked: q }];
  if (result.kind === "blocked") return [me, { who: "bot", kind: "blocked", asked: q }];
  return [me, { who: "bot", kind: "none", asked: q, suggest: suggestionsFor(faqShown) }];
}

/** The words to count for the owner (AP-H02) when the assistant had no answer for what the reader wrote; none when it had one. */
export function unansweredWords(turns: readonly Turn[], text: string): string[] {
  return turns.some((x) => x.who === "bot" && x.kind === "none") ? unansweredTerms(text) : [];
}

/** What the reader wrote in this conversation, for the message to a person. */
export function transcript(turns: readonly Turn[]): string {
  return turns
    .filter((x): x is Extract<Turn, { who: "me" }> => x.who === "me")
    .map((x) => x.text)
    .join("\n")
    .slice(0, 1000);
}

const BOT =
  "max-w-[92%] rounded-feature rounded-tl-md bg-elevated px-4 py-3 text-sm leading-relaxed";
const ME =
  "ml-auto max-w-[85%] rounded-feature rounded-tr-md bg-primary-soft px-4 py-3 text-sm leading-relaxed text-foreground";
const QUICK =
  "tap-y relative inline-flex min-h-9 items-center rounded-full border border-border bg-card px-3.5 text-[0.8125rem] font-semibold hover:bg-elevated focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-primary";

/** A row of buttons the reader taps instead of typing (AP-H02): topics, questions, the options of a step. */
function Choices({
  label,
  items,
  testId,
  onPick,
}: {
  label: string;
  items: readonly { id: string; text: string }[];
  testId: string;
  onPick: (id: string, text: string) => void;
}) {
  return (
    <div role="group" aria-label={label} className="mt-3 flex flex-wrap gap-2" data-testid={testId}>
      {items.map((item) => (
        <button
          key={item.id}
          type="button"
          className={QUICK}
          data-choice={item.id}
          onClick={() => onPick(item.id, item.text)}
        >
          {item.text}
        </button>
      ))}
    </div>
  );
}

/**
 * An answer and what to do with it: a question of the help leads to the page that does what it says, and a term or a card to the page
 * that has it. Whoever goes leaves the conversation, which used to stay on top of where they had gone.
 */
function AnswerCard({ a, onLeave }: { a: AssistantAnswer; onLeave: (() => void) | undefined }) {
  const page = useFaqLink(a.id as FaqId);
  const from = `${t("helpbook.assistant.fromHelp")} ${a.origin}`;
  const go =
    a.source === "faq"
      ? page && { to: page.to, says: t(`support.help.go.${page.label}`) }
      : { to: `${a.to}#${a.hash}`, says: from };
  return (
    <li
      className="rounded-control border border-border bg-background-deep/50 px-3.5 py-3"
      data-testid="assistant-answer"
      data-source={a.source}
    >
      <p className="text-sm font-semibold">{a.title}</p>
      <p className="mt-1 text-sm leading-relaxed text-foreground-soft">{a.text}</p>
      {go ? (
        <AppLink
          to={go.to}
          onClick={onLeave}
          testId="assistant-go"
          className="tap-y relative mt-2 flex items-center justify-between gap-2 border-t border-border pt-2 text-[0.8125rem] font-semibold text-primary underline-offset-4 hover:underline"
        >
          <span>{go.says}</span>
          <ChevronRight aria-hidden className="h-3.5 w-3.5 shrink-0" />
        </AppLink>
      ) : null}
      {a.source === "faq" ? (
        <p className="mt-1.5 text-caption text-subtle-foreground">{from}</p>
      ) : null}
    </li>
  );
}

export function Assistant({
  faqShown,
  whatsapp = null,
  reach = NO_REACH,
  onLeave,
}: {
  faqShown: readonly FaqId[];
  /** Called when the reader goes to a page from the conversation. */
  onLeave?: () => void;
  /** The channels that are published: an answer names only these (AP-H01). */
  reach?: Reach;
  /** The owner's WhatsApp, only when it is published. */
  whatsapp?: string | null;
}) {
  const report = useReportProblem();
  const [text, setText] = useState("");
  const [turns, setTurns] = useState<Turn[]>([]);
  // what was just asked goes to the top and its answer is read from its first line: a long one used to be left at its end
  const asked = useRef<HTMLParagraphElement>(null);
  useEffect(() => {
    if (turns.length > 0) asked.current?.scrollIntoView?.({ block: "start" });
  }, [turns.length]);

  function submit(e: FormEvent) {
    e.preventDefault();
    const next = answerTo(text, faqShown, reach);
    if (!next.length) return;
    // AP-H02: what the help had no answer for is counted by word, for the owner to add answers (never the question itself).
    for (const term of unansweredWords(next, text)) track("help_unanswered", { term });
    setTurns((all) => [...all, ...next]);
    setText("");
  }

  /** A button: what the reader chose is said as their turn, and the assistant follows. */
  function say(text: string, reply: Turn | null) {
    if (!reply) return;
    setTurns((all) => [...all, { who: "me", text }, reply]);
  }
  const topicItems = [
    ...TOPICS.map((x) => ({ id: x.id as string, text: t(`helpbook.assistant.topics.${x.id}`) })),
    { id: PERSON_TOPIC, text: t("helpbook.assistant.topics.person") },
  ];
  function pickTopic(id: string, text: string) {
    if (id === PERSON_TOPIC) return say(text, { who: "bot", kind: "person" });
    say(text, follow({ topic: id as TopicId }, faqShown, reach));
  }
  function pickQuestion(id: string, text: string) {
    say(text, follow({ faq: id as FaqId }, faqShown, reach));
  }

  const last = turns[turns.length - 1];
  const lastAsked = turns.map((x) => x.who).lastIndexOf("me");
  const lastBot = last && last.who === "bot" ? last : null;
  const said = transcript(turns);

  const personOffer = (
    <div className="flex flex-col gap-2">
      {report.available ? (
        <button
          type="button"
          onClick={() => report.open({ text: said })}
          data-testid="assistant-person"
          className={buttonVariants({ variant: "primary" })}
        >
          <MessagesSquare aria-hidden />
          {t("helpbook.assistant.sendPerson")}
        </button>
      ) : null}
      {whatsapp ? (
        <WhatsappLink
          digits={whatsapp}
          text={`${t("support.help.contact.whatsappText")} ${said}`.slice(0, 900)}
          className={buttonVariants({ variant: "secondary" })}
          testId="assistant-whatsapp"
        >
          <MessageCircle aria-hidden className="h-4 w-4" />
          {t("helpbook.assistant.whatsapp")}
        </WhatsappLink>
      ) : null}
      {!report.available && !whatsapp ? (
        <p className="text-[0.8125rem] text-muted-foreground">
          {t("support.help.contact.nothing")}
        </p>
      ) : null}
    </div>
  );

  return (
    <section
      aria-labelledby="help-assistant"
      className="flex min-h-0 flex-1 flex-col"
      data-testid="help-assistant"
    >
      <h2 id="help-assistant" className="sr-only">
        {t("helpbook.assistant.title")}
      </h2>
      <div
        className="flex min-h-0 flex-1 flex-col gap-3 overflow-y-auto overscroll-contain pb-3"
        role="log"
        aria-live="polite"
        aria-relevant="additions"
        data-testid="assistant-result"
        data-kind={lastBot ? lastBot.kind : "empty"}
      >
        <p className="rounded-feature border border-border bg-card px-4 py-3 text-[0.8125rem] leading-relaxed text-muted-foreground">
          {t("helpbook.assistant.scope")}
        </p>
        {turns.length === 0 ? (
          <div className={BOT} data-testid="assistant-intro">
            <p>{t("helpbook.assistant.hello")}</p>
            <Choices
              label={t("helpbook.assistant.topicsLabel")}
              items={topicItems}
              testId="assistant-topics"
              onPick={pickTopic}
            />
          </div>
        ) : null}
        {turns.map((turn, i) =>
          turn.who === "me" ? (
            <p
              key={i}
              ref={i === lastAsked ? asked : undefined}
              className={ME}
              data-testid="assistant-me"
            >
              {turn.text}
            </p>
          ) : (
            <div key={i} className={BOT} data-testid="assistant-bot" data-kind={turn.kind}>
              {turn.kind === "found" ? (
                <>
                  <p>{t("helpbook.assistant.foundIntro", { count: turn.answers.length })}</p>
                  <ul className="mt-2 space-y-2">
                    {turn.answers.map((a) => (
                      <AnswerCard key={`${a.source}-${a.id}`} a={a} onLeave={onLeave} />
                    ))}
                  </ul>
                </>
              ) : turn.kind === "blocked" ? (
                <>
                  <p>{t("helpbook.assistant.blocked")}</p>
                  <p className="mt-2 flex flex-wrap gap-x-4 gap-y-1">
                    <Link to="/picks" className="font-semibold text-primary hover:underline">
                      {t("helpbook.assistant.toPicks")}
                    </Link>
                    <Link
                      to="/legal/$doc"
                      params={{ doc: "responsible-gaming" }}
                      className="font-semibold text-primary hover:underline"
                    >
                      {t("helpbook.assistant.toResponsible")}
                    </Link>
                  </p>
                </>
              ) : turn.kind === "crisis" ? (
                <>
                  <p>{t("helpbook.assistant.crisis")}</p>
                  <p className="mt-3 flex flex-col gap-2" data-testid="assistant-call">
                    <a href="tel:106" className={buttonVariants({ variant: "primary" })}>
                      <Phone aria-hidden className="h-4 w-4" />
                      {t("helpbook.assistant.call106")}
                    </a>
                    <a href="tel:123" className={buttonVariants({ variant: "secondary" })}>
                      <Phone aria-hidden className="h-4 w-4" />
                      {t("helpbook.assistant.call123")}
                    </a>
                  </p>
                </>
              ) : turn.kind === "none" ? (
                <>
                  <p>{t("helpbook.assistant.none", { q: turn.asked })}</p>
                  {i === turns.length - 1 ? (
                    <>
                      <p className="mt-2">{t("helpbook.assistant.suggest")}</p>
                      <Choices
                        label={t("helpbook.assistant.suggest")}
                        items={turn.suggest.map((id) => ({ id, text: faqQuestion(id) }))}
                        testId="assistant-suggest"
                        onPick={pickQuestion}
                      />
                      <div className="mt-3">{personOffer}</div>
                    </>
                  ) : null}
                </>
              ) : TALKS.has(turn.kind) ? (
                <>
                  <p>{t(`helpbook.assistant.talk.${turn.kind}`)}</p>
                  {turn.kind === "who" && i === turns.length - 1 ? (
                    <div className="mt-3">{personOffer}</div>
                  ) : null}
                  {(turn.kind === "greeting" || turn.kind === "wish") && i === turns.length - 1 ? (
                    <Choices
                      label={t("helpbook.assistant.topicsLabel")}
                      items={topicItems}
                      testId="assistant-topics"
                      onPick={pickTopic}
                    />
                  ) : null}
                </>
              ) : turn.kind === "menu" ? (
                <>
                  <p>{t("helpbook.assistant.menu")}</p>
                  {i === turns.length - 1 ? (
                    <Choices
                      label={t("helpbook.assistant.topicsLabel")}
                      items={topicItems}
                      testId="assistant-topics"
                      onPick={pickTopic}
                    />
                  ) : null}
                </>
              ) : turn.kind === "topic" ? (
                <>
                  <p>{t(`helpbook.assistant.topicIntro.${turn.topic}`)}</p>
                  {i === turns.length - 1 ? (
                    <Choices
                      label={t(`helpbook.assistant.topics.${turn.topic}`)}
                      items={turn.questions.map((id) => ({ id, text: faqQuestion(id) }))}
                      testId="assistant-questions"
                      onPick={pickQuestion}
                    />
                  ) : null}
                </>
              ) : turn.kind === "flow" ? (
                <>
                  <p>{t(`helpbook.assistant.flows.${turn.flow}.${turn.step}.ask`)}</p>
                  {i === turns.length - 1 ? (
                    <Choices
                      label={t(`helpbook.assistant.flows.${turn.flow}.${turn.step}.ask`)}
                      items={flowById(turn.flow).steps[turn.step]!.options.map((o) => ({
                        id: o.id,
                        text: t(`helpbook.assistant.flows.${turn.flow}.${turn.step}.${o.id}`),
                      }))}
                      testId="assistant-flow"
                      onPick={(id, text) => {
                        const option = flowById(turn.flow).steps[turn.step]!.options.find(
                          (o) => o.id === id,
                        );
                        if (option) say(text, follow(option.next, faqShown, reach, turn.flow));
                      }}
                    />
                  ) : null}
                </>
              ) : turn.kind === "solved" ? (
                <p>{t("helpbook.assistant.solvedReply")}</p>
              ) : (
                <>
                  <p>{t("helpbook.assistant.personReply")}</p>
                  <div className="mt-3">{personOffer}</div>
                </>
              )}
            </div>
          ),
        )}
        {lastBot && lastBot.kind === "found" ? (
          <div className="flex flex-wrap gap-2" data-testid="assistant-quick">
            <button
              type="button"
              className={QUICK}
              onClick={() =>
                setTurns((all) => [
                  ...all,
                  { who: "me", text: t("helpbook.assistant.solved") },
                  { who: "bot", kind: "solved" },
                ])
              }
            >
              {t("helpbook.assistant.solved")}
            </button>
            <button
              type="button"
              className={QUICK}
              data-testid="assistant-still"
              onClick={() =>
                setTurns((all) => [
                  ...all,
                  { who: "me", text: t("helpbook.assistant.stillSame") },
                  { who: "bot", kind: "person" },
                ])
              }
            >
              {t("helpbook.assistant.stillSame")}
            </button>
          </div>
        ) : null}
      </div>
      <form onSubmit={submit} className="border-t border-border pt-3">
        <div className="flex items-center gap-2">
          <label className="min-w-0 flex-1">
            <span className="sr-only">{t("helpbook.assistant.label")}</span>
            <input
              type="text"
              value={text}
              maxLength={200}
              onChange={(e) => setText(e.target.value)}
              placeholder={t("helpbook.assistant.write")}
              data-testid="assistant-input"
              autoComplete="off"
              className="h-12 w-full rounded-full border border-border bg-background-deep/60 px-4 text-base outline-none placeholder:text-subtle-foreground focus-visible:border-primary sm:text-sm"
            />
          </label>
          <button
            type="submit"
            disabled={text.trim().length === 0}
            data-testid="assistant-ask"
            aria-label={t("helpbook.assistant.ask")}
            className="motion-press inline-flex h-12 w-12 shrink-0 items-center justify-center rounded-full bg-primary text-primary-foreground disabled:bg-elevated disabled:text-subtle-foreground focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-primary"
          >
            <SendHorizontal aria-hidden className="h-5 w-5" />
          </button>
        </div>
        <p className="mt-2 text-center text-caption text-subtle-foreground">
          {t("helpbook.assistant.privacy")}
        </p>
      </form>
    </section>
  );
}

/** The conversation in its own view (sheet H02): a sheet from the bottom on a phone, at the side on a desk. */
export function AssistantSheet({
  open,
  onOpenChange,
  faqShown,
  whatsapp,
  reach,
}: {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  faqShown: readonly FaqId[];
  whatsapp: string | null;
  reach: Reach;
}) {
  const desk = useMediaQuery("(min-width: 768px)");
  return (
    <Sheet open={open} onOpenChange={onOpenChange}>
      <SheetContent
        side={desk ? "right" : "bottom"}
        closeLabel={t("common.close")}
        data-testid="assistant-sheet"
        className={cn(
          "flex flex-col gap-3",
          desk
            ? "w-full px-5 py-5 sm:max-w-md"
            : "h-[92dvh] px-4 pb-[calc(1rem+env(safe-area-inset-bottom))] pt-5",
        )}
      >
        <div className="flex items-center gap-3 pr-10">
          <span className="flex h-10 w-10 shrink-0 items-center justify-center rounded-field bg-primary-soft">
            <Sparkles aria-hidden className="h-5 w-5 text-primary" />
          </span>
          <div className="min-w-0">
            <SheetTitle className="text-subheading">{t("helpbook.assistant.title")}</SheetTitle>
            <SheetDescription className="text-caption text-muted-foreground">
              {t("helpbook.assistant.byline")}
            </SheetDescription>
          </div>
        </div>
        {open ? (
          <Assistant
            faqShown={faqShown}
            whatsapp={whatsapp}
            reach={reach}
            onLeave={() => onOpenChange(false)}
          />
        ) : null}
      </SheetContent>
    </Sheet>
  );
}

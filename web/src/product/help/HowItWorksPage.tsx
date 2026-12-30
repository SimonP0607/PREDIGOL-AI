/**
 * /help/how-it-works (plan de cierre UX, 1.6; UX-516): «Cómo funciona PrediGol». Each part of the app is a row that says what it is;
 * a tap opens how it is read, an example and the way to it. After the parts, what the numbers and the words mean, with the
 * glossary's own definitions, so that a word never has two meanings. It is the one place the welcome, the tour, the help and the
 * empty states lead to: a card that is named in the address (#card-picks) arrives open. The examples use invented numbers, and
 * the page says so.
 */
import { useEffect } from "react";
import { Link, useRouterState } from "@tanstack/react-router";
import { ArrowRight, BookOpen, ChevronDown, ChevronLeft } from "lucide-react";
import { BACK_LINK } from "@/components/layout/nav";
import { t } from "./helpText";
import { GLOSSARY_PATH, termAnchor, termName, termShort, type TermKey } from "@/lib/glossary";
import { MethodologyLink } from "@/product/transparency/MethodologyLink";
import { Card, PageTitle } from "@/product/shared/States";
import { ExplainLayers } from "@/product/shared/ExplainLayers";
import { HOW_CARDS, HOW_NUMBERS, HOW_PARTS, cardAnchor, type HowCard } from "./howItWorks";

const LINK =
  "tap-y relative inline-flex min-h-11 items-center gap-1.5 rounded-md text-sm font-semibold text-primary underline-offset-4 hover:underline focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring";

function Terms({ terms }: { terms: readonly TermKey[] }) {
  return (
    <ul className="mt-3 space-y-2" data-testid="how-terms">
      {terms.map((term) => (
        <li key={term} className="text-sm leading-relaxed" data-term={term}>
          <Link
            to={GLOSSARY_PATH}
            hash={termAnchor(term)}
            className="font-semibold text-primary underline-offset-4 hover:underline"
          >
            {termName(term)}
          </Link>
          <span className="text-muted-foreground">{`: ${termShort(term)}`}</span>
        </li>
      ))}
    </ul>
  );
}

function HowRow({ card, open }: { card: HowCard; open: boolean }) {
  const key = `helpbook.howItWorks.cards.${card.id}`;
  return (
    <details
      id={cardAnchor(card.id)}
      open={open || undefined}
      data-testid="how-card"
      data-card={card.id}
      className="group scroll-mt-[calc(var(--app-sticky-top,4rem)+1rem)]"
    >
      <summary className="grid cursor-pointer list-none grid-cols-[minmax(0,1fr)_auto] items-start gap-x-3 px-4 py-3.5 transition-colors hover:bg-elevated/40 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-inset focus-visible:ring-ring [&::-webkit-details-marker]:hidden">
        <h3 className="text-title">{t(`${key}.title`)}</h3>
        <ChevronDown
          aria-hidden
          className="mt-1 h-4 w-4 text-subtle-foreground transition-transform group-open:rotate-180"
        />
        <span className="mt-0.5 text-sm leading-relaxed text-muted-foreground">
          {t(`${key}.what`)}
        </span>
      </summary>
      <div className="px-4 pb-3.5">
        <p className="text-sm leading-relaxed">{t(`${key}.read`)}</p>
        <p className="mt-2.5 rounded-control bg-elevated/60 px-3 py-2.5 text-sm leading-relaxed">
          <strong className="font-semibold">{t("helpbook.howItWorks.example")}</strong>{" "}
          {t(`${key}.example`)}
        </p>
        {card.shows ? <Terms terms={card.shows} /> : null}
        <p className="mt-1.5 flex flex-wrap items-center gap-x-5">
          <Link to={card.to as never} className={LINK} data-testid="how-go">
            {t(`helpbook.howItWorks.go.${card.id}`)}
            <ArrowRight aria-hidden className="h-4 w-4" />
          </Link>
          <Link to={GLOSSARY_PATH} hash={termAnchor(card.term)} className={LINK}>
            <BookOpen aria-hidden className="h-4 w-4" />
            {termName(card.term)}
          </Link>
        </p>
      </div>
    </details>
  );
}

export function HowItWorksPage({
  transparency = false,
}: {
  /** «Cómo le va a PrediGol» is open to this account: the page leads to «Cómo se decide un pick» (decision 10). */
  transparency?: boolean;
}) {
  const hash = useRouterState({ select: (s) => s.location.hash.replace(/^#/, "") });
  // the card the address names is open when the page arrives; the browser looked for it before it was drawn
  useEffect(() => {
    if (hash) document.getElementById(hash)?.scrollIntoView();
  }, [hash]);
  const rows = (ids: readonly string[]) =>
    HOW_CARDS.filter((c) => ids.includes(c.id)).map((card) => (
      <HowRow
        key={`${card.id}-${hash === cardAnchor(card.id)}`}
        card={card}
        open={hash === cardAnchor(card.id)}
      />
    ));
  return (
    <div className="mx-auto flex w-full max-w-3xl flex-col gap-5" data-testid="how-page">
      <div>
        <Link to="/help" className={BACK_LINK}>
          <ChevronLeft aria-hidden className="h-5 w-5" />
          {t("nav.help")}
        </Link>
        <PageTitle
          title={t("helpbook.howItWorks.title")}
          subtitle={t("helpbook.howItWorks.intro")}
        />
      </div>
      <section aria-labelledby="how-parts" className="flex flex-col gap-2">
        <h2 id="how-parts" className="text-title">
          {t("helpbook.howItWorks.parts")}
        </h2>
        <Card as="div" className="divide-y divide-border overflow-hidden p-0">
          {rows(HOW_PARTS)}
        </Card>
      </section>
      <section aria-labelledby="how-numbers" className="flex flex-col gap-2">
        <h2 id="how-numbers" className="text-title">
          {t("helpbook.howItWorks.numbers")}
        </h2>
        <ExplainLayers />
        <Card as="div" className="divide-y divide-border overflow-hidden p-0">
          {rows(HOW_NUMBERS)}
        </Card>
        {/* decision 10: shown under the rule of «Cómo le va a PrediGol» */}
        {transparency ? <MethodologyLink /> : null}
      </section>
      <p className="text-caption text-muted-foreground">{t("helpbook.howItWorks.exampleNote")}</p>
    </div>
  );
}

/**
 * /help/glossary (plan UX, A3; UX-516): every word PrediGol uses, with its one definition, in the reader's language. Each word is a
 * row with its short definition; a tap opens the rest, with an example and the words worth reading next. A search narrows the
 * list as the reader types (without accents or case: «linea» finds «Línea») and the chips keep one group. Every <GlossaryTerm> on
 * any screen links here, to the term's own anchor: that row arrives open and marked.
 */
import { useEffect, useMemo, useState } from "react";
import { Link, useRouterState } from "@tanstack/react-router";
import { ChevronDown, ChevronLeft, Search } from "lucide-react";
import { BACK_LINK } from "@/components/layout/nav";
import { ChipChoice } from "@/components/ui/ChipChoice";
import { fieldVariants } from "@/components/ui/field";
import { t } from "@/lib/i18n";
import { cn } from "@/lib/utils";
import {
  CATEGORIES,
  GLOSSARY_PATH,
  TERM_KEYS,
  relatedTerms,
  termAnchor,
  termCategory,
  termLong,
  termMatches,
  termName,
  termShort,
  type Category,
  type TermKey,
} from "@/lib/glossary";
import { Card, PageTitle } from "@/product/shared/States";

export function GlossaryPage() {
  const [query, setQuery] = useState("");
  const [only, setOnly] = useState<Category | "all">("all");
  const hash = useRouterState({ select: (s) => s.location.hash.replace(/^#/, "") });
  const searching = query.trim().length > 0;
  const shown = useMemo(() => TERM_KEYS.filter((k) => termMatches(k, query)), [query]);
  // a search looks everywhere, whatever group was chosen
  const groups = CATEGORIES.filter((c) => searching || only === "all" || c === only)
    .map((c) => [c, shown.filter((k) => termCategory(k) === c)] as const)
    .filter(([, keys]) => keys.length > 0);
  // the word an address names: every group again, its row open and in sight
  useEffect(() => {
    if (!hash) return;
    setOnly("all");
    setQuery("");
    requestAnimationFrame(() => document.getElementById(hash)?.scrollIntoView());
  }, [hash]);
  return (
    <div className="mx-auto flex w-full max-w-3xl flex-col gap-4" data-testid="glossary-page">
      <div>
        <Link to="/help" className={BACK_LINK}>
          <ChevronLeft aria-hidden className="h-5 w-5" />
          {t("nav.help")}
        </Link>
        <PageTitle title={t("glossary.page.title")} subtitle={t("glossary.page.subtitle")} />
      </div>
      <div className="sticky top-sticky z-10 -mx-1 -my-1 bg-background/95 px-1 py-2 backdrop-blur">
        <label className="relative block">
          <span className="sr-only">{t("glossary.page.searchLabel")}</span>
          <Search
            aria-hidden
            className="pointer-events-none absolute left-3.5 top-1/2 h-5 w-5 -translate-y-1/2 text-subtle-foreground"
          />
          <input
            type="search"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder={t("glossary.page.search")}
            data-testid="glossary-search"
            className={cn(fieldVariants(), "pl-11 text-base sm:text-sm")}
          />
        </label>
        {searching ? (
          <p className="mt-1.5 text-caption text-subtle-foreground" aria-live="polite">
            {shown.length === 0
              ? t("glossary.page.noResults", { query: query.trim() })
              : t("glossary.page.count", { count: shown.length })}
          </p>
        ) : (
          <ChipChoice
            value={only}
            onChange={setOnly}
            label={t("glossary.page.groups")}
            className="mt-1.5"
            testId="glossary-group"
            options={(["all", ...CATEGORIES] as const).map((c) => ({
              value: c,
              label: t(`glossary.page.chips.${c}`),
            }))}
          />
        )}
      </div>
      {groups.map(([category, keys]) => (
        <section
          key={category}
          aria-labelledby={`glossary-${category}`}
          className="flex flex-col gap-2"
        >
          <h2 id={`glossary-${category}`} className="text-title">
            {t(`glossary.page.categories.${category}`)}
          </h2>
          <Card as="div" className="divide-y divide-border overflow-hidden p-0">
            {keys.map((key) => (
              <TermEntry
                key={`${key}-${hash === termAnchor(key)}`}
                term={key}
                named={hash === termAnchor(key)}
              />
            ))}
          </Card>
        </section>
      ))}
    </div>
  );
}

function TermEntry({ term, named }: { term: TermKey; named: boolean }) {
  const related = relatedTerms(term);
  return (
    <details
      id={termAnchor(term)}
      open={named || undefined}
      data-testid="glossary-entry"
      data-term={term}
      className={cn(
        "group scroll-mt-[calc(var(--app-sticky-top,4rem)+7.5rem)]",
        named && "bg-primary/[0.06]",
      )}
    >
      <summary className="grid cursor-pointer list-none grid-cols-[minmax(0,1fr)_auto] items-start gap-x-3 px-4 py-3 transition-colors hover:bg-elevated/40 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-inset focus-visible:ring-ring [&::-webkit-details-marker]:hidden">
        <h3 className="text-sm font-semibold">{termName(term)}</h3>
        <ChevronDown
          aria-hidden
          className="mt-0.5 h-4 w-4 text-subtle-foreground transition-transform group-open:rotate-180"
        />
        <span className="mt-0.5 text-sm leading-relaxed text-muted-foreground">
          {termShort(term)}
        </span>
      </summary>
      <div className="px-4 pb-3">
        <p className="text-sm leading-relaxed">{termLong(term)}</p>
        {related.length > 0 ? (
          <p className="mt-2 flex flex-wrap items-center gap-x-3 gap-y-1 text-caption pointer-coarse:gap-y-2">
            {/* Each related term is a 24 x 24 px target at least (WCAG 2.2, 2.5.8): on a phone the row wraps and a
              12 px word sat 4 px from the one below (axe target-size in A3's e2e). Under a finger, 44 px wide too
              (plan UX, A15: "Pick" was 24 px). */}
            <span className="text-subtle-foreground">{t("glossary.page.related")}</span>
            {related.map((r) => (
              <Link
                key={r}
                to={GLOSSARY_PATH}
                hash={termAnchor(r)}
                className="tap-y relative inline-flex min-h-6 min-w-6 items-center justify-center rounded-sm font-semibold text-primary underline-offset-4 hover:underline focus-visible:outline-none focus-visible:ring-1 focus-visible:ring-ring pointer-coarse:min-w-11"
              >
                {termName(r)}
              </Link>
            ))}
          </p>
        ) : null}
      </div>
    </details>
  );
}

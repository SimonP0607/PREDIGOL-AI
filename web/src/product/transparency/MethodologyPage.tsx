/**
 * «Cómo se decide un pick» (plan maestro UX/UI 2026, decision 10; sheet T06; UX-516): the five steps, how a pick's numbers are read
 * - each one folded behind its name - and how PrediGol counts, with the day each rule came into force. The one place that explains
 * it: «Cómo le va a PrediGol», the picks and the help lead here. The steps and the reading are fixed texts; the rules carry the
 * server's dates and are drawn once the page is open to the reader.
 */
import { useQuery } from "@tanstack/react-query";
import { Link } from "@tanstack/react-router";
import { ChevronDown, ChevronLeft } from "lucide-react";
import { BACK_LINK } from "@/components/layout/nav";
import { live } from "@/lib/api/v1/queries";
import { useAuth } from "@/lib/auth/AuthProvider";
import { t } from "@/lib/i18n";
import type { DefinitionKey, Transparency } from "@/lib/api/v1/types_transparency";
import { Card, PageTitle } from "@/product/shared/States";
import { dayText } from "./model";

export const DECISION_STEPS = ["model", "value", "risk", "context", "one"] as const;
export const READ_TERMS = ["odds", "said", "market", "value", "units", "results"] as const;
/** The rules the page has words for: one the server adds later is not drawn until it has them. */
const RULES: readonly DefinitionKey[] = [
  "roi",
  "sample",
  "no_pick_day",
  "line_value",
  "calibration",
  "evaluation",
];

function Steps() {
  return (
    <Card className="p-4 sm:p-5" id="steps">
      <ol className="space-y-3" data-testid="decision-steps">
        {DECISION_STEPS.map((s, i) => (
          <li key={s} className="flex items-start gap-3 text-sm leading-relaxed">
            <span
              aria-hidden
              className="numeric flex h-6 w-6 shrink-0 items-center justify-center rounded-full bg-primary-soft text-xs font-bold text-primary"
            >
              {i + 1}
            </span>
            <span className="min-w-0">{t(`transparency.how.steps.${s}`)}</span>
          </li>
        ))}
      </ol>
      <p className="mt-4 border-t border-border pt-3 text-sm leading-relaxed text-muted-foreground">
        {t("transparency.methodology.after")}
      </p>
    </Card>
  );
}

function ReadNumbers() {
  return (
    <section aria-labelledby="read-numbers" className="space-y-2" data-testid="read-numbers">
      <h2 id="read-numbers" className="text-title">
        {t("transparency.methodology.read.title")}
      </h2>
      <p className="text-sm text-muted-foreground">{t("transparency.methodology.read.example")}</p>
      <Card className="divide-y divide-border p-0">
        {READ_TERMS.map((k) => (
          <details key={k} className="group" data-testid={`read-${k}`}>
            <summary className="flex min-h-12 cursor-pointer list-none items-center justify-between gap-3 px-4 py-2.5 text-sm font-semibold focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-inset focus-visible:ring-ring [&::-webkit-details-marker]:hidden">
              {t(`transparency.methodology.read.terms.${k}.name`)}
              <ChevronDown
                aria-hidden
                className="h-4 w-4 shrink-0 text-subtle-foreground transition-transform group-open:rotate-180"
              />
            </summary>
            <p className="px-4 pb-3.5 text-sm leading-relaxed text-muted-foreground">
              {t(`transparency.methodology.read.terms.${k}.text`)}
            </p>
          </details>
        ))}
      </Card>
    </section>
  );
}

export function Rules({ data }: { data: Transparency }) {
  const rules = data.definitions.filter((d) => RULES.includes(d.key));
  if (rules.length === 0) return null;
  return (
    <section aria-labelledby="count-rules" className="space-y-2" data-testid="count-rules">
      <h2 id="count-rules" className="text-title">
        {t("transparency.methodology.rules.title")}
      </h2>
      <p className="text-sm text-muted-foreground">
        {t("transparency.methodology.rules.subtitle")}
      </p>
      <Card className="divide-y divide-border p-0">
        {rules.map((d) => (
          <div key={d.key} className="px-4 py-3 text-sm" data-testid={`rule-${d.key}`}>
            <p className="flex flex-wrap items-baseline justify-between gap-x-3">
              <span className="font-semibold">
                {t(`transparency.methodology.rules.items.${d.key}.name`)}
              </span>
              <span className="text-caption text-subtle-foreground">
                {t("transparency.methodology.rules.since", { date: dayText(d.since) })}
              </span>
            </p>
            <p className="mt-0.5 leading-relaxed text-muted-foreground">
              {t(`transparency.methodology.rules.items.${d.key}.text`, {
                min: data.min_sample,
                conclusive: data.conclusive,
                days: data.calibration_days,
              })}
            </p>
          </div>
        ))}
      </Card>
    </section>
  );
}

export function MethodologyPage() {
  const auth = useAuth();
  const preview = auth.showAdmin ? "shadow" : undefined;
  const q = useQuery(live.transparency(preview));
  const data = q.data?.status === "ok" ? q.data.data : null;
  return (
    <div className="mx-auto flex w-full max-w-2xl flex-col gap-5" data-testid="methodology-page">
      <div>
        <Link to="/transparency" className={BACK_LINK}>
          <ChevronLeft aria-hidden className="h-5 w-5" />
          {t("transparency.page.title")}
        </Link>
        <PageTitle
          title={t("transparency.methodology.title")}
          subtitle={t("transparency.methodology.subtitle")}
        />
      </div>
      <Steps />
      <ReadNumbers />
      {data ? <Rules data={data} /> : null}
    </div>
  );
}

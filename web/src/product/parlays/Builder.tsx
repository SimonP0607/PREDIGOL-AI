/**
 * The automatic parlay builder (REVIEW PREDIGOL, point 15): the user says for when and how many selections - the kinds of bet, the
 * competitions and the odds, folded under «Más filtros» (UX-513) - and PrediGol builds the parlay with the rule of its own, explains every
 * selection, and the user decides: save it to "Mis picks", change it in "Mi parlay", or leave it. With nothing worth combining it says so
 * and why: never a padded parlay.
 *
 * A user builds from qualified picks only; the Admin Console's preview builds from shadow picks, labelled - and from the readings of the
 * matches (IA-726) where they are on: then the first thing asked is what the parlay should pay (IA-730).
 */
import { useEffect, useRef, useState, type FormEvent } from "react";
import { keepPreviousData, useQuery } from "@tanstack/react-query";
import { ChevronDown, RotateCcw, Wand2 } from "lucide-react";
import { Loading } from "@/components/system/Loading";
import { buttonVariants } from "@/components/ui/button";
import { t } from "@/lib/i18n";
import { localDecimalText } from "@/lib/i18n/format";
import { live } from "@/lib/api/v1/queries";
import { usePreviewParam } from "@/lib/auth/AuthProvider";
import { prefersReducedMotion } from "@/product/shared/motion";
import { ErrorState, SkeletonBlock } from "@/product/shared/States";
import { ChipGroup } from "@/product/picks/Controls";
import {
  BUILDER_HOURS,
  BUILDER_TOTALS,
  DEFAULT_BUILDER,
  extraFilters,
  formIssues,
  ofReadings,
  READ_HOURS,
  READING_BUILDER,
  toBuilderQuery,
  withLegs,
  withTotal,
  type BuilderForm,
} from "./builderForm";
import {
  CompetitionsPicker,
  Field,
  HouseSelect,
  LegsSelect,
  MarketChips,
  OddsInput,
} from "./BuilderControls";
import { NoParlay, Result } from "./BuilderResult";
import { track } from "@/lib/track";

/** «6 h», «24 h», «2 días»: a window of a day or more, from two, is said in days. */
export function windowText(hours: number): string {
  return hours > 24 && hours % 24 === 0
    ? t("parlays.builder.days", { count: hours / 24 })
    : t("parlays.builder.hours", { count: hours });
}

/** What a parlay of the readings is asked for before anything else: the odds to reach, and whether every selection has to have a reading behind it. */
function ReadingFields({
  form,
  invalid,
  onChange,
}: {
  form: BuilderForm;
  invalid: boolean;
  onChange: (form: BuilderForm) => void;
}) {
  const words = "parlays.builder.reading";
  return (
    <>
      <Field label={t(`${words}.total`)}>
        <div className="flex flex-wrap items-center gap-1.5">
          <ChipGroup
            label={t(`${words}.total`)}
            value={form.typed ? "other" : form.total}
            options={[
              ...BUILDER_TOTALS.map((n) => ({ value: n, label: n })),
              { value: "other", label: t(`${words}.other`) },
            ]}
            onChange={(n) =>
              onChange(n === "other" ? withTotal(form, "", true) : withTotal(form, n))
            }
            testId="builder-total"
          />
          {form.typed ? (
            <OddsInput
              label={t(`${words}.otherTotal`)}
              value={form.total}
              onChange={(typed) => onChange(withTotal(form, typed, true))}
              invalid={invalid}
              placeholder="50"
              testId="builder-other-total"
            />
          ) : null}
        </div>
      </Field>
      <Field label={t(`${words}.with`)}>
        <ChipGroup
          label={t(`${words}.with`)}
          value={form.reasoned ? "reasoned" : "everything"}
          options={[
            { value: "reasoned", label: t(`${words}.reasoned`) },
            { value: "everything", label: t(`${words}.everything`) },
          ]}
          onChange={(which) => onChange({ ...form, reasoned: which === "reasoned" })}
          testId="builder-with"
        />
      </Field>
    </>
  );
}

export function ParlayBuilder() {
  const preview = usePreviewParam();
  // null: nobody has touched it yet; where it begins depends on which builder answers
  const [touched, setForm] = useState<BuilderForm | null>(null);
  const [asked, setAsked] = useState<ReturnType<typeof toBuilderQuery> | null>(null);
  // What the filters can offer in the chosen window: the competitions and markets with selections that pass.
  const options = useQuery({
    ...live.builtParlay(
      toBuilderQuery({ ...DEFAULT_BUILDER, hours: (touched ?? DEFAULT_BUILDER).hours }),
      preview,
    ),
    placeholderData: keepPreviousData,
  });
  const readings = ofReadings(options.data?.data);
  const start = readings ? READING_BUILDER : DEFAULT_BUILDER;
  const form = touched ?? start;
  const issues = formIssues(form);
  const result = useQuery({
    ...live.builtParlay(asked ?? toBuilderQuery(DEFAULT_BUILDER), preview),
    enabled: asked !== null,
  });
  const competitions = options.data?.data.competitions ?? [];
  const extra = extraFilters(form);
  const submit = (e: FormEvent) => {
    e.preventDefault();
    if (issues.length) return;
    track("builder_run", { legs: Math.min(Math.max(form.maxLegs, 0), 30) });
    setAsked(toBuilderQuery(form));
  };
  const set = (patch: Partial<BuilderForm>) => setForm({ ...form, ...patch });
  const body = result.data?.data;
  // the answer comes under the form, out of a phone's sight: it is brought up once for each parlay asked for, never on a refresh
  const answer = useRef<HTMLDivElement>(null);
  const answered = asked !== null && body !== undefined;
  useEffect(() => {
    if (answered)
      answer.current?.scrollIntoView?.({
        block: "start",
        behavior: prefersReducedMotion() ? "auto" : "smooth",
      });
  }, [answered, asked]);

  return (
    <div data-testid="parlay-builder">
      <p className="px-4 text-sm text-muted-foreground sm:px-5">
        {t(readings ? "parlays.builder.reading.subtitle" : "parlays.builder.subtitle")}
      </p>
      <form onSubmit={submit} className="space-y-4 px-4 py-4 sm:px-5" noValidate>
        {readings ? (
          <ReadingFields form={form} invalid={issues.includes("total")} onChange={setForm} />
        ) : null}
        <Field label={t("parlays.builder.window")}>
          <ChipGroup
            label={t("parlays.builder.window")}
            value={form.hours}
            options={BUILDER_HOURS.filter((h) => !readings || h <= READ_HOURS).map((h) => ({
              value: h,
              label: windowText(h),
            }))}
            onChange={(hours) => set({ hours, competitions: [] })}
            testId="builder-window"
          />
        </Field>
        <Field label={t("parlays.builder.legs")}>
          <div className="flex items-center gap-2 text-sm text-muted-foreground">
            <span>{t("parlays.builder.legsFrom")}</span>
            <LegsSelect
              label={t("parlays.builder.legsMin")}
              value={form.minLegs}
              onChange={(n) => setForm(withLegs(form, "min", n))}
            />
            <span>{t("parlays.builder.legsTo")}</span>
            <LegsSelect
              label={t("parlays.builder.legsMax")}
              value={form.maxLegs}
              onChange={(n) => setForm(withLegs(form, "max", n))}
            />
          </div>
        </Field>
        <details className="group/m" data-testid="builder-more">
          <summary className="inline-flex min-h-11 cursor-pointer list-none items-center gap-1.5 text-sm font-semibold text-primary focus-visible:outline-none focus-visible:ring-1 focus-visible:ring-ring [&::-webkit-details-marker]:hidden">
            {t("parlays.builder.more")}
            {extra > 0 ? (
              <span className="numeric inline-flex h-5 min-w-5 items-center justify-center rounded-full bg-primary px-1 text-xs font-semibold text-primary-foreground">
                {extra}
              </span>
            ) : null}
            <ChevronDown
              aria-hidden
              className="h-4 w-4 transition-transform group-open/m:rotate-180"
            />
          </summary>
          <div className="space-y-4 pt-2">
            <Field label={t("parlays.builder.markets")}>
              <MarketChips value={form.markets} onChange={(markets) => set({ markets })} />
            </Field>
            <Field label={t("parlays.builder.competitions")}>
              <CompetitionsPicker
                value={form.competitions}
                options={competitions}
                onChange={(c) => set({ competitions: c })}
              />
            </Field>
            <div className="flex flex-wrap gap-4">
              <Field label={t("parlays.builder.legOdds")}>
                <div className="flex flex-wrap items-center gap-2 text-sm text-muted-foreground">
                  <span>{t("parlays.builder.oddsFrom")}</span>
                  <OddsInput
                    label={`${t("parlays.builder.legOdds")} · ${t("parlays.builder.oddsFrom")}`}
                    value={form.minOdds}
                    onChange={(minOdds) => set({ minOdds })}
                    invalid={issues.includes("minOdds") || issues.includes("oddsOrder")}
                    placeholder={localDecimalText(readings ? "1.10" : "1.40")}
                    testId="builder-min-odds"
                  />
                  <span>{t("parlays.builder.oddsTo")}</span>
                  <OddsInput
                    label={`${t("parlays.builder.legOdds")} · ${t("parlays.builder.oddsTo")}`}
                    value={form.maxOdds}
                    onChange={(maxOdds) => set({ maxOdds })}
                    invalid={issues.includes("maxOdds") || issues.includes("oddsOrder")}
                    placeholder={localDecimalText("3.00")}
                    testId="builder-max-odds"
                  />
                </div>
              </Field>
              {readings ? null : (
                <Field label={t("parlays.builder.maxTotal")}>
                  <OddsInput
                    label={t("parlays.builder.maxTotal")}
                    value={form.maxTotal}
                    onChange={(maxTotal) => set({ maxTotal })}
                    invalid={issues.includes("maxTotal")}
                    placeholder="20"
                    testId="builder-max-total"
                  />
                </Field>
              )}
            </div>
            {readings ? (
              <Field label={t("parlays.builder.reading.house")}>
                <HouseSelect
                  value={form.house}
                  houses={options.data?.data.houses ?? []}
                  onChange={(house) => set({ house })}
                />
              </Field>
            ) : null}
          </div>
        </details>
        {issues.length ? (
          <ul className="space-y-0.5 text-caption text-negative" role="alert">
            {issues.map((i) => (
              <li key={i}>{t(`parlays.builder.issue.${i}`)}</li>
            ))}
          </ul>
        ) : null}
        <div className="flex flex-wrap items-center gap-2">
          <button
            type="submit"
            disabled={issues.length > 0 || result.isFetching}
            data-testid="builder-build"
            className={buttonVariants({ variant: "primary" })}
          >
            <Wand2 aria-hidden className="h-4 w-4" />
            {result.isFetching ? t("parlays.builder.building") : t("parlays.builder.build")}
          </button>
          {extra > 0 || asked !== null ? (
            <button
              type="button"
              onClick={() => {
                setForm(null);
                setAsked(null);
              }}
              data-testid="builder-reset"
              className={buttonVariants({ variant: "text" })}
            >
              <RotateCcw aria-hidden className="h-3.5 w-3.5" />
              {t("parlays.builder.reset")}
            </button>
          ) : null}
        </div>
      </form>

      <div ref={answer} className="border-t border-border/70 empty:hidden" aria-live="polite">
        {asked === null ? null : result.isPending ? (
          <Loading className="space-y-3 px-4 py-4 sm:px-5">
            <SkeletonBlock className="h-24" />
            <SkeletonBlock className="h-24" />
          </Loading>
        ) : result.isError ? (
          <ErrorState error={result.error} onRetry={() => void result.refetch()} className="py-6" />
        ) : body ? (
          body.status === "ok" ? (
            <Result key={JSON.stringify(asked)} body={body} />
          ) : (
            <NoParlay body={body} />
          )
        ) : null}
      </div>
    </div>
  );
}

/**
 * The page of a pick that comes out of a match's reading (C-19, UX-581; the owner's axis 7, approved on 28 Dec 2026): what was chosen and
 * from what idea, its one probability beside the bookmakers', the least odds it is worth, why - with what goes against it in its own
 * box -, the ten questions every pick has to answer, and its story: published, confirmed, changed or withdrawn, each step with its hour.
 * After the match it starts with what came true and what did not.
 *
 * Every sentence comes written; the page chooses the language and the place. The probability is the one of the match's page when the pick
 * was given, and never a second one: how it stands now is a line under it. «N points more than the bookmakers» is not said of these.
 */
import { Fragment, useId, useState, type ReactNode } from "react";
import { Link } from "@tanstack/react-router";
import {
  ArrowLeftRight,
  Check,
  ChevronDown,
  ChevronRight,
  CircleCheck,
  Eye,
  FlaskConical,
  Hourglass,
  Minus,
  Newspaper,
  TrendingDown,
  TriangleAlert,
  Undo2,
  X,
  type LucideIcon,
} from "lucide-react";
import { buttonVariants } from "@/components/ui/button";
import { CompetitionName } from "@/components/football/Logos";
import { StatusBadge } from "@/components/primitives/StatusBadge";
import type {
  IdeaLayer,
  IdeaPick,
  IdeaPicks,
  IdeaQuestion,
  IdeaReason,
} from "@/lib/api/v1/types_idea_picks";
import { t as say } from "@/lib/i18n";
import { fmtPct, fmtSignedPct, formatOdds, localFixed } from "@/lib/i18n/format";
import { formatDateTime, formatKickoff, formatRelative } from "@/lib/time";
import { cn } from "@/lib/utils";
import { StatusChip } from "@/product/news/NewsCard";
import { useNews } from "@/product/news/useNews";
import { Units } from "@/product/records/Badges";
import { OddsPill, ProbCompare } from "@/product/shared/Bits";
import { whole } from "@/product/shared/whole";
import { Figure, IdeaRow, IdeaState } from "./IdeaParts";
import { t } from "./ideasText";
import {
  given,
  ideaOf,
  ideaPick,
  layersOf,
  nothingAgainst,
  resultOf,
  said,
  selectionOf,
  sentences,
  standing,
} from "./model";

/** A titled card of the page. */
function Part({
  title,
  right,
  children,
  testId,
}: {
  title: string;
  right?: ReactNode;
  children: ReactNode;
  testId: string;
}) {
  const id = useId();
  return (
    <section aria-labelledby={id} data-testid={testId} className="min-w-0">
      <div className="flex items-center justify-between gap-3">
        <h2 id={id} className="text-title">
          {title}
        </h2>
        {right}
      </div>
      <div className="card-surface mt-2 rounded-card">{children}</div>
    </section>
  );
}

/** «Cómo llegan · Las noticias», each whole on its line: «Las» at the end of one and «noticias» under it read as two. */
function Layers({ of }: { of: readonly IdeaLayer[] }) {
  return of.map((layer, i) => (
    <Fragment key={layer}>
      {i > 0 ? " " : null}
      <span className="whitespace-nowrap">
        {t(`ideas.layer.${layer}`)}
        {i < of.length - 1 ? " ·" : null}
      </span>
    </Fragment>
  ));
}

/** How it stands now, against how it was given: nothing once the match started. */
function NowLine({ pick }: { pick: IdeaPick }) {
  const now = given(pick.now);
  if (!now || !standing(pick)) return null;
  const odds = given(now.odds);
  const bookmaker = given(now.bookmaker);
  const pct = given(now.pct);
  const vars = { odds: formatOdds(odds), bookmaker: bookmaker ?? "" };
  const line =
    odds === null || bookmaker === null
      ? t("ideas.now.none")
      : pct === null
        ? t("ideas.now.lineOdds", vars)
        : t("ideas.now.line", { ...vars, pct: fmtPct(pct / 100, 0) });
  return (
    <p
      className="flex flex-wrap items-baseline gap-x-2 gap-y-0.5 border-t border-border/70 pt-3 text-sm"
      data-testid="idea-now"
      data-pays={now.pays ? "yes" : "no"}
    >
      <span className="min-w-0">
        {whole(line)}{" "}
        {odds === null ? null : (
          <span className={cn("font-semibold", now.pays ? "text-positive" : "text-warning")}>
            {t(now.pays ? "ideas.now.pays" : "ideas.now.short")}
          </span>
        )}
      </span>
      <span className="text-caption text-subtle-foreground">{formatRelative(now.at)}</span>
    </p>
  );
}

/** Changed or withdrawn: what happened and when, in the words of its last step, and the way to the pick that takes its place. */
function GoneNote({ pick }: { pick: IdeaPick }) {
  if (standing(pick)) return null;
  const last = pick.life.at(-1);
  const why = said(last?.text);
  const next = given(pick.replaced_by);
  return (
    <div
      className="flex items-start gap-3 rounded-xl border border-border-strong bg-elevated/50 px-3.5 py-3"
      data-testid="idea-gone"
    >
      {pick.stands === "cambiado" ? (
        <ArrowLeftRight aria-hidden className="mt-0.5 h-4 w-4 shrink-0 text-info" />
      ) : (
        <Undo2 aria-hidden className="mt-0.5 h-4 w-4 shrink-0 text-muted-foreground" />
      )}
      <div className="min-w-0 space-y-1 text-sm leading-normal">
        <p>
          <b className="font-semibold">{t(`ideas.gone.${pick.stands}`)}</b> {why ? whole(why) : ""}
        </p>
        {last ? (
          <p className="text-caption text-muted-foreground">{formatKickoff(last.at)}</p>
        ) : null}
        {next === null ? null : (
          <Link
            to="/picks/$pickId"
            params={{ pickId: String(next) }}
            className="tap-y relative inline-flex items-center gap-1 font-semibold text-primary underline-offset-2 hover:underline"
          >
            {t("ideas.gone.next")}
            <ChevronRight aria-hidden className="h-4 w-4 shrink-0" />
          </Link>
        )}
      </div>
    </div>
  );
}

/** What was chosen, from what idea, its probability, its odds and how far down they are still worth it. */
function Head({ pick, studied }: { pick: IdeaPick; studied: boolean }) {
  const { selection, match } = pick;
  const houses = given(selection.houses);
  const result = resultOf(pick);
  return (
    <article
      className="card-surface @container space-y-4 rounded-feature p-4 sm:p-5"
      data-testid="idea-head"
      data-stands={pick.stands}
    >
      <div className="flex flex-wrap items-center gap-2">
        <IdeaState pick={pick} />
        {result?.units !== null && result?.units !== undefined ? (
          <Units value={result.units} className="text-sm" />
        ) : null}
        {studied ? (
          <StatusBadge tone="info" dot={false}>
            <FlaskConical aria-hidden className="h-3.5 w-3.5 shrink-0" />
            {t("ideas.apart.studied")}
          </StatusBadge>
        ) : pick.band === "alta" ? (
          <StatusBadge tone="warning" dot={false}>
            <TriangleAlert aria-hidden className="h-3.5 w-3.5 shrink-0" />
            {t("ideas.moreRisk")}
          </StatusBadge>
        ) : null}
      </div>
      <Link
        to="/matches/$fixtureId"
        params={{ fixtureId: String(match.fixture_id) }}
        className="tap-y group relative block text-sm text-foreground-soft hover:text-foreground"
        data-testid="idea-match"
      >
        <span className="font-semibold text-foreground group-hover:text-primary">
          {result?.score ? (
            <>
              {match.home.name} <span className="numeric">{result.score}</span> {match.away.name}
            </>
          ) : (
            `${match.home.name} – ${match.away.name}`
          )}
          <ChevronRight
            aria-hidden
            className="ml-0.5 inline-block h-4 w-4 align-[-0.2em] text-subtle-foreground group-hover:text-primary"
          />
        </span>
        <span className="mt-0.5 block text-[0.8125rem] text-muted-foreground">
          <CompetitionName competition={match.competition} /> · {formatKickoff(match.kickoff_at)}
        </span>
      </Link>
      <div className="flex items-center justify-between gap-4">
        <div className="min-w-0">
          <p className="text-overline text-muted-foreground" data-testid="idea-idea">
            {ideaOf(pick)}
          </p>
          <h1 className="mt-1 text-heading text-balance" data-testid="idea-selection">
            {selectionOf(pick)}
          </h1>
        </div>
        <div className="shrink-0 text-right">
          <OddsPill odds={selection.odds} size="lg" />
          <p className="mt-1.5 text-caption text-muted-foreground">
            {say("records.card.at", { bookmaker: selection.bookmaker })}
          </p>
        </div>
      </div>
      <GoneNote pick={pick} />
      <dl className="grid grid-cols-2 gap-x-5 gap-y-4 @[36rem]:grid-cols-[minmax(0,1.6fr)_minmax(0,1fr)_minmax(0,1fr)] @[36rem]:gap-x-8">
        {houses ? (
          <div className="col-span-2 @[36rem]:col-span-1">
            <dt className="sr-only">{t("ideas.probability")}</dt>
            <dd>
              <ProbCompare model={selection.figure.pct / 100} market={houses.pct / 100} />
              <p className="mt-2 text-caption text-muted-foreground">
                {t("ideas.books", { count: selection.books })}
              </p>
            </dd>
          </div>
        ) : (
          <Figure
            label={t("ideas.probability")}
            note={t("ideas.books", { count: selection.books })}
            className="col-span-2 @[36rem]:col-span-1"
          >
            {fmtPct(selection.figure.pct / 100, 0)}
          </Figure>
        )}
        <Figure label={t("ideas.least.label")} note={t("ideas.least.note")}>
          {formatOdds(selection.least_odds)}
        </Figure>
        <Figure label={t("ideas.evidence.label")} note={<Layers of={layersOf(pick)} />}>
          {t(`ideas.evidence.${pick.evidence}`)}
        </Figure>
      </dl>
      <NowLine pick={pick} />
    </article>
  );
}

/** «¿Por qué este pick?», in its four to six sentences: the idea leads, the reasons follow and what goes against it stands apart - as a warning,
 * unless it says that nothing was found. */
function Why({ pick }: { pick: IdeaPick }) {
  const lead = sentences(pick, "idea");
  const reasons = sentences(pick, "reason");
  const against = sentences(pick, "against");
  const clear = nothingAgainst(pick);
  const figure = sentences(pick, "figure");
  const depends = sentences(pick, "depends");
  return (
    <Part title={say("picks.why.open")} testId="idea-why">
      <div className="space-y-3.5 p-4 sm:p-5">
        <p className="break-words text-pretty text-base font-semibold leading-snug">
          {whole(lead.join(" "))}
        </p>
        {reasons.length > 0 ? (
          <p className="break-words text-pretty text-[0.9375rem] leading-relaxed text-foreground/90">
            {whole(reasons.join(" "))}
          </p>
        ) : null}
        {against.length > 0 ? (
          <div
            className={cn(
              "flex items-start gap-3 rounded-xl border px-3.5 py-3",
              clear ? "border-border bg-elevated/50" : "border-warning/40 bg-warning-soft",
            )}
            data-testid="idea-against"
            data-clear={clear}
          >
            {clear ? (
              <CircleCheck aria-hidden className="mt-0.5 h-4 w-4 shrink-0 text-muted-foreground" />
            ) : (
              <TriangleAlert aria-hidden className="mt-0.5 h-4 w-4 shrink-0 text-warning" />
            )}
            <p className="min-w-0 break-words text-pretty text-sm leading-normal">
              {whole(against.join(" "))}
            </p>
          </div>
        ) : null}
        {figure.length > 0 ? (
          <p className="break-words text-pretty text-[0.9375rem] leading-relaxed text-foreground/90">
            {whole(figure.join(" "))}
          </p>
        ) : null}
        {depends.length > 0 ? (
          <p className="flex items-start gap-3 text-sm leading-normal text-foreground-soft">
            <Hourglass aria-hidden className="mt-0.5 h-4 w-4 shrink-0 text-muted-foreground" />
            <span className="min-w-0 break-words text-pretty">{whole(depends.join(" "))}</span>
          </p>
        ) : null}
      </div>
    </Part>
  );
}

/** After the match: each reason, for and against, and whether it was seen in it. */
function CameTrue({ pick }: { pick: IdeaPick }) {
  const against = pick.against.items;
  return (
    <Part title={t("ideas.came.title")} testId="idea-came">
      <ul>
        {pick.reasons.map((r, i) => (
          <CameLine key={`for-${i}`} reason={r} side="for" />
        ))}
      </ul>
      {against.length > 0 ? (
        <>
          <h3 className="border-t border-border/70 px-4 pt-3 text-overline text-muted-foreground">
            {t("ideas.came.against")}
          </h3>
          <ul>
            {against.map((r, i) => (
              <CameLine key={`against-${i}`} reason={r} side="against" />
            ))}
          </ul>
        </>
      ) : null}
    </Part>
  );
}

/** Green for a reason that came true and red for one that did not; what went against the pick has no colour of its own when it was not seen. */
const CAME_TONE = {
  for: { yes: "bg-positive-soft text-positive", no: "bg-negative-soft text-negative" },
  against: {
    yes: "bg-warning-soft text-warning",
    no: "bg-foreground/[0.07] text-muted-foreground",
  },
} as const;

function CameLine({ reason, side }: { reason: IdeaReason; side: keyof typeof CAME_TONE }) {
  const seen = given(reason.came_true);
  const text = said(reason.text);
  if (!text) return null;
  const Icon = seen === null ? Minus : seen ? Check : X;
  return (
    <li
      className="flex items-start gap-3 border-t border-border/70 px-4 py-3 first:border-t-0"
      data-came={seen === null ? "unknown" : seen ? "yes" : "no"}
    >
      <span
        aria-hidden
        className={cn(
          "mt-0.5 flex h-6 w-6 shrink-0 items-center justify-center rounded-full",
          seen === null
            ? "bg-foreground/[0.07] text-muted-foreground"
            : CAME_TONE[side][seen ? "yes" : "no"],
        )}
      >
        <Icon className="h-3.5 w-3.5" />
      </span>
      <div className="min-w-0 flex-1">
        <p className="break-words text-sm leading-normal">{whole(text)}</p>
        <p className="mt-0.5 text-caption text-muted-foreground">
          {t(`ideas.layer.${reason.layer}`)} ·{" "}
          {t(seen === null ? "ideas.came.unknown" : seen ? "ideas.came.yes" : "ideas.came.no")}
        </p>
      </div>
    </li>
  );
}

const SENTENCE = "break-words text-sm leading-relaxed text-foreground/90";

/** The news behind the pick: how sure each is, who says it and since when, and the way to its page while the match still has it. */
function PickNews({ pick }: { pick: IdeaPick }) {
  const fixtureId = String(pick.match.fixture_id);
  const { items: told } = pick.news;
  const load = useNews(fixtureId);
  const here = new Set(
    load.status === "success" ? load.envelope.data?.items.map((i) => i.id) : undefined,
  );
  return (
    <ul className="space-y-3">
      {told.map((n) => {
        const text = said(n.text);
        const outlet = given(n.outlet);
        return text ? (
          <li key={n.id} className="space-y-1.5">
            {here.has(n.id) ? (
              <Link
                to="/news/item/$fixtureId/$itemId"
                params={{ fixtureId, itemId: n.id }}
                className={cn(SENTENCE, "tap-y relative block py-0.5 hover:text-primary")}
                data-testid="idea-news-link"
              >
                {whole(text)}
                <ChevronRight
                  aria-hidden
                  className="ml-0.5 inline-block h-4 w-4 align-[-0.2em] text-subtle-foreground"
                />
              </Link>
            ) : (
              <p className={SENTENCE}>{whole(text)}</p>
            )}
            <p className="flex flex-wrap items-center gap-x-2 gap-y-1 text-caption text-muted-foreground">
              <StatusChip status={n.level === "confirmada" ? "CONFIRMED" : "PROBABLE"} />
              <span>{[outlet, formatRelative(n.seen_at)].filter(Boolean).join(" · ")}</span>
            </p>
          </li>
        ) : null;
      })}
    </ul>
  );
}

const TIMES = ["given", "data", "figure", "price"] as const;

/** What answers a question: its lines as they come. The hours are said here, in the reader's clock, and not in a sentence of the server's. */
export function IdeaAnswer({
  pick,
  question,
}: {
  pick: IdeaPick;
  question: IdeaPick["answers"][number];
}) {
  const { items: told } = pick.news;
  if (question.key === "news" && told.length > 0) return <PickNews pick={pick} />;
  const lines = question.lines.map((l) => said(l)).filter((l): l is string => l !== null);
  return (
    <div className="space-y-3">
      <ul className="space-y-2">
        {lines.map((line, i) => (
          <li key={i} className={SENTENCE}>
            {whole(line)}
          </li>
        ))}
      </ul>
      {question.key === "when" ? (
        <dl className="space-y-1.5 text-sm" data-testid="idea-times">
          {TIMES.map((key) => (
            <div key={key} className="flex items-baseline justify-between gap-4">
              <dt className="text-muted-foreground">{t(`ideas.times.${key}`)}</dt>
              <dd className="numeric shrink-0">{formatDateTime(pick.times[`${key}_at`])}</dd>
            </div>
          ))}
        </dl>
      ) : null}
    </div>
  );
}

/** The ten questions the owner asks of every pick, each closed until it is asked. */
function TenQuestions({ pick }: { pick: IdeaPick }) {
  const id = useId();
  const [open, setOpen] = useState<ReadonlySet<IdeaQuestion>>(new Set());
  const all = open.size === pick.answers.length;
  if (pick.answers.length === 0) return null;
  const toggle = (key: IdeaQuestion) =>
    setOpen((now) => {
      const next = new Set(now);
      if (!next.delete(key)) next.add(key);
      return next;
    });
  return (
    <Part
      title={t("ideas.ten.title")}
      testId="idea-ten"
      right={
        <button
          type="button"
          onClick={() => setOpen(all ? new Set() : new Set(pick.answers.map((a) => a.key)))}
          className="tap-y relative shrink-0 text-[0.8125rem] font-semibold text-primary underline-offset-2 hover:underline focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
          data-testid="idea-ten-all"
        >
          {t(all ? "ideas.ten.closeAll" : "ideas.ten.openAll")}
        </button>
      }
    >
      <ol>
        {pick.answers.map((a) => {
          const on = open.has(a.key);
          return (
            <li key={a.key} className="border-t border-border/70 first:border-t-0">
              <h3 className="font-sans">
                <button
                  type="button"
                  aria-expanded={on}
                  aria-controls={`${id}-${a.key}`}
                  onClick={() => toggle(a.key)}
                  data-testid="idea-question"
                  data-question={a.key}
                  className="flex min-h-12 w-full items-center gap-3 px-4 py-2.5 text-left transition-colors hover:bg-elevated/40 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-inset focus-visible:ring-ring"
                >
                  <span
                    aria-hidden
                    className="numeric w-5 shrink-0 text-center text-sm font-bold text-subtle-foreground"
                  >
                    {a.n}
                  </span>
                  <span className="min-w-0 flex-1 break-words text-[0.9375rem] font-semibold leading-snug">
                    {t(`ideas.ten.question.${a.key}`)}
                  </span>
                  <ChevronDown
                    aria-hidden
                    className={cn(
                      "h-4 w-4 shrink-0 text-subtle-foreground transition-transform",
                      on && "rotate-180",
                    )}
                  />
                </button>
              </h3>
              {on ? (
                <div id={`${id}-${a.key}`} className="pb-4 pl-12 pr-4" data-testid="idea-answer">
                  <IdeaAnswer pick={pick} question={a} />
                </div>
              ) : null}
            </li>
          );
        })}
      </ol>
    </Part>
  );
}

const MOVED: Record<IdeaPick["life"][number]["moved_by"], LucideIcon> = {
  pase: Eye,
  noticia: Newspaper,
  alineacion: CircleCheck,
  cuota: TrendingDown,
  dato: ArrowLeftRight,
};

/** Every step of its life, from when it was given: none is rewritten. */
function Life({ pick }: { pick: IdeaPick }) {
  if (pick.life.length === 0) return null;
  return (
    <Part title={t("ideas.life.title")} testId="idea-life">
      <ol className="space-y-4 p-4 sm:p-5">
        {pick.life.map((step, i) => {
          const Icon = MOVED[step.moved_by] ?? Eye;
          const last = i === pick.life.length - 1;
          const text = said(step.text);
          const name = t(`ideas.life.${step.event}`);
          // its sentence often starts with the very word of the step: then the word is not said twice
          const named = text?.toLowerCase().startsWith(name.toLowerCase()) ?? false;
          const figures = [
            given(step.pct) === null ? null : fmtPct((given(step.pct) ?? 0) / 100, 0),
            given(step.odds) === null ? null : formatOdds(given(step.odds)),
          ].filter(Boolean);
          return (
            <li key={`${step.at}-${step.event}`} className="relative flex gap-3">
              {last ? null : (
                <span
                  aria-hidden
                  className="absolute -bottom-4 left-[0.875rem] top-7 w-px bg-border"
                />
              )}
              <span
                aria-hidden
                className={cn(
                  "flex h-7 w-7 shrink-0 items-center justify-center rounded-full",
                  last
                    ? "bg-primary-soft text-primary"
                    : "bg-foreground/[0.07] text-muted-foreground",
                )}
              >
                <Icon className="h-3.5 w-3.5" />
              </span>
              <div className="min-w-0 flex-1 pt-0.5">
                {named ? null : <p className="text-sm font-semibold">{name}</p>}
                {text ? (
                  <p
                    className={cn(
                      "break-words text-sm leading-normal",
                      named ? "font-medium" : "mt-0.5 text-foreground-soft",
                    )}
                  >
                    {whole(text)}
                  </p>
                ) : null}
                <p className="numeric mt-0.5 text-caption text-muted-foreground">
                  {[formatDateTime(step.at), ...figures].join(" · ")}
                </p>
              </div>
            </li>
          );
        })}
      </ol>
    </Part>
  );
}

/** The safer line and the bolder one of the same idea: inside this pick, never picks of their own. */
function OtherLines({ pick }: { pick: IdeaPick }) {
  if (pick.alternatives.items.length === 0) return null;
  return (
    <Part title={t("ideas.lines.title")} testId="idea-lines">
      <ul>
        {pick.alternatives.items.map((line) => (
          <li
            key={line.role}
            className="flex items-center justify-between gap-3 border-t border-border/70 px-4 py-3 first:border-t-0"
          >
            <div className="min-w-0">
              <p className="text-caption text-muted-foreground">{t(`ideas.lines.${line.role}`)}</p>
              <p className="break-words text-sm font-semibold first-letter:uppercase">
                {said(line.label)}
              </p>
            </div>
            <div className="flex shrink-0 items-center gap-3">
              <span className="numeric text-sm text-muted-foreground">
                {fmtPct(line.pct / 100, 0)}
              </span>
              <OddsPill odds={line.odds} size="sm" />
            </div>
          </li>
        ))}
      </ul>
    </Part>
  );
}

/** The other picks of the match: they hang on it as this one does. */
function Related({ pick, match }: { pick: IdeaPick; match: IdeaPicks | null }) {
  const ids = pick.related.items;
  if (ids.length === 0) return null;
  const known = ids.flatMap((id) => ideaPick(match, id) ?? []);
  return (
    <Part title={t("ideas.related.title", { count: ids.length })} testId="idea-related">
      {known.length > 0 ? (
        <ul>
          {known.map((p) => (
            <IdeaRow key={p.id} pick={p} />
          ))}
        </ul>
      ) : null}
      <p
        className={cn(
          "px-4 py-3 text-caption text-muted-foreground",
          known.length > 0 && "border-t border-border/70",
        )}
      >
        {t("ideas.related.note")}
      </p>
    </Part>
  );
}

/** What only the owner's answer brings: what orders the picks, and what the odds taken were worth in the end. */
function OwnerOnly({ pick }: { pick: IdeaPick }) {
  const layers = (list: IdeaPick["layers_for"]): ReactNode =>
    list === undefined ? null : list.length === 0 ? t("ideas.owner.nothing") : <Layers of={list} />;
  const closing = given(pick.closing_value_pct);
  const second = given(pick.selection.second_odds);
  const rows: [string, ReactNode][] = [
    ["strength", pick.strength === undefined ? null : localFixed(pick.strength, 1)],
    ["for", layers(pick.layers_for)],
    ["against", layers(pick.layers_against)],
    ["second", second === null ? null : formatOdds(second)],
    ["closing", closing === null ? null : fmtSignedPct(closing / 100, 1)],
  ];
  const known = rows.filter(([, value]) => value !== null);
  if (known.length === 0) return null;
  return (
    <Part title={t("ideas.owner.title")} testId="idea-owner">
      <dl className="divide-y divide-border/70 px-4">
        {known.map(([key, value]) => (
          <div key={key} className="flex items-baseline justify-between gap-4 py-2.5">
            <dt className="shrink-0 text-sm text-muted-foreground">{t(`ideas.owner.${key}`)}</dt>
            <dd className="min-w-0 text-right text-sm font-medium">{value}</dd>
          </div>
        ))}
      </dl>
    </Part>
  );
}

/** The whole page of a pick, from its answer; `match` is the one of its match, for the names of the others. */
export function IdeaView({
  pick,
  match = null,
  studied = false,
}: {
  pick: IdeaPick;
  match?: IdeaPicks | null;
  /** Over 3,00: a hypothesis kept to learn from it, not a pick. */
  studied?: boolean;
}) {
  return (
    <div className="space-y-5" data-testid="idea-pick">
      <Head pick={pick} studied={studied} />
      <div className="grid gap-5 lg:grid-cols-[minmax(0,1.6fr)_minmax(0,1fr)] lg:items-start lg:gap-6">
        <div className="min-w-0 space-y-5">
          {resultOf(pick) ? <CameTrue pick={pick} /> : null}
          <Why pick={pick} />
          <TenQuestions pick={pick} />
        </div>
        <div className="min-w-0 space-y-5">
          <Life pick={pick} />
          <OtherLines pick={pick} />
          <Related pick={pick} match={match} />
          <OwnerOnly pick={pick} />
        </div>
      </div>
      <Link
        to="/matches/$fixtureId"
        params={{ fixtureId: String(pick.match.fixture_id) }}
        className={cn(buttonVariants({ variant: "secondary", size: "sm" }), "w-full sm:w-auto")}
        data-testid="idea-open-match"
      >
        {say("picks.detail.openMatch")}
      </Link>
    </div>
  );
}

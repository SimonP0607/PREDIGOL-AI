/**
 * «Explicación guardada» (plan UX/UI 2026, K02/K03 with Intelligence's contract IA-251/IA-255): the owner's reading, in the pick's
 * detail, of what PrediGol Intelligence wrote about the pick BEFORE its match - six parts (selection, grounds, against, price, limits,
 * audit), the verdict (`explicable`, `en_conflicto`, `sin_respaldo`) and the basic chronicle of the match.
 *
 * What it is and is not: the sentences arrive written in es and en, with the facts they rest on; the client composes no phrase and no
 * figure, only chooses the language and the order. A statement that goes against the selection sits in «En contra» by the contract
 * itself (`hecho_en_contra`), never among the grounds, so nothing here decides which way a fact points. No grounds means «sin
 * respaldo» is said, not filled. The audit is a block apart and folded, in another style, so it is not read as a sporting argument.
 * It reads a SUPER_ADMIN route: a reader's route over the kept row does not exist yet, so a reader never reaches this block.
 */
import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { AlertTriangle, ChevronDown, FileSearch } from "lucide-react";
import { Loading } from "@/components/system/Loading";
import { LiveApiError } from "@/lib/api/v1/client";
import { live } from "@/lib/api/v1/queries";
import type {
  ChronicleSection,
  ExplanationPartCode,
  KeptExplanation as Kept,
  KeptPart,
  KeptStatement,
} from "@/lib/api/v1/types_kept_explanation";
import { getLocale } from "@/lib/i18n";
import { cn } from "@/lib/utils";
import { EmptyState, ErrorState, SkeletonBlock } from "@/product/shared/States";
import { conflictCodes, partOf, statementText } from "./keptModel";
import { t } from "./keptText";

const ORDER: readonly ExplanationPartCode[] = [
  "seleccion",
  "fundamento",
  "en_contra",
  "cuota",
  "limites",
  "auditoria",
];

const VERDICT_TONE: Record<Kept["verdict"], string> = {
  explicable: "border-positive/40 bg-positive/10 text-positive",
  en_conflicto: "border-warning/50 bg-warning/10 text-warning",
  sin_respaldo: "border-border-strong bg-elevated text-muted-foreground",
};

const KNOWN_CONFLICTS = new Set(["cifra_distinta", "revision_la_rebaja", "modelos_en_desacuerdo"]);

function Verdict({ verdict }: { verdict: Kept["verdict"] }) {
  return (
    <span
      className={cn(
        "inline-flex items-center rounded-full border px-2 py-0.5 text-caption font-semibold",
        VERDICT_TONE[verdict],
      )}
      data-testid="kept-verdict"
      data-verdict={verdict}
    >
      {t(`keptexplanation.verdict.${verdict}`)}
    </span>
  );
}

function Conflicts({ codes }: { codes: string[] }) {
  if (codes.length === 0) return null;
  return (
    <p
      className="flex items-start gap-1.5 rounded-card border border-warning/40 bg-warning/10 px-3 py-2 text-[0.8125rem] text-warning"
      data-testid="kept-conflict"
    >
      <AlertTriangle aria-hidden className="mt-0.5 h-3.5 w-3.5 shrink-0" />
      <span>
        <span className="font-semibold">{t("keptexplanation.conflict.title")}</span>{" "}
        {codes
          .map((c) =>
            KNOWN_CONFLICTS.has(c)
              ? t(`keptexplanation.conflict.${c}`)
              : t("keptexplanation.conflict.other"),
          )
          .join("; ")}
        .
      </span>
    </p>
  );
}

function Statements({ part, locale }: { part: KeptPart; locale: "es" | "en" }) {
  if (part.statements.length === 0) return null;
  return (
    <ul className="space-y-1.5">
      {part.statements.map((s, i) => (
        <li
          key={`${s.code}-${i}`}
          className="text-sm leading-relaxed text-foreground/90"
          data-code={s.code}
        >
          {statementText(s, locale)}
        </li>
      ))}
    </ul>
  );
}

/** The three lines of the card: what was chosen, what backs it (or that nothing does) and what goes against it. */
function Summary({ row, locale }: { row: Kept; locale: "es" | "en" }) {
  const parts = row.explanation.parts;
  const lines: { label: string; text: string; code: string }[] = [];
  const first = (code: ExplanationPartCode): KeptStatement | undefined =>
    partOf(parts, code).statements[0];
  const pick = first("seleccion");
  const backs = first("fundamento");
  const against = first("en_contra");
  if (pick)
    lines.push({
      label: t("keptexplanation.summary.selection"),
      text: statementText(pick, locale),
      code: "seleccion",
    });
  if (backs)
    lines.push({
      label: t("keptexplanation.summary.backs"),
      text: statementText(backs, locale),
      code: backs.code,
    });
  if (against)
    lines.push({
      label: t("keptexplanation.summary.against"),
      text: statementText(against, locale),
      code: against.code,
    });
  if (lines.length === 0) return null;
  return (
    <dl
      className="space-y-2"
      data-testid="kept-summary"
      aria-label={t("keptexplanation.summary.title")}
    >
      {lines.map((l) => (
        <div key={l.code} data-line={l.code}>
          <dt className="text-overline text-muted-foreground">{l.label}</dt>
          <dd className="text-[0.9375rem] leading-relaxed">{l.text}</dd>
        </div>
      ))}
    </dl>
  );
}

function CiteLine({ section }: { section: ChronicleSection }) {
  return (
    <ul className="space-y-2">
      {section.lines.map((l, i) => (
        <li key={i} className="text-sm leading-relaxed text-foreground/90">
          {l.text}
          {l.cites.length > 0 ? (
            <span className="mt-0.5 block text-caption text-subtle-foreground">
              {l.cites
                .map((c) =>
                  c.n != null
                    ? t("keptexplanation.chronicle.cite", { source: c.source, n: c.n })
                    : t("keptexplanation.chronicle.citeNoSample", { source: c.source }),
                )
                .join(" · ")}
            </span>
          ) : null}
        </li>
      ))}
    </ul>
  );
}

function omittedText(code: string): string {
  const known = [
    "muestra_insuficiente",
    "cifra_no_publicada",
    "sin_documento",
    "pocos_rivales_ubicados",
    "sin_precio",
    "referencia_insuficiente",
  ];
  return known.includes(code)
    ? t(`keptexplanation.chronicle.omitted.${code}`)
    : t("keptexplanation.chronicle.omittedOther");
}

function Chronicle({ row, locale }: { row: Kept; locale: "es" | "en" }) {
  const chronicle = row.basic?.[locale] ?? row.basic?.es;
  if (!chronicle || chronicle.sections.length === 0) return null;
  return (
    <details className="group rounded-card border border-border/70" data-testid="kept-chronicle">
      <summary className="tap-y relative flex cursor-pointer list-none items-center justify-between gap-2 px-3 py-2 text-sm font-semibold">
        <span>{t("keptexplanation.chronicle.title")}</span>
        <ChevronDown
          aria-hidden
          className="h-4 w-4 text-muted-foreground transition-transform group-open:rotate-180"
        />
      </summary>
      <div className="space-y-3 border-t border-border/70 px-3 py-3">
        <p className="text-caption text-subtle-foreground">{t("keptexplanation.chronicle.note")}</p>
        {chronicle.sections.map((s) => (
          <section key={s.key} data-section={s.key} data-empty={s.empty || s.lines.length === 0}>
            <h4 className="text-overline text-muted-foreground">{s.title}</h4>
            {s.lines.length > 0 ? (
              <CiteLine section={s} />
            ) : (
              <p className="text-sm text-subtle-foreground">
                {t("keptexplanation.chronicle.noData")}
                {s.omitted.length > 0 ? ` · ${s.omitted.map(omittedText).join(", ")}` : ""}
              </p>
            )}
          </section>
        ))}
      </div>
    </details>
  );
}

/** The card: verdict, the conflict mark, the three lines, then the whole analysis and the chronicle on request. */
export function KeptExplanationCard({
  row,
  defaultOpen = false,
}: {
  row: Kept;
  /** Opened from the start: the full analysis is on request, this is for the tests and a deep link. */
  defaultOpen?: boolean;
}) {
  const [open, setOpen] = useState(defaultOpen);
  const locale = getLocale();
  const parts = row.explanation.parts;
  const audit = partOf(parts, "auditoria");
  const codes = conflictCodes(row);
  return (
    <section
      aria-labelledby="kept-title"
      className="card-surface space-y-3 rounded-card p-4"
      data-testid="kept-explanation"
      data-verdict={row.verdict}
    >
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h2 id="kept-title" className="flex items-center gap-1.5 text-title">
          <FileSearch aria-hidden className="h-4 w-4 text-muted-foreground" />
          {t("keptexplanation.title")}
        </h2>
        <Verdict verdict={row.verdict} />
      </div>
      <p className="text-caption text-subtle-foreground">{t("keptexplanation.note")}</p>
      {row.kept_before_kickoff ? null : (
        <p className="text-caption text-warning" data-testid="kept-late">
          {t("keptexplanation.late")}
        </p>
      )}
      <Conflicts codes={codes} />
      <Summary row={row} locale={locale} />
      <button
        type="button"
        aria-expanded={open}
        aria-controls="kept-all"
        onClick={() => setOpen((v) => !v)}
        className="tap-y relative inline-flex items-center gap-1 text-[0.8125rem] font-semibold text-primary underline-offset-2 hover:underline focus-visible:outline-none focus-visible:ring-1 focus-visible:ring-ring"
        data-testid="kept-toggle"
      >
        {open ? t("keptexplanation.hideAll") : t("keptexplanation.showAll")}
        <ChevronDown
          aria-hidden
          className={cn("h-3.5 w-3.5 transition-transform", open && "rotate-180")}
        />
      </button>
      {open ? (
        <div id="kept-all" className="space-y-4" data-testid="kept-all">
          {ORDER.filter((c) => c !== "auditoria").map((code) => {
            const part = partOf(parts, code);
            if (part.statements.length === 0) return null;
            return (
              <div key={code} data-part={code}>
                <h3 className="text-overline text-muted-foreground">
                  {t(`keptexplanation.parts.${code}`)}
                </h3>
                <Statements part={part} locale={locale} />
              </div>
            );
          })}
          <details
            className="rounded-card border border-dashed border-border-strong bg-elevated/40"
            data-testid="kept-audit"
          >
            <summary className="tap-y relative cursor-pointer px-3 py-2 text-[0.8125rem] font-semibold text-muted-foreground">
              {t("keptexplanation.audit.title")}
            </summary>
            <div className="space-y-2 border-t border-border/70 px-3 py-2">
              <p className="text-caption text-subtle-foreground">
                {t("keptexplanation.audit.note")}
              </p>
              <Statements part={audit} locale={locale} />
              <p className="text-caption text-subtle-foreground">
                {row.rebuildable
                  ? t("keptexplanation.rebuildable")
                  : t("keptexplanation.notRebuildable")}
              </p>
            </div>
          </details>
          <Chronicle row={row} locale={locale} />
        </div>
      ) : null}
    </section>
  );
}

/** The detail's block: reads the kept row of the pick (404 = none kept yet) and draws it. Owner only: the caller gates it. */
export function KeptExplanationBlock({ pickId }: { pickId: number }) {
  const q = useQuery({ ...live.keptExplanation(pickId), enabled: pickId > 0 });
  if (q.isPending) {
    return (
      <Loading label={t("keptexplanation.loading")}>
        <SkeletonBlock className="h-32" />
      </Loading>
    );
  }
  if (q.isError) {
    if (q.error instanceof LiveApiError && q.error.status === 404) {
      return (
        <div data-testid="kept-none">
          <EmptyState title={t("keptexplanation.title")} body={t("keptexplanation.none")} />
        </div>
      );
    }
    return <ErrorState page error={q.error} onRetry={() => void q.refetch()} />;
  }
  const row = q.data?.data;
  if (!row) return null;
  return <KeptExplanationCard row={row} />;
}

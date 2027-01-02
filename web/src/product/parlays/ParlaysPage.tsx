/**
 * Parlays (UX-513): PrediGol's own - built once from the day's picks, frozen, followed to their result - and one's own: where to begin, the
 * ones still to play and the one PrediGol builds to order. PrediGol's open the page on the days they exist; on the rest - most of them -
 * what the reader can do comes first, and why there is none goes in a line. How they are chosen is folded at the end.
 */
import type { ReactNode } from "react";
import { Link } from "@tanstack/react-router";
import { useQuery } from "@tanstack/react-query";
import { Check, ChevronDown, ChevronRight, History, Info } from "lucide-react";
import { GlossaryTerm } from "@/components/system/GlossaryTerm";
import { live } from "@/lib/api/v1/queries";
import { useAuth, usePreviewParam } from "@/lib/auth/AuthProvider";
import { t } from "@/lib/i18n";
import { useGuideScreen } from "@/product/guides/context";
import { OrderedColumns, type OrderedBlock } from "@/product/match/layouts";
import { EvaluationNote } from "@/product/records/DailySetBlock";
import { ShadowToggle } from "@/product/shared/ShadowToggle";
import { PageTitle } from "@/product/shared/States";
import { BuilderSheet } from "./BuilderSheet";
import { t as more } from "./moreText";
import { builtKinds, OursBlock } from "./OursBlock";
import { OwnBlock } from "./OwnBlock";

const RULES = ["picks", "apart", "cap", "better", "frozen", "none"].map((r) => `parlays.how.${r}`);
/** How the ones born from the readings of their matches are built (IA-726). */
const READING_RULES = ["ideas", "apart", "house", "least", "frozen", "none"].map(
  (r) => `parlays.how.reading.${r}`,
);

function HowWeBuild({ rules }: { rules: readonly string[] }) {
  return (
    <details className="group rounded-xl border border-border bg-card" data-testid="parlays-how">
      <summary className="flex min-h-12 cursor-pointer list-none items-center justify-between gap-3 rounded-xl px-4 py-3 text-sm font-semibold transition-colors hover:bg-elevated/40 focus-visible:outline-none focus-visible:ring-1 focus-visible:ring-ring sm:px-5 [&::-webkit-details-marker]:hidden">
        <span className="flex items-center gap-2">
          <Info aria-hidden className="h-4 w-4 shrink-0 text-primary" />
          {t("parlays.how.title")}
        </span>
        <ChevronDown
          aria-hidden
          className="h-4 w-4 shrink-0 text-muted-foreground transition-transform group-open:rotate-180"
        />
      </summary>
      <ul className="space-y-2 border-t border-border px-4 py-4 sm:px-5">
        {rules.map((rule) => (
          <li key={rule} className="flex items-start gap-2 text-sm text-muted-foreground">
            <Check aria-hidden className="mt-0.5 h-3.5 w-3.5 shrink-0 text-primary" />
            <span>{t(rule)}</span>
          </li>
        ))}
      </ul>
    </details>
  );
}

function EarlierLink() {
  return (
    <Link
      to="/parlays/history"
      data-testid="parlays-history-link"
      className="flex items-center gap-3 rounded-xl border border-border bg-card px-4 py-3.5 transition-colors hover:bg-elevated/40 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring sm:px-5"
    >
      <History aria-hidden className="h-4 w-4 shrink-0 text-muted-foreground" />
      <span className="min-w-0 flex-1">
        <span className="block text-sm font-semibold">{more("parlaysmore.history.title")}</span>
        <span className="block text-caption text-muted-foreground">
          {more("parlaysmore.history.body")}
        </span>
      </span>
      <ChevronRight aria-hidden className="h-4 w-4 shrink-0 text-muted-foreground" />
    </Link>
  );
}

export function ParlaysPage() {
  const auth = useAuth();
  const board = useQuery(live.daily(usePreviewParam()));
  useGuideScreen("parlays", { ready: !board.isPending });
  const data = board.data?.data;
  const adminToggle = auth.showAdmin && auth.can("admin.shadow_preview");
  const block = (key: string, order: number, node: ReactNode): OrderedBlock => ({
    key,
    order,
    node,
  });
  // PrediGol's open the page while they load too: on the days there are some, nothing moves when they come
  const theirs = board.isPending || builtKinds(data).length > 0;
  const ours = (order: number) => block("ours", order, <OursBlock />);
  const own = (order: number) => block("own", order, <OwnBlock />);
  const builder = (order: number) => block("builder", order, <BuilderSheet />);
  const how = (order: number) =>
    block("how", order, <HowWeBuild rules={data?.parlays ? READING_RULES : RULES} />);
  const earlier = (order: number) => block("earlier", order, <EarlierLink />);
  return (
    <div className="settles mx-auto w-full max-w-6xl space-y-6" data-testid="parlays-page">
      <PageTitle
        guide="parlays"
        title={t("nav.parlays")}
        subtitle={
          <>
            {t("parlays.subtitle")}{" "}
            <GlossaryTerm term="parlay">{t("parlays.whatIsParlay")}</GlossaryTerm>
          </>
        }
        right={adminToggle ? <ShadowToggle /> : undefined}
      />
      {data?.evaluation_mode ? <EvaluationNote /> : null}
      <OrderedColumns
        testId="parlays-blocks"
        main={theirs ? [ours(1)] : [own(1), builder(2)]}
        side={theirs ? [own(2), builder(3), how(4), earlier(5)] : [ours(3), how(4), earlier(5)]}
      />
    </div>
  );
}

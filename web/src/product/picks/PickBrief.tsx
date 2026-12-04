/**
 * The pick's reason in brief, visible on its card inside the match (second audit, Match Center): the first reason in the pick's
 * favour and, when there is one, what weighs against it, in the words the reading already has - never written here -, and the
 * way to the Análisis, where the whole reading is told. It takes the place of the «¿Por qué este pick?» button on that card.
 */
import { useQuery } from "@tanstack/react-query";
import { Check, ChevronRight, TriangleAlert } from "lucide-react";
import { Link } from "@tanstack/react-router";
import { getLocale } from "@/lib/i18n";
import { live } from "@/lib/api/v1/queries";
import { usePreviewParam } from "@/lib/auth/AuthProvider";
import { t } from "@/lib/i18n";
import { SkeletonBlock } from "@/product/shared/States";
import type { PickNews, PickWhy } from "@/lib/api/v1/types_product";
import { PickNewsLine } from "./PickNewsLine";
import { cardReasonLists, cardReasons, type CardReason } from "./explanation";

function Line({ reason, tone }: { reason: CardReason; tone: "why" | "against" }) {
  const Icon = tone === "why" ? Check : TriangleAlert;
  return (
    <li
      className="flex items-start gap-1.5 text-sm leading-snug text-muted-foreground"
      data-testid={tone === "why" ? "pick-brief-why" : "pick-brief-against"}
    >
      <Icon
        aria-hidden
        className={
          tone === "why"
            ? "mt-0.5 h-3.5 w-3.5 shrink-0 text-primary"
            : "mt-0.5 h-3.5 w-3.5 shrink-0 text-warning"
        }
      />
      <span className="min-w-0">
        {reason.subject ? (
          <b className="mr-1 font-semibold text-foreground">
            {t(`records.card.subject.${reason.subject}`)}
          </b>
        ) : null}
        {reason.text}
      </span>
    </li>
  );
}

export function PickBrief({
  pickId,
  fixtureId,
  why = null,
  news = null,
}: {
  pickId: number;
  fixtureId: number;
  /** IA-270: the server's short why; when it comes it is the text, one source for every surface. */
  why?: PickWhy | null;
  news?: PickNews[] | null;
}) {
  const preview = usePreviewParam();
  const q = useQuery(live.pickExplanation(pickId, preview));
  const e = q.data?.data;
  const lists = e ? cardReasonLists(e, 2) : null;
  const first = (e ? cardReasons(e) : null)?.why ?? lists?.why[0] ?? null;
  const against = lists?.against[0] ?? null;
  const serverWhy = (getLocale() === "en" ? why?.en : why?.es) || why?.es || null;
  return (
    <div className="space-y-2" data-testid="pick-brief">
      {serverWhy ? (
        <p
          className="text-sm leading-snug text-muted-foreground"
          data-testid="pick-brief-server-why"
        >
          {serverWhy}
        </p>
      ) : q.isPending ? (
        <SkeletonBlock className="h-9" />
      ) : first || against ? (
        <ul className="space-y-1.5">
          {first ? <Line reason={first} tone="why" /> : null}
          {against ? <Line reason={against} tone="against" /> : null}
        </ul>
      ) : null}
      <PickNewsLine news={news} />
      <Link
        to="/matches/$fixtureId"
        params={{ fixtureId: String(fixtureId) }}
        search={{ s: "analisis" }}
        data-testid="pick-brief-analysis"
        className="tap-y relative inline-flex min-h-9 items-center gap-0.5 text-sm font-semibold text-primary hover:underline focus-visible:outline-none focus-visible:ring-1 focus-visible:ring-ring"
      >
        {t("match.picks.seeAnalysis")}
        <ChevronRight aria-hidden className="h-4 w-4" />
      </Link>
    </div>
  );
}

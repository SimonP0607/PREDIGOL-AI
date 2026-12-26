/**
 * The reasons under a pick's figures (plan «Picks», two levels; lámina K08): one in its favour and, if there is one, one against, in the
 * pick's own card - level one; «¿Por qué este pick?» opens the five layers - level two. The review's own lines (when a
 * decision a reader may see has them) come first; otherwise the lines come from the pick's explanation, the same data the sheet
 * shows. Nothing is written for the reader: when the reading has nothing yet, the card says nothing, and never a generic sentence.
 * A fact about the rival is labelled as the rival's, so a run of the other side is not read as the reason for this one.
 */
import { useQuery } from "@tanstack/react-query";
import { Check, TriangleAlert } from "lucide-react";
import { live } from "@/lib/api/v1/queries";
import { usePreviewParam } from "@/lib/auth/AuthProvider";
import { t } from "@/lib/i18n";
import { localizeServerText } from "@/lib/i18n/format";
import type { DailyItem } from "@/lib/api/v1/types_records";
import { cardReasons, type CardReason } from "@/product/picks/explanation";
import { SkeletonBlock } from "@/product/shared/States";
import { whyLines } from "./cardWhy";

function Row({
  reason,
  tone,
  testId,
}: {
  reason: CardReason;
  tone: "why" | "against";
  testId: string;
}) {
  const Icon = tone === "why" ? Check : TriangleAlert;
  return (
    <li className="flex items-start gap-1.5 text-sm leading-snug" data-testid={testId}>
      <Icon
        aria-hidden
        className={
          tone === "why"
            ? "mt-0.5 h-3 w-3 shrink-0 text-primary"
            : "mt-0.5 h-3 w-3 shrink-0 text-warning"
        }
      />
      <span className="min-w-0 text-muted-foreground">
        {reason.subject ? (
          <b className="font-semibold text-foreground">
            {t(`records.card.subject.${reason.subject}`)}
          </b>
        ) : null}{" "}
        {reason.text}
      </span>
    </li>
  );
}

export function PickReasons({ item }: { item: DailyItem }) {
  const preview = usePreviewParam();
  const q = useQuery(live.pickExplanation(item.pick_id, preview));
  const review = whyLines(item);
  const e = q.data?.data;
  const told = e ? cardReasons(e) : null;
  const risk = review.risk ? localizeServerText(review.risk) : null;
  const why: CardReason | null = review.positive
    ? { text: review.positive, subject: null }
    : (told?.why ?? null);
  const against: CardReason | null = risk ? { text: risk, subject: null } : (told?.against ?? null);
  if (q.isPending && !why) return <SkeletonBlock className="h-9" data-testid="pick-reasons" />;
  if (!why && !against) return null;
  return (
    <ul className="relative space-y-1.5" data-testid="pick-reasons">
      {why ? <Row reason={why} tone="why" testId="pick-why" /> : null}
      {against ? <Row reason={against} tone="against" testId="pick-against" /> : null}
    </ul>
  );
}

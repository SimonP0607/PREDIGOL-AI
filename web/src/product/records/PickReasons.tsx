/**
 * The reasons under a pick's figures (plan «Picks», two levels): what the reading says in its favour and what weighs against it,
 * in the pick's own card - level one; «¿Por qué este pick?» opens the five layers - level two. The review's own lines (when a
 * decision a reader may see has them) come first; otherwise the lines come from the pick's explanation, the same data the sheet
 * shows. Nothing is written for the reader: when the reading has nothing yet, the card says that, and never a generic sentence.
 * A fact about the rival is labelled as the rival's, so a run of the other side is not read as the reason for this one.
 */
import { useQuery } from "@tanstack/react-query";
import { Check, TriangleAlert } from "lucide-react";
import { live } from "@/lib/api/v1/queries";
import { usePreviewParam } from "@/lib/auth/AuthProvider";
import { t } from "@/lib/i18n";
import { localizeServerText } from "@/lib/i18n/format";
import type { DailyItem } from "@/lib/api/v1/types_records";
import { cardReasonLists, cardReasons, type CardReason } from "@/product/picks/explanation";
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
          <b className="mr-1 font-semibold text-foreground">
            {t(`records.card.subject.${reason.subject}`)}
          </b>
        ) : null}
        {reason.text}
      </span>
    </li>
  );
}

export function PickReasons({
  item,
  variant = "list",
}: {
  item: DailyItem;
  /** «paragraph»: the card of lámina K08 - one reason in favour and, if there is one, one against; no heading. */
  variant?: "list" | "paragraph";
}) {
  const preview = usePreviewParam();
  const q = useQuery(live.pickExplanation(item.pick_id, preview));
  const review = whyLines(item);
  const e = q.data?.data;
  const fromReading = e ? cardReasons(e) : null;
  const lists = e ? cardReasonLists(e) : null;
  const first: CardReason | null = review.positive
    ? { text: review.positive, subject: null }
    : (fromReading?.why ?? null);
  // The card has room: the review's line first, then every other reason the reading has in favour (never the same sentence twice)
  const why: CardReason[] = [];
  if (first) why.push(first);
  for (const r of lists?.why ?? []) {
    if (why.length < 3 && !why.some((w) => w.text === r.text)) why.push(r);
  }
  const reviewRisk = review.risk ? localizeServerText(review.risk) : null;
  const against: CardReason[] = [];
  if (reviewRisk) against.push({ text: reviewRisk, subject: null });
  else if (fromReading?.against) against.push(fromReading.against);
  for (const r of lists?.against ?? []) {
    if (against.length < 2 && !against.some((a) => a.text === r.text)) against.push(r);
  }
  if (variant === "paragraph") {
    if (q.isPending && why.length === 0)
      return <SkeletonBlock className="h-9" data-testid="pick-reasons" />;
    const lines = [why[0], against[0]].filter((r): r is CardReason => !!r);
    if (lines.length === 0) return null;
    return (
      <ul className="relative space-y-1.5" data-testid="pick-reasons">
        {why[0] ? <Row reason={why[0]} tone="why" testId="pick-why" /> : null}
        {against[0] ? <Row reason={against[0]} tone="against" testId="pick-against" /> : null}
      </ul>
    );
  }
  return (
    <div className="mt-3" data-testid="pick-reasons">
      <p className="text-overline text-muted-foreground">{t("records.card.whyLabel")}</p>
      {q.isPending && why.length === 0 ? (
        <SkeletonBlock className="mt-1.5 h-9" />
      ) : (
        <ul className="mt-1.5 space-y-1.5" data-testid="pick-why-lines">
          {why.map((r, i) => (
            <Row key={`w${i}`} reason={r} tone="why" testId="pick-why" />
          ))}
          {against.map((r, i) => (
            <Row key={`a${i}`} reason={r} tone="against" testId="pick-against" />
          ))}
          {why.length === 0 && fromReading?.empty ? (
            <li className="text-xs leading-snug text-muted-foreground" data-testid="pick-why-empty">
              {fromReading.empty}
            </li>
          ) : null}
        </ul>
      )}
    </div>
  );
}

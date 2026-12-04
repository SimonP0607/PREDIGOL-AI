/**
 * The match's news that bear on this pick (IA-276, C-21): PrediGol's own sentence for each, risks first, with the level of
 * certainty and the source. Never a source's text. An empty or absent list draws nothing: «sin noticias» is not news.
 */
import { TriangleAlert, Newspaper } from "lucide-react";
import type { PickNews } from "@/lib/api/v1/types_product";
import { cn } from "@/lib/utils";
import { t } from "./pickWhyText";

const MAX = 2;

export function PickNewsLine({
  news,
  className,
}: {
  news: PickNews[] | null | undefined;
  className?: string;
}) {
  if (!news || news.length === 0) return null;
  const shown = news.slice(0, MAX);
  const rest = news.length - shown.length;
  return (
    <ul
      className={cn("space-y-1", className)}
      data-testid="pick-news"
      aria-label={t("pickwhy.news.title")}
    >
      {shown.map((n) => {
        const risk = n.relation === "riesgo";
        const Icon = risk ? TriangleAlert : Newspaper;
        return (
          <li
            key={n.evidence_id}
            className="flex items-start gap-1.5 text-caption leading-snug text-muted-foreground"
            data-testid="pick-news-item"
            data-relation={n.relation}
          >
            <Icon
              aria-hidden
              className={cn(
                "mt-0.5 h-3.5 w-3.5 shrink-0",
                risk ? "text-warning" : "text-subtle-foreground",
              )}
            />
            <span className="min-w-0">
              <b className="mr-1 font-semibold text-foreground">
                {t(`pickwhy.news.${n.relation}`)}
              </b>
              {n.claim}
              <span className="ml-1 text-subtle-foreground">
                · {t(`pickwhy.level.${n.level}`)}
                {n.source ? ` · ${n.source}` : ""}
              </span>
            </span>
          </li>
        );
      })}
      {rest > 0 ? (
        <li className="text-caption text-subtle-foreground">
          {t("pickwhy.news.more", { count: rest })}
        </li>
      ) : null}
    </ul>
  );
}

/**
 * «Por qué estas dos» for the reader (IA-278, `parlay-why-v1`): each leg's short why and what the combination means, in
 * Intelligence's own words. The route answers 404 while Intelligence keeps it off and only the owner in shadow, so this block
 * simply is not there for anyone else; the web writes no reason of its own.
 */
import { useQuery } from "@tanstack/react-query";
import { getLocale } from "@/lib/i18n";
import { live } from "@/lib/api/v1/queries";
import type { ParlayKind } from "@/lib/api/v1/types_product";
import { t } from "./parlayWhyText";

export function ParlayWhyBlock({ kind }: { kind: ParlayKind }) {
  const q = useQuery(live.parlayWhy(kind));
  const why = q.data?.data;
  if (!why || why.status !== "ok" || why.legs.length === 0) return null;
  const en = getLocale() === "en";
  const legs = why.legs.filter((l) => (en ? l.en : l.es) ?? l.es);
  const combination = (en ? why.combination_en : why.combination_es) ?? why.combination_es;
  if (legs.length === 0 && !combination) return null;
  return (
    <section
      className="space-y-3 rounded-xl border border-border bg-card p-4 sm:p-5"
      data-testid={`parlay-why-${kind}`}
    >
      <h3 className="font-display text-base font-semibold">
        {why.legs.length === 2
          ? t("parlaywhy.titleTwo")
          : t("parlaywhy.title", { count: why.legs.length })}
      </h3>
      <ol className="space-y-2.5">
        {legs.map((l, i) => (
          <li key={l.pick_id} className="flex items-start gap-2.5 text-sm leading-snug">
            <span className="numeric mt-px flex h-6 w-6 shrink-0 items-center justify-center rounded-full bg-gold text-xs font-extrabold text-gold-foreground">
              {i + 1}
            </span>
            <span className="min-w-0 text-muted-foreground">{(en ? l.en : l.es) ?? l.es}</span>
          </li>
        ))}
      </ol>
      {combination ? (
        <div className="border-t border-border/70 pt-3">
          <p className="text-overline text-muted-foreground">{t("parlaywhy.combination")}</p>
          <p className="mt-1 text-sm leading-snug">{combination}</p>
        </div>
      ) : null}
    </section>
  );
}
